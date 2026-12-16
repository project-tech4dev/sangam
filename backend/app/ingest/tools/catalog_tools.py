"""What the catalog already holds, what it expects, and the two steps that write to it.

Read-only but for `promote_research`, which moves saved research through `promote.py` (a person answers what is not obvious), and
`record_registry_check`, which records a staff member's own registry check through `manual_checks.py`.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from typing import Any

from langchain_core.tools import tool

from app.agentkit.labels import label
from app.core.security import CallerScope, chat_user_id
from app.db.pool import get_pool
from app.ingest.caller import scope, staff_only
from app.ingest.catalog import manual_checks
from app.ingest.catalog.matcher import resolve_funder, resolve_org
from app.ingest.catalog.promote import promote
from app.ingest.catalog.save import ENTITY_KEYS, SaveRefused, held_per_concept, research_rows, save_to_catalog
from app.ingest.catalog.writer import Gate, slugify
from app.ingest.refresh import compare, decision, fetch_status, service
from app.ingest.research import coverage, draft
from app.ingest.research import saved as saved_research
from app.ingest.research.expectations import (
    CONCEPTS,
    concepts_for,
    expected_fields,
    recent_fiscal_years,
)
from app.ingest.research.finding_types import FINDING_MODELS, FindingBase
from app.ingest.research.source_class import own_domains
from app.repositories import source_checks

logger = logging.getLogger(__name__)


@tool
async def funder_dossier(name: str, entity_kind: str = "funder") -> str:
    """Everything the catalog already holds about a funder or an NGO. Read this BEFORE researching.

    Research fills gaps; it does not rediscover what is already recorded. This
    also gives you the baseline for the comparison you report at the end: what
    matches, what is new, what conflicts.

    A missing section means NOT RECORDED. It never means zero spending, no
    partners, no impact or no geography — say "not recorded", never "none".

    Args:
        name: the organisation, as the user asked for it.
        entity_kind: 'funder' (the default) reads the funder tables; 'org'
               reads an NGO's. A parameter rather than a second tool, so there
               is one dossier to name in one prompt.
    """
    refusal = _reject_unknown(entity_kind)
    if refusal:
        return refusal
    entity_table, _, sections = _BY_KIND[entity_kind]
    noun = "funder" if entity_kind == "funder" else "organisation"
    # Both tables carry these; funder_type and india_csr are a funder's
    # and org_kind and legal_form are an NGO's, so the head line differs.
    head = (
        "id, name, slug, registry_status, funder_type, website, parent_id, india_csr, cin, aliases, "
        "intake_mode, funds_external, typical_duration_months, grant_size_min, grant_size_max"
        if entity_kind == "funder"
        else "id, name, slug, registry_status, org_kind, legal_form, registration_date, cohort, website, "
        "aliases, staff_count, staff_count_note, source_type, evidence"
    )
    caller = scope()
    try:
        pool = get_pool()
        async with pool.connection() as conn:
            # Column and table names come from the branch above, never a caller.
            rows = await (
                await conn.execute(
                    f"SELECT {head} FROM {entity_table} "
                    "WHERE name ILIKE %s OR similarity(name, %s) >= 0.4 "
                    "ORDER BY similarity(name, %s) DESC LIMIT 5",
                    (f"%{name}%", name, name),
                )
            ).fetchall()
            rows = [r for r in rows if _listed(caller, entity_kind, r)]
            # A shared word is not a match: "Infosys Foundation" scored 0.48 against "SBI Foundation".
            match = await (resolve_funder if entity_kind == "funder" else resolve_org)(conn, name)
            top = next((r for r in rows if r["id"] == match.entity_id), None) if match.resolved else None
            if match.resolved and top is None:
                top = await (
                    await conn.execute(f"SELECT {head} FROM {entity_table} WHERE id = %s", (match.entity_id,))
                ).fetchone()
            if top is not None and not _listed(caller, entity_kind, top):
                top = None
            if top is None:
                close = ", ".join(f"{r['name']} [{entity_kind}:{r['id']}]" for r in rows)
                return (
                    f"No {noun} in the catalog matches {name!r}. Everything you find is a NEW "
                    f"RECORD. That is not evidence the {noun} is absent from the sector."
                    + (f"\nClose names in the catalog, NOT the same {noun} unless a person confirms: "
                       f"{close}" if close else "")
                )
            rows = [top, *(r for r in rows if r["id"] != top["id"])]
            fid = top["id"]
            out = [
                f"{entity_table} [{entity_kind}:{fid}] {top['name']} ({top['slug']})",
                "  " + " ".join(
                    f"{k}={top[k] if top[k] is not None else 'not recorded'}"
                    for k in top
                    if k not in ("id", "name", "slug")
                ),
            ]
            if len(rows) > 1:
                others = ", ".join(f"{r['name']} [{entity_kind}:{r['id']}]" for r in rows[1:])
                out.append(f"  other rows with a similar name: {others}")

            for label, sql in sections:
                found = [r for r in await (await conn.execute(sql, (fid,))).fetchall() if _readable(caller, r)]
                if not found:
                    out.append(f"\n{label}: NOT RECORDED")
                    continue
                out.append(f"\n{label} ({len(found)}):")
                out += [f"  {_row(r)}" for r in found[:20]]
                if len(found) > 20:
                    out.append(f"  … and {len(found) - 20} more")
        return "\n".join(out)
    except Exception as exc:  # noqa: BLE001
        return f"funder_dossier failed: {exc}"


def _row(r: Any) -> str:
    return " ".join(f"{k}={v}" for k, v in r.items() if v is not None and k != "id" and not k.startswith("_"))


def _readable(caller: CallerScope, r: Any) -> bool:
    """RLS on the owner pool: a private row (`_public` false) is staff's, or its own org's (`_org`)."""
    return r.get("_public", True) or caller.can_read_org(r.get("_org"))


def _listed(caller: CallerScope, kind: str, r: Any) -> bool:
    """A hidden funder is staff's; a hidden NGO is its own people's too, as funders_read and orgs_read say."""
    if r.get("registry_status") != "hidden" or caller.is_staff:
        return True
    return kind == "org" and caller.can_read_org(r["id"])


# Read-only, fixed SQL, one query per concept the research brief targets.
# contacts deliberately omits email and phone: the catalog withholds them.
_DOSSIER_SECTIONS: tuple[tuple[str, str], ...] = (
    (
        # Its standing bar, which is NOT the same question as whether a call is
        # open. Labelled so a reader cannot mistake "what the funder requires"
        # for "whether anybody qualifies" — nothing here judges an applicant.
        "eligibility (the funder_eligibility document: what it REQUIRES of applicants; not a judgement on any)",
        """
        SELECT id AS document_id, title, as_of, source_url, left(content_md, 1500) AS text,
               is_public AS _public, org_id AS _org
        FROM documents WHERE funder_id = %s AND doc_type = 'funder_eligibility'
        ORDER BY fetched_at DESC NULLS LAST, id DESC LIMIT 1
        """,
    ),
    (
        # Without this section an rfps write is invisible to the catalog-writer's
        # own verification step, and a researcher cannot tell a funder with no
        # calls from a funder nobody has checked. A missing section means NOT
        # RECORDED, as the tool's docstring says of every section.
        "rfps (open calls; requirements here are the CALL's, not the standing bar above)",
        """
        SELECT title, status, deadline, amount_min, amount_max, url FROM rfps
        WHERE funder_id = %s ORDER BY deadline DESC NULLS LAST
        """,
    ),
    (
        "funder_csr_years (amounts in INR)",
        """
        SELECT fiscal_year, prescribed_csr, total_spent, average_net_profit, unspent_transferred,
               local_area_spent, source_name
        FROM funder_csr_years WHERE funder_id = %s ORDER BY fiscal_year
        """,
    ),
    (
        "funder_activity kind='spend' (filed lines, INR; domain and theme are INFERRED unless confirmed)",
        """
        SELECT a.fiscal_year, a.project_name, a.amount, a.outlay, a.partner_name, a.implementation_mode,
               a.designation, d.code AS domain, t.code AS theme, a.classified_by, a.classification_confirmed,
               a.is_public AS _public
        FROM funder_activity a
        LEFT JOIN tags d ON d.id = a.domain_tag_id LEFT JOIN tags t ON t.id = a.theme_tag_id
        WHERE a.funder_id = %s AND a.kind = 'spend' ORDER BY a.fiscal_year, a.id
        """,
    ),
    (
        "funder_activity kind='footprint' (where the work actually ran)",
        """
        SELECT a.fiscal_year, a.name_as_printed, s.name AS state, l.name AS location, a.is_public AS _public
        FROM funder_activity a
        LEFT JOIN locations s ON s.id = a.state_location_id LEFT JOIN locations l ON l.id = a.location_id
        WHERE a.funder_id = %s AND a.kind = 'footprint' ORDER BY a.fiscal_year, a.id
        """,
    ),
    (
        "funder_locations (STATED, not proof of spending)",
        """
        SELECT fl.role, l.name AS location FROM funder_locations fl
        JOIN locations l ON l.id = fl.location_id WHERE fl.funder_id = %s
        """,
    ),
    (
        ("funder_activity kind='partner' (named partners and grants; an amount, INR, is what the partner "
         "received, and a multi-year grant's whole amount sits on its start year)"),
        """
        SELECT fiscal_year, partner_name, partner_canonical, partner_kind, project_name, outlay, amount,
               start_date, end_date, relationship_status, partner_org_id, is_public AS _public
        FROM funder_activity WHERE funder_id = %s AND kind = 'partner' ORDER BY fiscal_year, id
        """,
    ),
    (
        "funder_activity kind='programme' (the funder's OWN programme totals; never add them to spend)",
        """
        SELECT a.fiscal_year, p.name AS programme, a.amount, d.code AS domain, t.code AS theme,
               a.classification_confirmed, a.is_public AS _public
        FROM funder_activity a JOIN programs p ON p.id = a.program_id
        LEFT JOIN tags d ON d.id = a.domain_tag_id LEFT JOIN tags t ON t.id = a.theme_tag_id
        WHERE a.funder_id = %s AND a.kind = 'programme' ORDER BY a.fiscal_year, p.name
        """,
    ),
    (
        "programs",
        """
        SELECT name, kind, status, start_date, end_date FROM programs
        WHERE funder_id = %s ORDER BY kind, name
        """,
    ),
    (
        "metrics",
        """
        SELECT name, value, unit, period, stage, method FROM metrics
        WHERE funder_id = %s ORDER BY period
        """,
    ),
    (
        "contacts",
        """
        SELECT name, role, kind, verified, is_public AS _public, org_id AS _org FROM contacts WHERE funder_id = %s
        """,
    ),
    (
        "documents",
        """
        SELECT title, doc_type, as_of, source_url, is_public AS _public, org_id AS _org FROM documents
        WHERE funder_id = %s ORDER BY as_of
        """,
    ),
)

# The org side. Not a rewrite of the tuple above with a different column: an
# NGO's facts live in different tables, and the four shared ones (programs,
# metrics, contacts, documents) are the same query with the other foreign key.
_ORG_DOSSIER_SECTIONS: tuple[tuple[str, str], ...] = (
    (
        ("org_identifiers (current = 'registered' or 'provisional' with a number; 'applied' is not a "
         "registration; 'check_blocked' is not 'valid')"),
        """
        SELECT id_type, id_value, status, valid_until, application_ref, is_current, source_type, evidence,
               is_public AS _public, org_id AS _org
        FROM org_identifiers WHERE org_id = %s ORDER BY id_type, is_current DESC, id
        """,
    ),
    (
        "org_financials (amounts in INR)",
        """
        SELECT fiscal_year, total_income, program_spend, non_program_spend,
               foreign_contribution, foreign_unspent, is_audited, source_type, evidence
        FROM org_financials WHERE org_id = %s ORDER BY fiscal_year
        """,
    ),
    (
        "org_locations",
        """
        SELECT ol.role, l.name AS location FROM org_locations ol
        JOIN locations l ON l.id = ol.location_id WHERE ol.org_id = %s
        """,
    ),
    (
        "programs",
        """
        SELECT name, kind, status, start_date, end_date FROM programs
        WHERE org_id = %s ORDER BY kind, name
        """,
    ),
    (
        "funder_activity kind='partner' naming this organisation (grants received; amount INR)",
        """
        SELECT a.fiscal_year, f.name AS funder, a.project_name, a.amount, a.relationship_status,
               a.start_date, a.end_date, a.is_public AND f.registry_status <> 'hidden' AS _public
        FROM funder_activity a JOIN funders f ON f.id = a.funder_id
        WHERE a.partner_org_id = %s AND a.kind = 'partner' ORDER BY a.fiscal_year, a.id
        """,
    ),
    (
        "metrics",
        """
        SELECT name, value, unit, period, stage, method FROM metrics
        WHERE org_id = %s ORDER BY period
        """,
    ),
    (
        "contacts",
        """
        SELECT name, role, kind, verified, is_public AS _public, org_id AS _org FROM contacts WHERE org_id = %s
        """,
    ),
    (
        "documents",
        """
        SELECT title, doc_type, as_of, source_url, is_public AS _public, org_id AS _org FROM documents
        WHERE org_id = %s ORDER BY as_of
        """,
    ),
)

# Everything that differs between a funder run and an org run, in one place, so
# that adding a kind is adding a row rather than editing four `if`s.
_BY_KIND: dict[str, tuple[str, str, tuple[tuple[str, str], ...]]] = {
    # kind -> (entity table, foreign key, dossier sections)
    "funder": (*ENTITY_KEYS["funder"], _DOSSIER_SECTIONS),
    "org": (*ENTITY_KEYS["org"], _ORG_DOSSIER_SECTIONS),
}


def _reject_unknown(entity_kind: str) -> str | None:
    """`unknown` is a save-time value, never a research target.

    It is what a not_found or wrong_entity row is saved as, and legacy rows
    hold it, so the column keeps it. But a run that has not decided which kind
    it is researching cannot be given a target list: it would get a funder's,
    which is how an NGO ended up aimed at the funder tables.
    """
    if entity_kind in _BY_KIND:
        return None
    return (
        f"REFUSED: entity_kind must be 'funder' or 'org', not {entity_kind!r}. Decide first: "
        f"one search answers it. A company, corporate foundation or trust that GIVES money is "
        f"'funder' — BSE/NSE, MCA, csr.gov.in, a CSR annexure. An organisation that RECEIVES "
        f"it is 'org' — NGO-Darpan, GuideStar India, a 12A/80G page. Say which and why, then "
        f"call this again."
    )


@tool
async def research_goals(name: str, entity_kind: str, years: str = "", top_up: str = "") -> str:
    """What to look for, derived from what the database expects. Call this FIRST.

    The catalog has a column for every fact worth finding, and this reads that
    list rather than repeating it: per concept, the fields a source could state,
    which of them the row cannot be written without, and what is already held
    for this entity. Research the gaps.

    Args:
        name: the organisation, as the user asked for it.
        entity_kind: 'funder' for a company, corporate foundation or trust that
               GIVES money; 'org' for an NGO that RECEIVES it. Required, and
               'unknown' is refused: the two get different tables, and an NGO
               aimed at a funder's has nowhere to put its 12A, 80G or FCRA.
        years: comma-separated fiscal years, e.g. 'FY2024-25,FY2023-24'.
               Empty means the three most recent reportable years.
        top_up: the research slug, ONLY when your task says this run is a top-up and names it
               (top_up=<slug>). Then the goals are what that saved research left open, and pages it
               read answer ALREADY READ. Empty is a full research, whatever was saved before.
    """
    refusal = _reject_unknown(entity_kind)
    if refusal:
        return refusal
    entity_table, _, _ = _BY_KIND[entity_kind]
    try:
        wanted = [y.strip() for y in years.split(",") if y.strip()] or list(recent_fiscal_years())
        pool = get_pool()
        async with pool.connection() as conn:
            # entity_table comes from _BY_KIND, a module constant, never a caller.
            row = await (
                await conn.execute(
                    f"SELECT id, name FROM {entity_table} "
                    "WHERE name ILIKE %s OR similarity(name, %s) >= 0.4 "
                    "ORDER BY similarity(name, %s) DESC LIMIT 1",
                    (f"%{name}%", name, name),
                )
            ).fetchone()
            held = await held_per_concept(conn, row["id"], entity_kind) if row else {}
            sites = await own_domains(conn, entity_kind, name)
            # The slug the supervisor's task names, never a name match no model saw ("Infosys" finds its foundation).
            saved = await saved_research.by_slug(conn, top_up.strip(), entity_kind, wanted) if top_up.strip() else None
        if top_up.strip() and saved is None:
            return f"No saved {entity_kind} research has the slug {top_up!r}. Call research_goals again without top_up."
        if (current := draft.CURRENT.get()) is not None:
            current.slug = saved.slug if saved else None
            current.entity_kind = entity_kind
            current.subject = name
            current.own_domains = list(dict.fromkeys([*current.own_domains, *sites]))
            draft.restamp(current)

        out = [
            (f"Research goals for {name!r}. These are the database's columns, not a wish list — "
             f"a field marked REQUIRED is one the row cannot be written without."),
            (f"\nYears to cover: {', '.join(wanted)}. Recurrence is the signal, so ask each year "
             f"separately and never mix them in one record."),
        ]
        noun = "funder" if entity_kind == "funder" else "organisation"
        out.append(
            f"\nIn the catalog as [{entity_kind}:{row['id']}] {row['name']}."
            if row
            else f"\nNothing in the catalog matches {name!r}. Everything you find is a NEW RECORD. "
            f"That is not evidence the {noun} is absent from the sector."
        )

        out += saved_research.goal_lines(saved)
        wanted_concepts = concepts_for(entity_kind)
        if entity_kind == "org":
            out.append(
                "\nThis is an NGO, so these are the org tables: its registrations are 12A, 80G "
                "and FCRA, not a CSR-1, and its money is income and programme spend rather than "
                "a Section 135 obligation. Every concept below promotes, and every finding names "
                "its source_type and evidence_tier: a blank is always filled, a stronger source "
                "replaces a weaker one, and any other disagreement is kept and reported as a conflict."
            )
        for concept in wanted_concepts:
            spec = CONCEPTS[concept]
            target = spec.table + (f" ({spec.row_filter[0]}='{spec.row_filter[1]}')" if spec.row_filter else "")
            fields = expected_fields(concept)
            count, seen_years = held.get(concept, (0, []))
            state = f"{count} row(s) held" if count else "NOT RECORDED"
            if seen_years:
                missing = [y for y in wanted if y not in seen_years]
                state += f", years {', '.join(sorted(seen_years))}"
                state += f" — still missing {', '.join(missing)}" if missing else " — years covered"
            out.append(f"\n{concept} -> {target}: {state}")
            out += [f"    {f.describe()}" for f in fields]
            if model := FINDING_MODELS.get(concept):
                # The rules a column list cannot carry ("REQUIRED with a theme"); the save's schema used to.
                described = {f.name for f in fields} | set(FindingBase.model_fields)
                out += [f"    {k}: {v.description}" for k, v in model.model_fields.items()
                        if v.description and k not in described]
                keys = [k for k in model.model_fields if k != "source_class"]
                out.append(f"    keys: {', '.join(keys)}; any other key is dropped")

        out.append(
            "\nFields nothing can fill are as useful as fields you fill: say which you looked "
            "for and did not get, and record each with record_findings as a gap: blocked if the source "
            "could not be read, not_stated if it was read and does not say, not_reached if the run "
            "stopped first. A field left with neither is saved as not_reached: you never looked."
        )
        return "\n".join(out)
    except Exception as exc:
        logger.exception("research_goals failed")
        return f"research_goals failed: {type(exc).__name__}: {exc}"


def _comparison(plan: dict[str, Any]) -> dict[str, Any]:
    """The plan grouped the way a person reads it, case by case."""
    items = plan.get("plan", {}).get("items", [])
    group = {2: "updated", 3: "older_or_undated", 4: "close_match", 5: "new"}
    out: dict[str, Any] = {"slug": plan["slug"], "entity": plan["entity"],
                           "same": plan.get("plan", {}).get("same", 0),
                           **{name: [] for name in group.values()},
                           "held": plan["held"], "not_promoted": plan["reasons"]}
    for item in items:
        out[group[item["case"]]].append(item)
    return out


@tool
async def compare_with_catalog(slug: str) -> str:
    """Compare one entity's saved research with what the catalog already holds. Writes nothing.

    Every finding lands in one of five cases. Same value: nothing to do. Same row, newer or
    as-recent source: `updated`, saved without asking. Same row, older or undated source:
    `older_or_undated`, a person chooses update or keep. A close but not exact name, e.g.
    "Nanhi Kali" against a stored "Project Nanhi Kali": `close_match`, a person chooses update
    that row, new row, or skip. Nothing close: `new`, saved without asking.

    Call it after research is saved and before catalog-writer. Summarise `older_or_undated`
    and `close_match` in one line each, citing the stored row; the person answers when the
    writer asks. An NGO keeps its own rule (blanks are filled, conflicts are reported), so
    this compares funders only.

    Args:
        slug: the researched entity, as save_research returned it.
    """
    try:
        pool = get_pool()
        rows = await research_rows(pool, slug)
        if not rows:
            return f"No saved research for {slug!r}. Research first."
        row = rows[0]
        if row.get("entity_kind") == "org":
            return (f"{slug} is an NGO: promotion fills its blanks and reports every conflict, so there "
                    "is nothing to ask before saving.")
        async with pool.connection() as conn:
            plan = await promote(conn, row, gate=Gate(plan=True))
        return json.dumps(_comparison(plan), default=str)
    except Exception as exc:
        logger.exception("compare_with_catalog failed")
        return f"compare_with_catalog failed: {type(exc).__name__}: {exc}"


@tool
async def coverage_report(slug: str) -> str:
    """What one entity's research was expected to find, what it found, and why the rest is missing. Writes nothing.

    Expected is the catalog's own list for that kind of organisation: every concept, each
    year-bound concept once per year asked, and every field. Each missing cell carries one
    reason: not attempted (no finding and no gap recorded), not stated (a source was read
    and does not say), blocked (the source could not be read), or found, not written (the
    catalog has nowhere to put it). Percentages are of the expected cells and fields.

    Call it after each researcher returns and again after each catalog write, and print the
    output exactly as returned. Never restate it as prose or recompute a number.

    Args:
        slug: the researched entity, as save_research returned it.
    """
    try:
        pool = get_pool()
        rows = await research_rows(pool, slug, vault=True)
        if not rows:
            return f"No saved research for {slug!r}. Research first."
        row = rows[0]
        report = None
        if row.get("entity_kind") != "org":
            async with pool.connection() as conn:
                report = await promote(conn, row, gate=Gate(plan=True))
        return coverage.render(coverage.compute(row, report=report))
    except Exception as exc:
        logger.exception("coverage_report failed")
        return f"coverage_report failed: {type(exc).__name__}: {exc}"


def _top_up_task(saved: Any, items: str) -> str:
    return (f"launch ONE entity-researcher, its task naming {saved.name!r} and saying it is a top-up with "
            f"top_up={saved.slug!r} of {items}")


def _asked_top_up(saved: Any, asked: list[str], rest: str) -> str:
    """A top-up that names the fields the person asked for, which are worth a run even after a source did not state them."""
    if not asked:
        return _top_up_task(saved, rest)
    named = f"what the person asked for ({'; '.join(asked)}), even where a saved gap says not stated or blocked"
    return _top_up_task(saved, f"{named}, and {rest}")


def _changes_next(slug: str, verdict: str | None, changed: list[str], saved: Any, unread: int = 0,
                  opened: int = 0, asked: list[str] = ()) -> str:
    """What the supervisor does with a free check's decision; it never waits on the person."""
    to_try = len(saved.to_try)
    rest = f"the {to_try} items research_goals will list" if to_try else "what research_goals lists as open"
    top_up = _asked_top_up(saved, list(asked), rest) if saved.worth_a_run or asked else ""
    # A full research is told to leave settled gaps alone, so it must be told what the person asked for.
    full = (f", and name in its task what the person asked for ({'; '.join(asked)}), even where a saved gap says "
            "not stated or blocked" if asked else "")
    if verdict == decision.NOTHING and unread and not opened:
        return (f"NEXT: none of its {unread} sources could be opened, so nothing was checked and it may be out of "
                f"date: research it in full as usual{full}.")
    if verdict == decision.NOTHING and unread:
        known = f"{unread} sources could not be opened, so the rest are unchanged but not all of it is known current"
        return f"NEXT: {known}; {top_up}." if top_up else f"NEXT: {known}. Launch no researcher; report that."
    if verdict == decision.FULL_PULL:
        return f"NEXT: most sources changed at once, so the site was rebuilt: research it in full as usual{full}."
    if verdict in (decision.REFRESH, service.NEEDS_JUDGE):
        report = (f"In your report, name what changed ({'; '.join(changed[:8])}) and say /import/check/{slug} "
                  "updates the saved facts from just those pages.")
        return f"NEXT: {top_up + '. ' if top_up else 'launch no researcher. '}{report}"
    if top_up:
        return f"NEXT: nothing changed; {top_up}. The saved findings are kept."
    return ("NEXT: nothing changed and nothing a new run could fill is open. Launch no researcher; report that the "
            "research is current.")


@tool
async def check_changes(name: str, asked: list[str] | None = None) -> str:
    """Whether an organisation's saved research is still current. Call it BEFORE researching an
    organisation Sangam researched before, and follow its NEXT line.

    Free: it fetches every page and report the saved research read, compares each with the version
    read then, and checks every saved fact is still on its page. No model is called; the check is
    recorded and shown at /import/check/<slug>. Staff only.

    Args:
        name: the organisation as asked for, or its research slug.
        asked: the fields the person named in their request that the catalog does not hold (a registration
            number, a year's income). Each one sends a top-up even when the last run tried it and found nothing.
    """
    if refusal := staff_only("check_changes"):
        return refusal
    caller = scope()
    asked = [a.strip() for a in asked or [] if a and a.strip()]
    try:
        pool = get_pool()
        wanted = list(recent_fiscal_years())
        async with pool.connection() as conn:
            saved = await saved_research.latest(conn, [name], None, wanted)
        if saved is None:
            return f"No saved research matches {name!r}. NEXT: research it in full as usual."
        slug = saved.slug
        try:
            run_id = await service.run(pool, slug, service.FREE, False, caller.user_id, user_email=caller.email)
        except service.NoBaseline:
            return (f"{slug}: its research does not record which versions it read, so there is nothing to compare. "
                    f"NEXT: {_asked_top_up(saved, asked, 'what research_goals lists as open')}.")
        except service.Busy:
            also = f"; {_asked_top_up(saved, asked, 'what research_goals lists as open')}" if asked else ""
            return (f"{slug}: a check of it is already running. NEXT: do not call check_changes again this turn{also}; "
                    f"report that a check is running and its result will be at /import/check/{slug}.")
        async with pool.connection() as conn:
            run = await source_checks.get_run(conn, run_id)
        if run is None or run["error"]:
            return (f"{slug}: the check failed ({run and run['error']}). "
                    f"NEXT: {_asked_top_up(saved, asked, 'what research_goals lists as open')}.")
        checks = [c for c in run["checks"] if c["status"] != "gap"]
        counts = Counter(c["status"] for c in checks)
        changed = [f"{c['url']} ({c['status']})" for c in checks
                   if c["status"] in (*decision.ACT_ON, compare.DIFFERS)]
        sources = ", ".join(f"{n} {status}" for status, n in sorted(counts.items())) or "none"
        return "\n".join([
            (f"Change check of the saved research for {saved.name} ({slug}, saved {saved.researched_on:%d %b %Y}, "
             f"{saved.findings} findings): {run['decision']}. Sources: {sources}."
             + (f" It matched by name, not slug: if {saved.name!r} is not the organisation asked for, ignore this "
                "and research it in full." if slug != slugify(name) else "")),
            (f"Open: {len(saved.gaps)} gaps, of which {len(saved.to_try) - len(saved.unanswered)} were not reached; "
             f"{len(saved.unanswered)} fields unanswered."),
            _changes_next(slug, run["decision"], changed, saved, unread=counts[fetch_status.UNVERIFIED],
                          opened=len(checks) - counts[fetch_status.UNVERIFIED], asked=asked),
        ])
    except Exception as exc:
        logger.exception("check_changes failed")
        return f"check_changes failed: {type(exc).__name__}: {exc}"


@tool
async def promote_research(slug: str = "", decisions: dict[str, str] | None = None) -> str:
    """Move saved research into the catalog, where a writer exists for it.

    Research and the catalog are different: a finding is what a source said,
    a catalog row is what the product answers from. This is the step between.

    Works on either kind. A funder's findings reach funders
    and the funder fact tables; an NGO's reach orgs, org_identifiers,
    org_financials and org_locations under the evidence-tier precedence rule —
    a weaker source never overwrites a stronger one, and a disagreement is
    reported as a conflict with both values and both sources, never resolved
    silently. Both kinds write the shared
    programmes, metrics, contacts and documents. A grant is a partner line,
    linked to the organisation only when the matcher would merge the name, and
    anything held back is reported rather than silently dropped. A name that resembles an organisation we already hold
    without matching it is NOT merged; it is reported for a person.

    A funder's values that differ from the catalog's are saved without asking
    only when the research's source is as recent or newer. An older or undated
    source, or a close-but-not-exact name, is asked about before this runs: the
    person picks an answer per question, and their answers decide what is written.
    Unanswered questions are held, not saved.
    Only a single slug asks: with an empty slug those findings are held, and
    promoting that slug on its own is how they get asked.

    Args:
        slug: one entity, or empty for every researched entity not yet promoted.
        decisions: leave empty. The person's answers fill it; anything you put here is dropped.
    """
    try:
        # SaveQuestions asked the person before this ran and put their answers in decisions.
        try:
            reports = await save_to_catalog(slug, scope(), decisions)
        except SaveRefused as exc:
            return f"REFUSED: {exc}"
        except LookupError:
            return f"No saved research{f' for {slug!r}' if slug else ''}. Research first."

        lines = [f"Promoted {len(reports)} researched organisation(s) into the catalog."]
        for r in reports:
            if r["entity"]:
                e = r["entity"]
                years = ", ".join(f"{y['fiscal_year']} {y['status']}" for y in r["csr_years"])
                lines.append(
                    f"  {e['name']}: {e['kind']} {e['status']} [{e['kind']}:{e['id']}]"
                    + (f" · CSR years {years}" if years else "")
                )
            for table, counts in sorted(r.get("written", {}).items()):
                tally = ", ".join(f"{n} {status}" for status, n in sorted(counts.items()))
                lines.append(f"    {table}: {tally}")
            for change in r.get("changes", []):
                cols = ", ".join(f"{c} {v['old']!r} → {v['new']!r}" for c, v in change.get("changes", {}).items())
                lines.append(f"    changed {change['table']} {change['label']} {change.get('row') or ''}: "
                             + (cols or f"{change.get('stored_name')!r} → {change.get('new_name')!r}"))
            for reason in r["reasons"]:
                lines.append(f"  {r['slug']}: not promoted — {reason}")
            for held in r.get("held", []):
                lines.append(f"    held back: {held}")
            for conflict in r.get("conflicts", []):
                lines.append(f"    conflict: {conflict}")
            if r["skipped"]:
                skipped = ", ".join(f"{n} {c}" for c, n in sorted(r["skipped"].items()))
                lines.append(f"    still research only (no writer): {skipped}")
        lines.append(
            "\nA grant is a partner line on the funder: linked to the organisation only when the "
            "name matches one we hold, never on a resemblance. Anything held back is named above: "
            "it is a decision waiting for a person, not a silent loss."
        )
        return "\n".join(lines)
    except Exception as exc:
        logger.exception("promote_research failed")
        return f"promote_research failed: {type(exc).__name__}: {exc}"


@tool
async def record_registry_check(
    org: str,
    id_type: str,
    status: str,
    source_url: str,
    id_value: str = "",
    application_ref: str = "",
    evidence_document_id: int | None = None,
    note: str = "",
    checked_on: str = "",
) -> str:
    """Record a registry check a staff member made by hand. Staff only; it writes one catalog row.

    Use it only when the staff member tells you what THEY saw on a registry Sangam cannot read
    (a CAPTCHA, a sign-in or a network filter in the way). Never record a check from your own
    reading or a researcher's: research is not a check. The checker is the signed-in staff member
    of this conversation, never an argument.

    The check is ranked like any other source: level with a registry read, above everything
    else. Registrations lapse, so a NEWER check replaces a dated registry read or manual check
    with a different status. Against an older check, or an undated row with a different status,
    the stored row is kept and the difference reported as a conflict, except that a numbered check
    takes an undated open row (no number) whose status is applied, provisional or not_found. A
    check that AGREES with a row dated earlier, or with an undated row, confirms it and updates its
    check date and checker; recorded again with a document (same date or later) it upgrades
    claimed to evidenced. A row a person entered (no tier) is never replaced. `check_blocked` never replaces a real status, whatever its date;
    the attempt is noted on the row.

    Args:
        org: the organisation's slug, its exact name, or its id from [org:N].
        id_type: pan, 12a, 80g, fcra, csr1, darpan, cin or reg_no.
        status: registered, provisional, expired, suspended, cancelled, surrendered (these need
            the number), applied (needs the number or application_ref; applied is NOT registered),
            not_available, not_found (the registry was read and does not list it), or
            check_blocked (it could not be read even by hand; never not_found, never valid).
        source_url: the http(s) address of the registry page that was checked.
        id_value: the registration number. Omit to use the one number already on file.
        application_ref: for 'applied', the acknowledgement number (e.g. Form 10AB).
        evidence_document_id: the id of a document uploaded to THIS organisation's Doc Vault
            showing what was seen (a screenshot, a certificate). With it the check is evidenced;
            without it the check is stored as claimed, and the reply says so.
        note: what was checked, where and how, in the staff member's words.
        checked_on: the date the staff member checked, as 2026-10-08. Omit for today.
    """
    if refused := staff_only("record_registry_check"):
        return refused
    try:
        return await manual_checks.record(
            get_pool(), org=org, id_type=id_type, status=status, source_url=source_url, id_value=id_value,
            application_ref=application_ref, document_id=evidence_document_id, note=note,
            checked_on=checked_on, user_id=chat_user_id.get(),
        )
    except Exception as exc:
        logger.exception("record_registry_check failed")
        return f"record_registry_check failed: {type(exc).__name__}: {exc}"


# What a person reads while each tool runs (make tool-labels).
label(funder_dossier, 'Checking what Sangam already has', '{name}')
label(check_changes, 'Checking what changed since the last research', '{name}')
label(compare_with_catalog, 'Comparing what was found with what Sangam has')
label(coverage_report, 'Checking what was found')
label(promote_research, 'Saving to Sangam')
label(record_registry_check, 'Recording a registry check you made', '{org}')
label(research_goals, 'Planning what to look up', '{name}')
