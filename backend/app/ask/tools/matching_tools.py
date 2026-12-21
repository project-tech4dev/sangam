"""compare_fit: an organisation against funders, judged and scored in code under match-v5."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections import Counter
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from langchain_core.tools import tool

from app.agentkit.labels import label
from app.agentkit.models import resolve_model
from app.core.config import get_settings
from app.core.security import chat_user_id
from app.db.pool import agent_caller, get_pool
from app.integrations.tracing import current_observation
from app.matching import rubric, scan, scan_org
from app.matching.assessment import Match
from app.matching.match import match
from app.matching.rubric import RUBRIC_VERSION
from app.matching.rules import FunderProfile, OrgProfile, Places, has_places_or_themes
from app.repositories import matching, quick_scan

logger = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")  # the date the person saw when they pressed Run


def _entry(m: Match) -> dict:
    return {
        "funder": f"{m.funder_name} [funder:{m.funder_id}]",
        "funder_type": m.funder_type,
        "score": m.score["of_100"] if m.score else None,
        "tier": m.tier,
        "judged": f"{m.score['judged_max']} of {rubric.TOTAL} points" if m.score else None,
        "card": [f"{'✓' if r.kind == 'fit' else '!'} {r.text}" for r in m.card],
        "summary": m.summary,
        "criteria": [
            {"criterion": c.label, "points": f"{c.points}/{c.max}" if c.points is not None else "unknown",
             "status": c.status, "note": c.note, "cites": c.cites}
            for c in m.criteria
        ],
        "checks": "; ".join(f"{c.text} ({c.note})" for c in m.checks) + (f" [org:{m.org_id}]" if m.checks else ""),
        "not_judged": m.not_judged,
        "improve": m.improve,
    }


def _saved_entry(row: dict, org_id: int) -> dict:
    """_entry's shape from a saved row, so a saved run renders exactly as a live one."""
    card, detail, score = row["card"], row["detail"], row["score"]
    judged = card["judged"] if score is not None else None
    return {
        "funder": f"{row['funder_name']} [funder:{row['funder_id']}]",
        "funder_type": row["funder_type"],
        "score": score,
        "tier": rubric.tier(score, judged),
        "judged": f"{judged} of {rubric.TOTAL} points" if score is not None else None,
        "card": [f"{'✓' if r['kind'] == 'fit' else '!'} {r['text']}" for r in card["reasons"]],
        "summary": detail["summary"],
        "criteria": [
            {"criterion": c["label"], "points": f"{c['points']}/{c['max']}" if c["points"] is not None else "unknown",
             "status": c["status"], "note": c["note"], "cites": c["cites"]}
            for c in detail["criteria"]
        ],
        "checks": "; ".join(f"{c['label']} {c['state'].replace('_', ' ')} ({c['note']})" for c in detail["checks"])
        + (f" [org:{org_id}]" if detail["checks"] else ""),
        "not_judged": detail["not_judged"],
        "improve": detail["improve"],
    }


def _unscored(row: dict) -> dict:
    """A saved unscored funder, which a shortlist lists by name only."""
    return {"funder": f"{row['funder_name']} [funder:{row['funder_id']}]", "score": None, "tier": "not_scored"}


# deepagents moves any tool reply over 20k tokens to a file; the shortlist must stay well under it.
FULL_DETAIL_MAX = 10
TIERS = ("strong", "medium", "weak", "not_scored")


def _gap(entry: dict) -> str:
    """The first ! card line, else the first line: what a one-line entry says about the funder."""
    card = entry["card"]
    return next((line for line in card if line.startswith("!")), card[0] if card else "")


def _headline(entry: dict) -> str:
    score = f"{entry['score']}/100 · {entry['tier']}" if entry["score"] is not None else entry["tier"]
    kind = f" · {entry['funder_type']}" if entry["funder_type"] else ""
    return f"{entry['funder']}{kind} · {score}"


def _full(n: int, entry: dict, *, summary: bool) -> list[str]:
    judged = f" · judged on {entry['judged']}" if entry["judged"] else ""
    lines = [f"{n}. {_headline(entry)}{judged}", *(f"   {line}" for line in entry["card"])]
    if summary and entry["summary"]:
        lines.append(f"   summary: {entry['summary']}")
    for c in entry["criteria"]:
        cites = f" {' '.join(c['cites'])}" if c["cites"] else ""
        judged = c["status"] if c["status"] == "unknown" else f"{c['points']} {c['status']}"
        lines.append(f"   - {c['criterion']} {judged}: {c['note']}{cites}")
    if entry["checks"]:
        lines.append(f"   checks (no points): {entry['checks']}")
    if entry["not_judged"]:
        lines.append(f"   not judged: {'; '.join(entry['not_judged'])}")
    lines += [f"   to raise the score: {action}" for action in entry["improve"]]
    return lines


def render(result: dict, *, shortlist: bool, as_caller: bool = False) -> str:
    """compare()'s result as text, one fact per line, so an oversized reply still pages."""
    matches = result["matches"]
    # Named funders with nothing shared stay in matches with a null score; the header counts them as not scored.
    scored = [m for m in matches if m["score"] is not None]
    not_scored = result["not_scored"]
    # A saved run keeps only its fits, so its counts come from the totals stored with it.
    if totals := result.get("totals"):
        tiers, unscored = Counter({t: totals[t] for t in ("strong", "medium", "weak")}), totals["not_scored"]
    else:
        tiers = Counter(m["tier"] for m in scored)
        unscored = len(matches) - len(scored) + sum(len(v) for v in not_scored.values())
    by_tier = " · ".join(f"{tiers[t]} {t}" for t in ("strong", "medium", "weak") if tiers[t])
    lines = [
        f"Funder comparison · {result['org']} · {result['funders_checked']} funders checked",
        f"scored {tiers.total()}" + (f": {by_tier}" if by_tier else "") + f" · not scored {unscored}",
    ]
    if totals:
        lines.append("funders under 55 and those not scored are not saved with the run; "
                     "compare_fit(org_id, funder_ids) judges any of them by name")
    if as_caller:
        lines.append("read as you: hidden funders and Sangam-internal lines are left out, so a score can differ "
                     "from the one the organisation's stewards see")
    if result.get("restricted"):
        lines.append("papers private to the organisation's members were not checked: a credential not shown is "
                     "unseen, not missing, and one shown as short or unreadable is read from the visible papers only")
    unknown = Counter(c["criterion"] for m in scored for c in m["criteria"] if c["status"] == "unknown")
    if unknown:
        lines.append(f"unknown across the {len(scored)} {'listed' if totals else 'scored'}: "
                     + ", ".join(f"{label} {n}" for label, n in unknown.most_common()))

    full = [m for m in matches if not shortlist or m["tier"] in ("strong", "medium")][:FULL_DETAIL_MAX if shortlist else None]
    short = [m for m in matches if m not in full]
    for n, entry in enumerate(full, 1):
        lines += ["", *_full(n, entry, summary=not shortlist)]
    if short:
        lines += ["", "one line each; compare_fit(org_id, funder_ids) gives any of them in full:"]
        lines += [f"- {_headline(e)} · {_gap(e)}" for e in short]
    if not_scored["nothing_in_common_recorded"]:
        lines += ["", "not scored, nothing in common earns points: " + ", ".join(not_scored["nothing_in_common_recorded"])]
    if not_scored["funder_has_nothing_recorded"]:
        lines += ["", "not scored, the funder has nothing recorded (unknown, not a poor fit): "
                  + ", ".join(not_scored["funder_has_nothing_recorded"])]
    return "\n".join(lines)


# A described organisation has no row to cite, and its judged points rest on what was typed, not recorded.
NO_ORG_ROW = "[org:0]"
MAX_DESCRIBED_IDS = 20
# Themes with no place can share a broad tag with most of the catalog; the reply must stay under eviction.
ONE_LINE_MAX = 40


def render_described(result: dict, read_as: str, *, shortlist: bool) -> str:
    """Profile mode: each criterion's status, no score or tier, in the order the hidden points give."""
    matches = [m for m in result["matches"] if m["score"] is not None or not shortlist]
    lines = [
        (f"Funder comparison · an organisation described in chat · "
         f"{result['funders_checked']} funders checked"),
        f"read as: {read_as}",
        ("no score or tier: what was described is not a record, so each criterion gives its status only; "
         "relationship and credential checks were not asked"),
        f"share a place or a theme: {sum(m['score'] is not None for m in matches)}",
    ]
    if nothing := [m for m in matches if m["score"] is None]:
        lines.append(f"named, sharing no place or theme: {len(nothing)}")
    full = matches[:FULL_DETAIL_MAX] if shortlist else matches
    for n, entry in enumerate(full, 1):
        kind = f" · {entry['funder_type']}" if entry["funder_type"] else ""
        lines += ["", f"{n}. {entry['funder']}{kind}", *(f"   {line}" for line in entry["card"])]
        for c in entry["criteria"]:
            cites = [x for x in c["cites"] if x != NO_ORG_ROW]
            lines.append(f"   - {c['criterion']} {c['status']}: {c['note']}{' ' + ' '.join(cites) if cites else ''}")
        if entry["not_judged"]:
            lines.append(f"   not judged: {'; '.join(entry['not_judged'])}")
    if rest := matches[len(full):]:
        lines += ["", "one line each; compare_fit with their funder_ids gives any of them in full:"]
        lines += [f"- {e['funder']} · {_gap(e)}" for e in rest[:ONE_LINE_MAX]]
        if len(rest) > ONE_LINE_MAX:
            lines.append(f"and {len(rest) - ONE_LINE_MAX} more; a place or a narrower theme would rank them")
    if not_scored := [*result["not_scored"]["nothing_in_common_recorded"],
                      *result["not_scored"]["funder_has_nothing_recorded"]]:
        lines += ["", f"nothing in common earns points, or nothing recorded for the funder: {len(not_scored)} funders"]
    return "\n".join(lines)


def _profile_problem(org_id, places, themes, populations) -> str | None:
    if org_id is not None and (places or themes or populations):
        return "pass org_id, or places and themes for an organisation described in chat, never both"
    if org_id is None and not (places or themes):
        return "pass org_id, or the places and themes the organisation works in"
    for name, ids in (("places", places), ("themes", themes), ("populations", populations)):
        if ids and len(ids) > MAX_DESCRIBED_IDS:
            return f"at most {MAX_DESCRIBED_IDS} {name}"
    return None


async def _described(funder_ids, places, themes, populations) -> str:
    caller = agent_caller.get()
    if caller is None or caller[0] == "anon":
        return "compare_fit refused: matching an organisation described in chat needs a signed-in user."
    d = await matching.load_described(get_pool(), caller, funder_ids, places or [], themes or [], populations or [],
                                      timeout_ms=get_settings().sql_timeout_ms)
    if d.unknown:
        return f"compare_fit failed: no {', '.join(d.unknown)} (look the ids up in locations and tags)"
    if funder_ids and (missing := sorted(set(funder_ids) - {f.id for f in d.funders})):
        return f"compare_fit failed: no funder with id {', '.join(map(str, missing))}"
    shortlist = funder_ids is None
    return render_described(compare(d.org, d.funders, d.places, shortlist=shortlist), d.read_as, shortlist=shortlist)


def _result(org: str, judged: list[tuple[str, dict, bool]], *, shortlist: bool, restricted: bool = False) -> dict:
    """(funder name, entry, has a place or theme) per funder, ranked and split as compare_fit replies."""
    shown = [(name, e) for name, e, _ in judged if e["score"] is not None or not shortlist]
    shown.sort(key=lambda x: (TIERS.index(x[1]["tier"]), -(x[1]["score"] or 0), x[0].lower()))
    unscored = [(e, recorded) for _, e, recorded in judged if e["score"] is None and shortlist]
    return {
        "org": org,
        "restricted": restricted,
        "funders_checked": len(judged),
        "matches": [e for _, e in shown],
        "not_scored": {
            # Recorded on both sides with nothing shared: a real non-fit.
            "nothing_in_common_recorded": [e["funder"] for e, recorded in unscored if recorded],
            # The funder has no places or themes recorded: unknown, never a non-fit.
            "funder_has_nothing_recorded": [e["funder"] for e, recorded in unscored if not recorded],
        },
    }


def compare(org: OrgProfile, funders: list[FunderProfile], places: Places, *, shortlist: bool) -> dict:
    matches = [(match(org, f, places), f) for f in funders]
    judged = [(m.funder_name, _entry(m), has_places_or_themes(f)) for m, f in matches]
    return _result(f"{org.name} [org:{org.id}]", judged, shortlist=shortlist, restricted=org.restricted)


def compare_saved(run: matching.SavedRun, org_id: int, *, shortlist: bool) -> dict:
    judged = [(r["funder_name"], _saved_entry(r, org_id) if r["score"] is not None else _unscored(r),
               r["detail"]["recorded"]) for r in run.rows]
    result = _result(f"{run.org_name} [org:{org_id}]", judged, shortlist=shortlist)
    if shortlist and run.totals:
        result |= {"totals": run.totals, "funders_checked": run.totals["checked"]}
    return result


def _saved_header(run_at: datetime) -> str:
    return (f"From the saved Funder Match run of {run_at.astimezone(IST):%d %b %Y}: tell the person this date. "
            "A newer run comes from the Run button on the Funder Match page.")


async def _usable_run(org_id: int, funder_ids: list[int] | None) -> matching.SavedRun | None:
    """The saved run to answer from, or None to judge live: no usable run, a named funder it lacks or left
    unscored, or a read that failed."""
    caller = agent_caller.get()
    if caller is None or caller[0] == "anon":
        return None
    try:
        run = await matching.saved_run(get_pool(), caller, org_id, RUBRIC_VERSION, funder_ids,
                                       timeout_ms=get_settings().sql_timeout_ms)
    except Exception:  # a live judgement still answers
        logger.warning("compare_fit could not read the saved run for org %s", org_id, exc_info=True)
        return None
    if run is None or not run.rows:
        return None
    # A saved unscored row keeps no criteria, which a named funder's reply shows.
    if funder_ids and (set(funder_ids) - {r["funder_id"] for r in run.rows}
                       or any(r["score"] is None for r in run.rows)):
        return None
    return run


def _trace(source: str, started: float, funders: int) -> None:
    """Where the match came from and how long it took, on compare_fit's own span."""
    try:
        if (observation := current_observation()) is not None:
            observation.update(metadata={"compare_fit": {
                "source": source, "seconds": round(time.perf_counter() - started, 3), "funders": funders}})
    except Exception:  # never fail the tool over telemetry
        logger.debug("compare_fit timing not recorded", exc_info=True)


@tool
async def compare_fit(
    org_id: int | None = None,
    funder_ids: list[int] | None = None,
    places: list[int] | None = None,
    themes: list[int] | None = None,
    populations: list[int] | None = None,
) -> str:
    """Score one organisation against funders under Sangam's rubric, from the database, in one call.

    Args:
        org_id: the organisation's id (resolve the name with db_query first).
        funder_ids: the funders to score. Omit it to check every funder: those sharing a place or
            a theme are scored, the rest are listed under not_scored.
        places: for an organisation Sangam does not hold, described in chat: the locations ids it
            works in (look them up with db_query on locations), up to 20. Never with org_id.
        themes: its tags ids of kind domain, theme, sub_theme or csr_sector, up to 20.
        populations: its tags ids of kind population, up to 20.

    Returns text, ranked by tier, then score (out of 100), then name. A header gives the funders checked,
    the count per tier (strong >= 75 with at least 65 of 100 points judged, medium 55-74, weak < 55) and which criteria were unknown how
    often. Then each funder in full: score, tier, "judged on N of 100 points", card lines (✓ fit,
    ! gap), the six criteria (theme 35, geography 30, population 5, relationship 10,
    funding size 15, capacity 5) as "- label points status: note cites", a "checks" line
    (12A, 80G, audits, FCRA for funders whose money is foreign or mixed and, for CSR funders, CSR-1: eligibility is a check that earns no points
    and never moves the score), "not judged" and "to raise the score" lines. With funder_ids every funder named is in full,
    with its summary. Without, the top strong and medium fits (up to 10) are in full and every
    other scored funder is one line: score, tier and its first gap; call
    compare_fit(org_id, [their ids]) once for any you need in full. Last come the funders not
    scored: nothing in common earns points, and nothing recorded at all (unknown, never a poor fit).
    An unknown criterion is left out of the score, never counted as zero. Every figure is
    computed in code from recorded rows: repeat it, never recompute or re-judge it.

    With places/themes instead of org_id (profile mode) the reply opens with "read as:", what the ids
    were read as: if it is not what the person described, fix the ids rather than going on. It gives no
    score and no tier, only each criterion's status, in the order fit gives; relationship and the credential
    checks are not asked. Repeat it as a description of alignment, never as a score.

    With org_id, any signed-in user may run it. Sangam staff and the organisation's stewards and admins get
    every record; anyone else gets a match from the records they may see, so a hidden funder or an internal
    line is left out and their score can differ. Outside the org, only the papers they can see are checked.
    Signed out, it returns "compare_fit refused": report that plainly, and never assemble a match from
    db_query.

    Staff, stewards and admins get the organisation's latest saved Funder Match run when it has one: the
    reply then opens "From the saved Funder Match run of <date>", and you tell the person that date. With
    no saved run it judges live. Either way the reply has the same shape.
    """
    try:
        if problem := _profile_problem(org_id, places, themes, populations):
            return f"compare_fit failed: {problem}"
        if org_id is None:
            return await _described(funder_ids, places, themes, populations)
        caller = None
        if not await matching.may_run(get_pool(), chat_user_id.get(), org_id):
            caller = agent_caller.get()
            if caller is None or caller[0] == "anon":
                return f"compare_fit refused: running a match for organisation {org_id} needs a signed-in user."
        started, shortlist = time.perf_counter(), funder_ids is None
        # A saved run was judged on every record, so it answers only those who may see every record.
        if caller is None and (run := await _usable_run(org_id, funder_ids)) is not None:
            _trace("saved_run", started, len(run.rows))
            return f"{_saved_header(run.run_at)}\n{render(compare_saved(run, org_id, shortlist=shortlist), shortlist=shortlist)}"
        org, funders, places = await matching.load(
            get_pool(), org_id, funder_ids, timeout_ms=get_settings().sql_timeout_ms, caller=caller
        )
        if org is None:
            return f"compare_fit failed: no organisation with id {org_id}"
        if funder_ids and (missing := sorted(set(funder_ids) - {f.id for f in funders})):
            return f"compare_fit failed: no funder with id {', '.join(map(str, missing))}"
        _trace("live", started, len(funders))
        return render(compare(org, funders, places, shortlist=shortlist), shortlist=shortlist,
                      as_caller=caller is not None)
    except Exception as exc:  # noqa: BLE001 - errors are return values: a raise aborts the run
        return f"compare_fit failed: {exc}"


# A scanned funder has no row: compare() still writes its marker, and a marker for id 0 would cite nothing.
NO_ROW = re.compile(r" ?\[(?:funder|activity):0\]")


async def _search_and_read(name: str, settings: Any) -> tuple[list[dict[str, Any]], scan.Scan | None]:
    results = await scan.search(name, settings.tavily_api_key)
    return results, (await scan.read(resolve_model(settings.utility_model), name, results) if results else None)


async def _scan_org_side(pool: Any, settings: Any, user: Any, org_id: int | None, places: list[int] | None,
                         themes: list[int] | None, populations: list[int] | None) -> tuple[Any, str]:
    """The organisation a funder scan scores: (org, places, read_as) or a refusal; read_as is None for a record."""
    if problem := _profile_problem(org_id, places, themes, populations):
        return None, f"quick_scan_funder refused: {problem}."
    if org_id is not None:
        if not await matching.may_run(pool, user, org_id):
            return None, (f"quick_scan_funder refused: scanning a new funder for organisation {org_id} is for its "
                          "stewards, admins and Sangam staff; compare_fit still matches it to funders Sangam holds.")
        org, _, known = await matching.load(pool, org_id, [], timeout_ms=settings.sql_timeout_ms)
        return (None, f"quick_scan_funder failed: no organisation with id {org_id}") if org is None \
            else ((org, known, None), "")
    caller = agent_caller.get()
    if caller is None or caller[0] == "anon" or not await matching.may_scan(pool, user):
        return None, SCANS_ARE_FOR
    d = await matching.load_described(pool, caller, [], places or [], themes or [], populations or [],
                                      timeout_ms=settings.sql_timeout_ms)
    if d.unknown:
        return None, f"quick_scan_funder failed: no {', '.join(d.unknown)} (look the ids up in locations and tags)"
    return (d.org, d.places, d.read_as), ""


SCANS_ARE_FOR = "quick scan refused: quick scans are for Sangam staff and organisations' stewards and admins."


@tool
async def quick_scan_funder(
    funder_name: str,
    org_id: int | None = None,
    places: list[int] | None = None,
    themes: list[int] | None = None,
    populations: list[int] | None = None,
) -> str:
    """Score one organisation against a funder Sangam does NOT hold, from two quick web searches, in about 10 s.

    Call it only after db_query found no funder by that name, when the user asks how the organisation fits
    that funder. Call it once per question. It reads the web for the funder's type, CSR status, themes, who
    it serves, grant band, yearly giving, the places it works in and how to apply, then scores the fit with the same
    rules as compare_fit. A funder Sangam holds is refused with its id: use compare_fit for it.

    Args:
        funder_name: the funder's name as the user gave it, e.g. "Azim Premji Foundation". A name only:
            never a web address, an email or anything else.
        org_id: the organisation's id (resolve the name with db_query first).
        places, themes, populations: instead of org_id, for an organisation described in chat, the same
            ids compare_fit takes (locations ids; tags ids). Never with org_id.

    Returns text: a "Quick scan" header, then the fit in compare_fit's layout (statuses only, no score, for a
    described organisation), then the facts it rests on, one per line with the website each came from. Nothing
    in it is a Sangam record yet: say it is a quick scan, name the website beside each fact, and repeat
    "judged on N of 100" when there is a score. The facts are kept as a draft brief that Sangam staff can
    review in Scout.

    Only Sangam staff and stewards and admins may run it (for org_id, of that organisation). For anyone else it
    returns "refused": report that plainly.
    """
    try:
        if problem := scan.name_problem(funder_name):
            return f"quick_scan_funder refused: {problem}."
        pool, settings, user = get_pool(), get_settings(), chat_user_id.get()
        side, refusal = await _scan_org_side(pool, settings, user, org_id, places, themes, populations)
        if side is None:
            return refusal
        org, known, read_as = side
        def how_funder(held: dict[str, Any]) -> str:
            return (f"compare_fit({org_id}, [{held['id']}])" if read_as is None else
                    f"compare_fit with funder_ids=[{held['id']}] and the same places and themes")

        if held := await quick_scan.held_funder(pool, funder_name):
            return _held_reply("quick_scan_funder", funder_name, held, f"funder:{held['id']}", how_funder(held))
        key = scan.slug(funder_name)
        prior = await quick_scan.recent_brief(pool, [key], scan.QUICK_SCAN)
        if prior and prior["status"] not in ("complete", "partial"):
            if prior["status"] == "not_found" and prior["canonical_name"] and (held := await quick_scan.held_funder(
                    pool, prior["canonical_name"], prior["website"])):
                return _held_reply("quick_scan_funder", funder_name, held, f"funder:{held['id']}", how_funder(held))
            return (f"quick_scan_funder: a quick scan of {funder_name!r} today found no usable facts. "
                    "Ask the user for the funder's full name.")
        if prior:
            found, name = prior["findings"] or [], prior["canonical_name"] or prior["entity_name"]
            origin = f"a research brief saved on {prior['researched_on']:%d %b %Y}, reused with no new search"
        else:
            if (refused := await _may_search(pool, settings)) is not None:
                return refused
            if (row := await quick_scan.claim(pool, funder_name, "funder", key, scan.QUICK_SCAN, user)) is None:
                return (f"quick_scan_funder: today's research under {funder_name!r} is already on file and is not "
                        "a quick scan. Ask the user for the funder's full name.")
            try:
                results, read = await asyncio.wait_for(_search_and_read(funder_name, settings), scan.SCAN_SECONDS)
            except TimeoutError:
                return (f"quick_scan_funder: the quick scan of {funder_name!r} did not finish in "
                        f"{scan.SCAN_SECONDS} s. Say so; the user may try again.")
            urls = [r["url"] for r in results]
            found = scan.findings(funder_name, read, set(urls)) if read and read.is_this_funder else []
            if found and (held := await quick_scan.held_funder(pool, read.canonical_name or funder_name, read.website)):
                if missed := scan.brief(funder_name, read, [], urls, status="not_found"):
                    await quick_scan.finish(pool, row, missed)  # keeps the name the repeat looks up again
                return _held_reply("quick_scan_funder", funder_name, held, f"funder:{held['id']}", how_funder(held))
            if not found:
                status = "wrong_entity" if read and not read.is_this_funder else "not_found"
                if missed := scan.brief(funder_name, read, [], urls, status=status):
                    await quick_scan.keep_brief(pool, row, missed)
                if status == "wrong_entity":
                    return (f"quick_scan_funder: the pages found are about a different organisation, not "
                            f"{funder_name!r}. Ask the user for the funder's full name.")
                return f"quick_scan_funder: a web search for {funder_name!r} found none of the facts a fit needs."
            name = read.canonical_name or funder_name
            if research := scan.brief(funder_name, read, found, urls):
                await quick_scan.keep_brief(pool, row, research)
            origin = "two web searches today, not yet checked by a person"
        tax = await matching.taxonomy(pool, timeout_ms=settings.sql_timeout_ms)
        funder, unplaced = scan.profile(name, found, tax, known)
        result = compare(org, [funder], known, shortlist=False)
        scored = render(result, shortlist=False) if read_as is None else render_described(result, read_as,
                                                                                           shortlist=False)
        return "\n".join([
            f"Quick scan · {name} · not in Sangam; facts from {origin}.",
            NO_ROW.sub("", scored), "", "facts the fit rests on:", *scan.facts(found, unplaced)])
    except Exception as exc:  # noqa: BLE001 - errors are return values: a raise aborts the run
        return f"quick_scan_funder failed: {type(exc).__name__}: {exc}"


def _held_reply(tool: str, typed: str, held: dict[str, Any], ref: str, how: str) -> str:
    likely = "is likely" if held["method"] == "trigram" else "is"
    kind = "organisation" if tool == "quick_scan_org" else "funder"
    return (f"{tool}: Sangam already holds this {kind}: {typed!r} {likely} {held['name']} [{ref}]. "
            f"Call {how} instead.")


async def _may_search(pool: Any, settings: Any) -> str | None:
    if await quick_scan.scans_today(pool, scan_org.ALL_SCANS) >= settings.quick_scan_daily_cap:
        return "quick scan refused: today's quick scans are used up. Try again tomorrow."
    if not settings.tavily_api_key:
        return "quick scan failed: web search is not configured here."
    return None


async def _search_and_read_org(name: str, settings: Any) -> tuple[list[dict[str, Any]], scan_org.OrgScan | None]:
    results = await scan.search(name, settings.tavily_api_key, scan_org.QUERIES)
    return results, (await scan_org.read(resolve_model(settings.utility_model), name, results) if results else None)


@tool
async def quick_scan_org(org_name: str) -> str:
    """Read where an organisation Sangam does NOT hold works, on what and for whom, from two quick web searches.

    Call it when the user names an organisation (usually their own) that db_query does not find and asks
    which funders fit it, and has not described its work themselves. Call it once per question. It returns
    the facts it found, each with its website, and the ids to pass to compare_fit(places=, themes=,
    populations=) next: call compare_fit with exactly those ids. An organisation Sangam holds is refused
    with its id: use compare_fit(org_id) for it.

    Args:
        org_name: the organisation's name as the user gave it, e.g. "Seva Mandir". A name only: never a web
            address, an email or anything else.

    Returns text: a "Quick scan" header, the facts one per line with the website each came from, then the ids.
    Nothing in it is a Sangam record: say it is a quick scan and name the website beside each fact, and ask
    the user to correct anything wrong. The facts are kept as a draft brief Sangam staff can review in Scout.

    Only Sangam staff and organisations' stewards and admins may run it. For anyone else it returns
    "refused": ask the user to describe where and on what the organisation works instead.
    """
    try:
        if problem := scan.name_problem(org_name, "organisation"):
            return f"quick_scan_org refused: {problem}."
        pool, settings, user = get_pool(), get_settings(), chat_user_id.get()
        if not await matching.may_scan(pool, user):
            return SCANS_ARE_FOR
        if held := await quick_scan.held_org(pool, org_name):
            return _held_reply("quick_scan_org", org_name, held, f"org:{held['id']}", f"compare_fit(org_id={held['id']})")
        key = scan.slug(org_name)
        prior = await quick_scan.recent_brief(pool, [key], scan_org.QUICK_SCAN_ORG, kind="org")
        if prior and prior["status"] not in ("complete", "partial"):
            if prior["status"] == "not_found" and prior["canonical_name"] and (held := await quick_scan.held_org(
                    pool, prior["canonical_name"], prior["website"])):
                return _held_reply("quick_scan_org", org_name, held, f"org:{held['id']}", f"compare_fit(org_id={held['id']})")
            return (f"quick_scan_org: a quick scan of {org_name!r} today found nothing usable. Ask the user "
                    "where and on what it works.")
        if prior:
            found, name = prior["findings"] or [], prior["canonical_name"] or prior["entity_name"]
            origin = f"a research brief saved on {prior['researched_on']:%d %b %Y}, reused with no new search"
        else:
            if (refused := await _may_search(pool, settings)) is not None:
                return refused
            if (row := await quick_scan.claim(pool, org_name, "org", key, scan_org.QUICK_SCAN_ORG, user)) is None:
                return (f"quick_scan_org: today's research under {org_name!r} is already on file and is not a quick "
                        "scan. Ask the user where and on what it works.")
            try:
                results, read = await asyncio.wait_for(_search_and_read_org(org_name, settings), scan.SCAN_SECONDS)
            except TimeoutError:
                return f"quick_scan_org: the quick scan of {org_name!r} did not finish in {scan.SCAN_SECONDS} s."
            urls = [r["url"] for r in results]
            found = scan_org.findings(org_name, read, set(urls)) if read and read.is_this_org else []
            if found and (held := await quick_scan.held_org(pool, read.canonical_name or org_name, read.website)):
                if missed := scan_org.brief(org_name, read, [], urls, status="not_found"):
                    await quick_scan.finish(pool, row, missed)  # keeps the name the repeat looks up again
                return _held_reply("quick_scan_org", org_name, held, f"org:{held['id']}", f"compare_fit(org_id={held['id']})")
            if not found:
                status = "wrong_entity" if read and not read.is_this_org else "not_found"
                if missed := scan_org.brief(org_name, read, [], urls, status=status):
                    await quick_scan.keep_brief(pool, row, missed)
                return (f"quick_scan_org: a web search for {org_name!r} found nothing about its work. Ask the user "
                        "where and on what it works.")
            name = read.canonical_name or org_name
            if research := scan_org.brief(org_name, read, found, urls):
                await quick_scan.keep_brief(pool, row, research)
            origin = "two web searches today, not yet checked by a person"
        tax, known, pops = await matching.scan_reference(pool, timeout_ms=settings.sql_timeout_ms)
        place_ids, theme_ids, population_ids, unplaced = scan_org.ids(found, tax, pops, known)
        lines = [f"Quick scan · {name} · not in Sangam; facts from {origin}.", "",
                 "facts:", *scan.facts(found, unplaced), ""]
        if not (place_ids or theme_ids):
            return "\n".join([*lines, ("found neither a place nor a theme Sangam knows: compare_fit cannot "
                                        "match it. Ask the user where and on what it works.")])
        return "\n".join([*lines, (f"for compare_fit: places={place_ids} themes={theme_ids} "
                                    f"populations={population_ids}")])
    except Exception as exc:  # noqa: BLE001 - errors are return values: a raise aborts the run
        return f"quick_scan_org failed: {type(exc).__name__}: {exc}"


# What a person reads while each tool runs (make tool-labels).
label(compare_fit, 'Comparing funders')
label(quick_scan_funder, 'Quickly checking the web for this funder', '{funder_name}')
label(quick_scan_org, 'Quickly checking the web for this organisation', '{org_name}')
