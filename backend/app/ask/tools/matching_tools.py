"""compare_fit: an organisation against funders, judged and scored in code under match-v3."""

from __future__ import annotations

import asyncio
import re
import uuid
from collections import Counter
from typing import Any

from langchain_core.tools import tool

from app.agentkit.models import resolve_model
from app.core.config import get_settings
from app.core.security import chat_user_id
from app.db.pool import get_pool
from app.matching import rubric, scan
from app.matching.assessment import Match
from app.matching.match import match
from app.matching.rubric import RUBRIC_VERSION
from app.matching.rules import FunderProfile, OrgProfile, Places, has_places_or_themes
from app.repositories import matching, quick_scan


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


def render(result: dict, *, shortlist: bool) -> str:
    """compare()'s result as text, one fact per line, so an oversized reply still pages."""
    matches = result["matches"]
    # Named funders with nothing shared stay in matches with a null score; the header counts them as not scored.
    scored = [m for m in matches if m["score"] is not None]
    tiers = Counter(m["tier"] for m in scored)
    not_scored = result["not_scored"]
    unscored = len(matches) - len(scored) + sum(len(v) for v in not_scored.values())
    by_tier = " · ".join(f"{tiers[t]} {t}" for t in ("strong", "medium", "weak") if tiers[t])
    lines = [
        f"compare_fit · {result['org']} · rubric {result['rubric']} · {result['funders_checked']} funders checked",
        f"scored {len(scored)}" + (f": {by_tier}" if by_tier else "") + f" · not scored {unscored}",
    ]
    unknown = Counter(c["criterion"] for m in scored for c in m["criteria"] if c["status"] == "unknown")
    if unknown:
        lines.append(f"unknown across the {len(scored)} scored: "
                     + ", ".join(f"{label} {n}" for label, n in unknown.most_common()))

    full = [m for m in matches if not shortlist or m["tier"] in ("strong", "medium")][:FULL_DETAIL_MAX if shortlist else None]
    short = [m for m in matches if m not in full]
    for n, entry in enumerate(full, 1):
        lines += ["", *_full(n, entry, summary=not shortlist)]
    if short:
        lines += ["", "one line each; compare_fit(org_id, funder_ids) gives any of them in full:"]
        lines += [f"- {_headline(e)} · {_gap(e)}" for e in short]
    if not_scored["nothing_in_common_recorded"]:
        lines += ["", "not scored, nothing in common recorded: " + ", ".join(not_scored["nothing_in_common_recorded"])]
    if not_scored["funder_has_nothing_recorded"]:
        lines += ["", "not scored, the funder has nothing recorded (unknown, not a poor fit): "
                  + ", ".join(not_scored["funder_has_nothing_recorded"])]
    return "\n".join(lines)


def compare(org: OrgProfile, funders: list[FunderProfile], places: Places, *, shortlist: bool) -> dict:
    matches = [match(org, f, places) for f in funders]
    has_data = {f.id: has_places_or_themes(f) for f in funders}
    shown = [m for m in matches if m.score or not shortlist]
    shown.sort(key=lambda m: (TIERS.index(m.tier), -(m.score["of_100"] if m.score else 0), m.funder_name.lower()))
    unscored = [m for m in matches if m.score is None and shortlist]
    return {
        "org": f"{org.name} [org:{org.id}]",
        "rubric": RUBRIC_VERSION,
        "funders_checked": len(funders),
        "matches": [_entry(m) for m in shown],
        "not_scored": {
            # Recorded on both sides with nothing shared: a real non-fit.
            "nothing_in_common_recorded": [f"{m.funder_name} [funder:{m.funder_id}]"
                                           for m in unscored if has_data[m.funder_id]],
            # The funder has no places or themes recorded: unknown, never a non-fit.
            "funder_has_nothing_recorded": [f"{m.funder_name} [funder:{m.funder_id}]"
                                            for m in unscored if not has_data[m.funder_id]],
        },
    }


@tool
async def compare_fit(org_id: int, funder_ids: list[int] | None = None) -> str:
    """Score one organisation against funders under the match-v3 rubric, from the database, in one call.

    Args:
        org_id: the organisation's id (resolve the name with db_query first).
        funder_ids: the funders to score. Omit it to check every funder: those sharing a place or
            a theme are scored, the rest are listed under not_scored.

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
    scored: nothing in common recorded, and nothing recorded at all (unknown, never a poor fit).
    An unknown criterion is left out of the score, never counted as zero. Every figure is
    computed in code from recorded rows: repeat it, never recompute or re-judge it.

    Only Sangam staff and the organisation's stewards and admins may run it. For anyone else it
    returns "compare_fit refused": report that plainly, and never assemble a match from db_query.
    """
    try:
        if not await matching.may_run(get_pool(), chat_user_id.get(), org_id):
            return (f"compare_fit refused: running a match for organisation {org_id} is for its stewards, "
                    "admins and Sangam staff.")
        org, funders, places = await matching.load(
            get_pool(), org_id, funder_ids, timeout_ms=get_settings().sql_timeout_ms
        )
        if org is None:
            return f"compare_fit failed: no organisation with id {org_id}"
        if funder_ids and (missing := sorted(set(funder_ids) - {f.id for f in funders})):
            return f"compare_fit failed: no funder with id {', '.join(map(str, missing))}"
        shortlist = funder_ids is None
        return render(compare(org, funders, places, shortlist=shortlist), shortlist=shortlist)
    except Exception as exc:  # noqa: BLE001 - errors are return values: a raise aborts the run
        return f"compare_fit failed: {exc}"


# A scanned funder has no row: compare() still writes its marker, and a marker for id 0 would cite nothing.
NO_ROW = re.compile(r" ?\[(?:funder|activity):0\]")


async def _keep_attempt(pool: Any, funder_name: str, user: Any, research: Any = None, failed: bool = False) -> None:
    """Every search leaves a row under the typed name so a repeat finds it; a failed one gets a slug of its own."""
    reason = scan.QUICK_SCAN_FAILED if failed else scan.QUICK_SCAN
    research = research or scan.brief(funder_name, None, [], [], status="not_found", reason=reason)
    if research:
        key = f"{scan.slug(funder_name)}-failed-{uuid.uuid4().hex[:8]}" if failed else scan.slug(funder_name)
        await quick_scan.save_brief(pool, research, key, user)


async def _search_and_read(name: str, settings: Any) -> tuple[list[dict[str, Any]], scan.Scan | None]:
    results = await scan.search(name, settings.tavily_api_key)
    return results, (await scan.read(resolve_model(settings.utility_model), name, results) if results else None)


@tool
async def quick_scan_funder(funder_name: str, org_id: int) -> str:
    """Score one organisation against a funder Sangam does NOT hold, from two quick web searches, in about 10 s.

    Call it only after db_query found no funder by that name, when the user asks how the organisation fits
    that funder. Call it once per question. It reads the web for the funder's type, CSR status, themes, who
    it serves, grant band, yearly giving, the places it works in and how to apply, then scores the fit with the same
    match-v3 rules as compare_fit. A funder Sangam holds is refused with its id: use compare_fit for it.

    Args:
        funder_name: the funder's name as the user gave it, e.g. "Azim Premji Foundation". A name only:
            never a web address, an email or anything else.
        org_id: the organisation's id (resolve the name with db_query first).

    Returns text: a QUICK SCAN header, then the score in compare_fit's layout, then the facts it rests on,
    one per line with the website each came from. Nothing in it is a Sangam record yet: say it is a quick
    scan, name the website beside each fact, and repeat "judged on N of 100". The facts are kept as a
    draft brief that Sangam staff can review in Scout.

    Only Sangam staff and the organisation's stewards and admins may run it. For anyone else it returns
    "quick_scan_funder refused": report that plainly.
    """
    try:
        if problem := scan.name_problem(funder_name):
            return f"quick_scan_funder refused: {problem}."
        pool, settings, user = get_pool(), get_settings(), chat_user_id.get()
        if not await matching.may_run(pool, user, org_id):
            return (f"quick_scan_funder refused: a fit for organisation {org_id} is for its stewards, admins and "
                    "Sangam staff.")
        if held := await quick_scan.held_funder(pool, funder_name):
            likely = "is likely" if held["method"] == "trigram" else "is"
            return (f"quick_scan_funder: Sangam already holds this funder: {funder_name!r} {likely} "
                    f"{held['name']} [funder:{held['id']}]. Call compare_fit({org_id}, [{held['id']}]) instead.")
        org, _, places = await matching.load(pool, org_id, [], timeout_ms=settings.sql_timeout_ms)
        if org is None:
            return f"quick_scan_funder failed: no organisation with id {org_id}"
        prior = await quick_scan.recent_brief(pool, [scan.slug(funder_name)], scan.QUICK_SCAN)
        if prior and prior["status"] not in ("complete", "partial"):
            return (f"quick_scan_funder: a quick scan of {funder_name!r} today found no usable facts or did "
                    "not finish. Ask the user for the funder's full name, or try again tomorrow.")
        if prior:
            found, name = prior["findings"] or [], prior["canonical_name"] or prior["entity_name"]
            origin = f"a research brief saved on {prior['researched_on']:%d %b %Y}, reused with no new search"
        else:
            if await quick_scan.scans_today(pool, scan.QUICK_SCANS) >= settings.quick_scan_daily_cap:
                return "quick_scan_funder refused: today's quick scans are used up. Try again tomorrow."
            if not settings.tavily_api_key:
                return "quick_scan_funder failed: web search is not configured here."
            try:
                results, read = await asyncio.wait_for(_search_and_read(funder_name, settings), scan.SCAN_SECONDS)
            except TimeoutError:
                await _keep_attempt(pool, funder_name, user, failed=True)
                return (f"quick_scan_funder: the quick scan of {funder_name!r} did not finish in "
                        f"{scan.SCAN_SECONDS} s. Say so; it counts toward today's cap.")
            except Exception:
                await _keep_attempt(pool, funder_name, user, failed=True)
                raise
            urls = [r["url"] for r in results]
            found = scan.findings(funder_name, read, set(urls)) if read and read.is_this_funder else []
            if not found:
                status = "wrong_entity" if read and not read.is_this_funder else "not_found"
                await _keep_attempt(pool, funder_name, user, scan.brief(funder_name, read, [], urls, status=status))
                if status == "wrong_entity":
                    return (f"quick_scan_funder: the pages found are about a different organisation, not "
                            f"{funder_name!r}. Ask the user for the funder's full name.")
                return f"quick_scan_funder: a web search for {funder_name!r} found none of the facts a fit needs."
            name = read.canonical_name or funder_name
            await _keep_attempt(pool, funder_name, user, scan.brief(funder_name, read, found, urls))
            origin = "two web searches today, not yet checked by a person"
        tax = await matching.taxonomy(pool, timeout_ms=settings.sql_timeout_ms)
        funder, unplaced = scan.profile(name, found, tax, places)
        scored = NO_ROW.sub("", render(compare(org, [funder], places, shortlist=False), shortlist=False))
        return "\n".join([
            f"quick_scan_funder · {name} · QUICK SCAN: not in Sangam; facts from {origin}.",
            scored, "", "facts the score rests on:", *scan.facts(found, unplaced)])
    except Exception as exc:  # noqa: BLE001 - errors are return values: a raise aborts the run
        return f"quick_scan_funder failed: {type(exc).__name__}: {exc}"
