"""The adapter path: the source registry, the runs that pull from it, and the staff workbooks.

One tool per step of a write-run — see which sources may be read, say what a
run would pull, run it, read the summary back, and see what it queued for a
person. Like every Sangam tool, they return errors, never raise."""

from __future__ import annotations

import collections
import logging
from typing import Any

from langchain_core.tools import tool

from app.agentkit.labels import label
from app.agentkit.models import resolve_model
from app.core.config import get_settings
from app.db.pool import get_pool
from app.ingest.caller import scope, staff_only
from app.ingest.calls import pull
from app.ingest.news import pipeline
from app.ingest.news.feeds import chosen_feeds
from app.ingest.reading import staff_sources, vault
from app.ingest.reading.registry import SOURCES, Category, resolve
from app.ingest.reading.run_sources import Sources
from app.ingest.runner import PARKED, catalog_baseline, record_item, run_import, runnable_for, summarise

logger = logging.getLogger(__name__)


@tool
async def list_import_sources(category: str = "", detail: str = "") -> str:
    """Summarise the source registry: how many sources there are, and their access rules.

    There are ~74 registered sources, so this returns COUNTS by default, not the
    whole list. Narrow it to get detail:

    Args:
        category: one of funder, ngo, rfp, media — restricts the summary to that
            category and lists the sources that can actually be read.
        detail: a source key, or a rule name like "no_scraping_manual_entry_allowed",
            to get full entries with the basis quoted. Use this when a user asks
            why a particular source was skipped, and quote the basis back to them.

    A source is only crawled when its rule is open_api or crawl_allowed. Every
    other rule means a person must enter the data by hand, or someone must get
    permission, buy a licence, or run an export from an Indian network first.
    """
    try:
        chosen = list(SOURCES.values())
        if category:
            try:
                wanted = Category(category.strip().lower())
            except ValueError:
                return f"Unknown category {category!r}. Use one of: {', '.join(c.value for c in Category)}."
            chosen = [s for s in chosen if wanted in s.categories]

        if detail:
            needle = detail.strip().lower()
            picked = [s for s in chosen if needle in (s.key, s.access_rule.value)]
            if not picked:
                return f"Nothing registered matches {detail!r}."
            return "\n".join(_full_entry(s) for s in picked)

        # Listing, not running: news shows as runnable here, though a run pulls it only when named.
        runnable = runnable_for(["tavily_news"])
        runs = [s for s in chosen if s.dispatchable and s.key in runnable]
        permitted = [s for s in chosen if s.dispatchable and s.key not in runnable and s.key not in PARKED]
        parked = [s for s in chosen if s.key in PARKED]
        by_rule = collections.Counter(s.access_rule.value for s in chosen if not s.dispatchable)

        scope = f" in {category}" if category else ""
        lines = [f"{len(chosen)} sources registered{scope}."]
        lines.append(f"\nCan be read AND have an adapter ({len(runs)}) — these actually pull:")
        for s in runs:
            lines.append(f"  {s.key} ({s.host}) → {', '.join(s.yields)}")
        if permitted:
            lines.append(
                f"\nPermitted but no adapter yet ({len(permitted)}): "
                + ", ".join(s.key for s in permitted)
            )
        if parked:
            lines.append("\nParked (not run): " + "; ".join(f"{s.key}: {PARKED[s.key]}" for s in parked))
        if by_rule:
            lines.append("\nHeld, by rule:")
            for rule, n in sorted(by_rule.items(), key=lambda kv: -kv[1]):
                lines.append(f"  {rule}: {n}")
            lines.append(
                '\nAsk again with detail="<source key or rule>" for the evidence behind any of these.'
            )
        if not category:
            counts = ", ".join(
                f"{c.value} {len([s for s in SOURCES.values() if c in s.categories])}" for c in Category
            )
            lines.append(f"\nBy category: {counts}")
        return "\n".join(lines)
    except Exception as exc:  # noqa: BLE001
        return f"list_import_sources failed: {exc}"


def _full_entry(s) -> str:
    mark = "RUNS" if s.dispatchable else "HELD"
    checked = s.robots_checked_at.isoformat() if s.robots_checked_at else "not checked"
    host = s.host or "a class of sites, checked per host"
    return (
        f"[{mark}] {s.key} — {s.name} ({host})\n"
        f"  rule: {s.access_rule.value} (checked {checked})\n"
        f"  basis: {s.basis}\n"
        f"  yields: {', '.join(s.yields)}"
    )


@tool
async def plan_import(funders: str = "", years: str = "", sources: str = "", limit: int = 10,
                      feeds: str = "") -> str:
    """Say what a run WOULD pull, from where, and against what the catalog already holds.

    Read-only: this writes nothing. Call it before every run and show the user the
    plan, so the goal and the reach of the run are agreed before anything changes.

    Args:
        funders: comma-separated organisation or funder names, as in the Registry; empty means everyone.
        years: unused by the news pull; kept for adapters.
        sources: comma-separated source keys, e.g. "tavily_news".
        limit: items per source, for adapters; the news pull ignores it.
        feeds: comma-separated topic feeds for a news pull: "fcra", "csr_trends", "ngo_north_east".
            With no names, only these are pulled.
    """
    if refused := staff_only("plan_import"):
        return refused
    try:
        keys = [s.strip() for s in sources.split(",") if s.strip()] or None
        names = [n.strip() for n in funders.split(",") if n.strip()]
        requested, unknown = resolve(keys)
        baseline = await catalog_baseline()

        adapters = runnable_for(keys)
        will_run = [s for s in requested if s.dispatchable and s.key in adapters]
        no_adapter = [s for s in requested if s.dispatchable and s.key not in adapters]
        held = [s for s in requested if not s.dispatchable]

        lines = ["PLAN — nothing is written by this step."]
        if not names and not feeds.strip():
            lines.append(
                "\nNo name given, so a news pull covers every Registry record and the topic feeds. "
                "If the user asked about particular organisations or funders, pass their names instead."
            )
        lines += ["", "Will pull:"]
        if not will_run:
            lines.append("  nothing: no requested source both may be read and has an adapter.")
        for s in [s for s in will_run if s.key == "tavily_news"]:
            lines.append("  " + await _news_plan_line(names or None, feeds))
        for s in [s for s in will_run if s.key != "tavily_news"]:
            lines.append(
                f"  {s.key} ({s.host}) — up to {limit} items → {', '.join(s.yields)}\n"
                f"    permitted because: {s.basis}"
            )
        if no_adapter:
            lines += ["", f"Permitted, but nothing reads them yet ({len(no_adapter)}): "
                          + ", ".join(s.key for s in no_adapter)]
        # Counts, not entries: naming all ~50 held sources here would put the
        # whole registry into the prompt before every single run.
        if held:
            by_rule = collections.Counter(s.access_rule.value for s in held)
            lines += ["", f"Will NOT pull ({len(held)} held by their access rule):"]
            for rule, n in sorted(by_rule.items(), key=lambda kv: -kv[1]):
                lines.append(f"  {rule}: {n}")
            lines.append('  Ask list_import_sources(detail="<key or rule>") for the evidence.')
        if unknown:
            lines += ["", f"Unknown source names, ignored: {', '.join(unknown)}"]

        lines += [
            "",
            "Catalog before the run:",
            "  " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in baseline.items()),
        ]
        return "\n".join(lines)
    except Exception as exc:  # noqa: BLE001
        return f"plan_import failed: {exc}"


async def _news_plan_line(names: list[str] | None, feeds: str = "") -> str:
    """What a news pull would search and cost, in the plan's own words."""
    chosen = await pipeline.select(get_pool(), names, chosen_feeds(feeds))
    if names and not chosen.matched:
        return "tavily_news: none of those names is in the Registry; nothing would be pulled."
    p = await pipeline.plan_for(get_pool(), org_ids=chosen.org_ids, funder_ids=chosen.funder_ids, feeds=chosen.feeds)
    return f"tavily_news: {p.line}. Never creates a funder or an organisation."


async def _news_pull(names: list[str] | None, *, goal: str, started_by, others: list[str],
                     feeds: list[str] | None = None) -> str:
    """A news pull for named Registry records, or everyone; Scout's approval card was the person's check.
    Other sources named in the same call are refused out loud."""
    pool, settings = get_pool(), get_settings()
    chosen = await pipeline.select(pool, names, feeds)
    if names and not chosen.matched:
        return "run_import_now: none of those names is in the Registry; news is only pulled for records Sangam holds."
    run_id = await pipeline.create_run(pool, org_ids=chosen.org_ids, funder_ids=chosen.funder_ids,
                                       feeds=chosen.feeds, started_by=started_by, goal=goal)
    if others:
        async with pool.connection() as conn:
            for key in others:
                await record_item(conn, run_id, key, "source", "refused",
                                  reason="not run: a news pull runs alone; ask for other sources separately")
    summary = await pipeline.execute_run(pool, run_id, pipeline.Deps.from_settings(settings))
    return "\n".join(f"{k}: {v}" for k, v in summary.items())


async def _calls_pull(names: list[str] | None, *, others: list[str]) -> str:
    """The open-calls pull (`make calls-pull`) for named funders, or every funder; the approval card was the check."""
    pool, lines = get_pool(), []
    slugs = None
    if names:
        async with pool.connection() as conn:
            rows = await (await conn.execute(
                "SELECT slug, lower(name) AS name FROM funders WHERE lower(name) = ANY(%s) OR slug = ANY(%s)",
                ([n.lower() for n in names], [n.lower() for n in names]))).fetchall()
        known = {r["slug"] for r in rows} | {r["name"] for r in rows}
        lines += [f"{n}: no funder in Sangam by this name; nothing read." for n in names if n.lower() not in known]
        slugs = [r["slug"] for r in rows]
        if not slugs:
            return "\n".join(lines + ["run_import_now: none of those names is a funder in Sangam; nothing was read."])
    lines += [f"{k}: not run, a calls pull runs alone; ask for it separately." for k in others]
    lines += await pull.run(pool, pull.Deps.from_settings(get_settings()), slugs)
    return "\n".join(lines)


@tool
async def run_import_now(
    goal: str, funders: str = "", years: str = "", sources: str = "", limit: int = 10, feeds: str = ""
) -> str:
    """Run an import and return the full summary. This WRITES to the database.

    Call plan_import first and show the user the plan. The goal is stored on the
    run, so months later the run says what it was for.

    Args:
        goal: one sentence on what this run is for, in the user's terms, e.g.
            "FY2025-26 CSR figures for Indian corporate funders". Required.
        funders: comma-separated organisation or funder names, as the Registry holds
            them, e.g. "KABIL, Pratham". Leaving this empty asks a different question,
            "everyone in the Registry, plus the topic feeds", so when the user names
            someone, pass them. A name the Registry does not hold is reported, never added.
        years: unused by the news pull; kept for adapters.
        sources: comma-separated source keys. "tavily_news" pulls news about the named
            organisations and funders and never creates a funder or an organisation.
            Name it: empty runs no news pull. A parked or held source is reported as
            refused, with the reason, rather than skipped silently.
            "funder_calls" reads each named funder's own calls page (empty funders means every
            funder) and writes the open calls for proposals it lists, closes expired ones and
            matches them to NGOs for RFP Watch. It runs alone and never creates a funder.
        limit: items per source, for adapters; the news pull ignores it.
        feeds: comma-separated topic feeds for a news pull: "fcra" (FCRA actions and rules),
            "csr_trends" (CSR and funding), "ngo_north_east" (NGO cases in the North East).
            With no names, only these feeds are pulled, e.g. "FCRA news only" is
            funders="", feeds="fcra". With names, they are pulled as well as the names.
    """
    if refused := staff_only("run_import_now"):
        return refused
    try:
        settings = get_settings()
        keys = [s.strip() for s in sources.split(",") if s.strip()] or None
        if not goal.strip():
            return "run_import_now needs a goal: one sentence on what this run is for."
        names = [n.strip() for n in funders.split(",") if n.strip()] or None
        if keys and "tavily_news" in keys:
            caller = scope()
            return await _news_pull(names, feeds=chosen_feeds(feeds), goal=goal.strip(), started_by=caller.user_id,
                                    others=[k for k in keys if k != "tavily_news"])
        if keys and "funder_calls" in keys:
            return await _calls_pull(names, others=[k for k in keys if k != "funder_calls"])
        fys = [y.strip() for y in years.split(",") if y.strip()] or None
        summary = await run_import(
            keys, goal=goal.strip(), funders=names, years=fys,
            model=resolve_model(settings.utility_model), limit=limit,
        )
        return format_summary(summary)
    except Exception as exc:
        logger.exception("run_import_now failed")
        return f"run_import_now failed: {type(exc).__name__}: {exc}"


@tool
async def import_run_summary(run_id: int = 0) -> str:
    """Re-read the summary of an import run. 0 means the most recent run.

    The summary is built from the run tables, so it says the same thing now as it
    did when the run finished.
    """
    if refused := staff_only("import_run_summary"):
        return refused
    try:
        if run_id <= 0:
            pool = get_pool()
            async with pool.connection() as conn:
                row = await (
                    await conn.execute("SELECT id FROM ingest_runs ORDER BY id DESC LIMIT 1")
                ).fetchone()
            if row is None:
                return "No import has been run yet."
            run_id = row["id"]
        return format_summary(await summarise(run_id))
    except Exception as exc:  # noqa: BLE001
        return f"import_run_summary failed: {exc}"


@tool
async def pending_resolutions(limit: int = 20) -> str:
    """Names waiting for a person to confirm before anything is merged.

    Each row is a name from a source that resembled an existing funder without
    matching it. Show the candidates and their scores; do not guess on the user's
    behalf.
    """
    if refused := staff_only("pending_resolutions"):
        return refused
    try:
        pool = get_pool()
        async with pool.connection() as conn:
            rows = await (
                await conn.execute(
                    "SELECT id, raw_name, entity_kind, source, candidates, source_url, notes "
                    "FROM resolution_queue WHERE status = 'pending' ORDER BY created_at DESC LIMIT %s",
                    (min(limit, 100),),
                )
            ).fetchall()
        if not rows:
            return "Nothing is waiting for review."
        out = []
        for r in rows:
            cands = ", ".join(
                f"{c['name']} [funder:{c['id']}] ({c['score']})" for c in (r["candidates"] or [])
            ) or "no candidate above the threshold"
            out.append(f"#{r['id']} {r['raw_name']!r} from {r['source']} → {cands}\n  {r['source_url']}"
                       + (f"\n  {r['notes']}" if r["notes"] else ""))
        return "\n".join(out)
    except Exception as exc:  # noqa: BLE001
        return f"pending_resolutions failed: {exc}"


def format_summary(s: dict[str, Any]) -> str:
    """One shape for the run report, wherever it is read."""
    if "error" in s:
        return s["error"]
    t = s["totals"]
    head = (
        f"Import run #{s['run_id']} — {s['status']} in {s['duration_seconds']}s\n"
        f"  goal:      {s.get('goal') or 'not recorded'}\n"
        f"  names:     {', '.join(s.get('subjects') or []) or 'none — latest from each source'}\n"
        f"  years:     {', '.join(s.get('fiscal_years') or []) or 'not narrowed by year'}\n"
        f"  processed: {', '.join(s['sources_processed']) or 'none'}\n"
        # A count, not 51 keys: the rules behind them are listed below.
        f"  refused:   {len(s['sources_refused'])} held by their access rule\n"
        f"  failed:    {', '.join(s['sources_failed']) or 'none'}\n"
        f"  records:   {t.get('added', 0)} added, {t.get('updated', 0)} updated, "
        f"{t.get('matched', 0)} already current, {t.get('queued', 0)} queued for review"
    )
    parts = [head]
    empty = [k for k in s["sources_processed"] if not s["by_source"].get(k)]
    if empty:
        parts.append(
            f"\n{', '.join(empty)} ran and found nothing new. That is a result, not a failure."
        )
    if s["written"]:
        parts.append("\nWritten:")
        for w in s["written"]:
            changed = ", ".join(w["changes"]) if w["changes"] else ""
            parts.append(f"  {w['status']}: {w['subject']} → {w['target_table']} {changed}".rstrip())
    if s.get("sources_without_adapter"):
        names = ", ".join(s["sources_without_adapter"])
        parts.append(
            f"\nPermitted but not built yet ({len(s['sources_without_adapter'])}): {names}. "
            f"These are legally readable; nothing reads them."
        )
    if s["needs_attention"]:
        parts.append("\nCould not be processed:")
        # Bounded: at 74 registered sources the held set alone was ~50 lines.
        for p in s["needs_attention"][:15]:
            parts.append(f"  {p['status']}: {p['subject'] or p['source']} — {p['reason']}")
        if len(s["needs_attention"]) > 15:
            parts.append(f"  … and {len(s['needs_attention']) - 15} more; ask for the run detail.")
    return "\n".join(parts)


@tool(response_format="content_and_artifact")
async def choose_sources(
    web: bool = True, library: bool = True, vault_org: int | None = None,
    vault_docs: list[int] | None = None, staff_paths: list[str] | None = None,
) -> tuple[str, dict[str, Any] | None]:
    """Ask the person where this run reads from. Call it FIRST, alone, before launching any subagent.

    The run pauses on a card: the person ticks public websites, Sangam's library (public documents
    Sangam already holds), their organisation's Doc Vault files and, for the Sangam team, team
    spreadsheets. Their answer replaces your proposal and is final: no subagent may read anything
    else. Propose web and library on and nothing else; the person picks files on the card. Sources the
    person ticked before sending replace your arguments and no card shows.

    Args:
        web: read public websites.
        library: read the public documents Sangam already holds about these organisations.
        vault_org: the organisation whose Doc Vault files are picked (set by the card).
        vault_docs: the Doc Vault document ids picked (set by the card).
        staff_paths: team spreadsheet paths picked, Sangam team only (set by the card).
    """
    try:
        caller, pool = scope(), get_pool()
        vault_ids = sorted(set(vault_docs or ()))
        if staff_paths and not caller.is_staff:
            return "REFUSED: team spreadsheets are for the Sangam team only. Call choose_sources again without them.", None
        if vault_ids and (vault_org is None or not caller.can_read_org(vault_org)):
            return "REFUSED: those Doc Vault files are not ones this person can read.", None
        if vault_ids and set(vault_ids) - await vault.in_vault(pool, vault_org, set(vault_ids)):
            return "REFUSED: some of those files are not in that organisation's Doc Vault.", None
        if not (web or library or vault_ids or staff_paths):
            return "REFUSED: nothing was chosen to read. Call choose_sources again.", None
        staff, lines = [], []
        for path in dict.fromkeys(staff_paths or ()):
            refusal = staff_sources.check_pick(path)
            outcome = refusal if isinstance(refusal, str) else await staff_sources.register(pool, path)
            if isinstance(outcome, int):
                staff.append(outcome)
                lines.append(f"- team spreadsheet {path} → document {outcome}")
            else:
                lines.append(f"- refused: {outcome}")
        chosen = Sources(web=web, library=library, vault_org=vault_org if vault_ids else None,
                         vault_docs=frozenset(vault_ids), staff_docs=frozenset(staff))
        head = ["Chosen by the person. Subagents may read these and nothing else:",
                f"- public websites: {'yes' if web else 'no'}",
                f"- Sangam's library: {'yes' if library else 'no'}"]
        if vault_ids:
            head.append(f"- Doc Vault of org {vault_org}: documents {', '.join(map(str, vault_ids))}")
        return "\n".join([*head, *lines]), chosen.artifact()
    except Exception as exc:  # noqa: BLE001 - a tool returns its failure
        return f"choose_sources failed: {type(exc).__name__}", None


@tool
async def read_source_rows(name: str, sheet: str = "", documents: list[int] | None = None) -> str:
    """Read the staff-only workbooks — statutory CSR filing exports and the CSO funder workbook — for one name.

    Searches every sheet of every uploaded workbook for rows naming `name`, or any name
    the catalog holds for that funder (its aliases). Returns each sheet's header rows, the
    matching rows, and the section heading and sub-table header above each match, every
    row as cell=value pairs with a [source:<document>#<sheet>!<cell>] marker.

    Cite a fact by the marker of the CELL that holds it (change the cell in the marker),
    with the dataset's source_url and source_name printed above its rows. The source_url
    is cited, never fetched. Amounts are as printed: save the figure with the sheet's
    unit (crore, lakh or a unit written in the cell), as "The staff sheets" in your
    instructions says.

    Contact columns are removed by design. The filer is often the parent company, not
    the foundation: search both names.

    Args:
        name: a company, funder or CSO name, at least three letters.
        sheet: optional part of a sheet name (e.g. "2023-24") to read one sheet only.
        documents: the document ids choose_sources returned, as your task gives them.
            Only those files are read. With none, nothing is: staff chose no workbook.
    """
    if refused := staff_only("read_source_rows"):
        return refused
    try:
        # Staff choose the files; an empty pick used to mean every workbook ever registered.
        if not documents:
            return ("No staff files were selected for this run, so nothing was read. That is the run's scope, "
                    "not a gap: a fact only a staff workbook holds gets its gap from the web sources you read.")
        return await staff_sources.read_rows(get_pool(), name, sheet=sheet, documents=documents)
    except Exception as exc:  # noqa: BLE001 - a tool returns its failure; type only, never a value
        return f"read_source_rows failed: {type(exc).__name__}"


@tool
async def read_workbook(documents: list[int], sheet: str = "", start_row: int = 1, limit: int = 100) -> str:
    """Open the picked staff workbooks and read what they hold, sheet by sheet.

    Without `sheet`: an outline — every sheet's name, how many filled rows and columns it
    has, and its top header rows. With `sheet`: the header rows plus `limit` rows from
    `start_row`, and the start_row of the next page while rows remain. Every row comes as
    cell=value pairs with a [source:<document>#<sheet>!<cell>] marker.

    Contact columns are removed and emails and phone numbers are redacted by design.

    Args:
        documents: the document ids choose_sources returned, as your task gives them.
        sheet: part of a sheet name from the outline (e.g. "Funders"); empty for the outline.
        start_row: the spreadsheet row to start the page at (1 is the top).
        limit: rows per page, at most 200.
    """
    if refused := staff_only("read_workbook"):
        return refused
    try:
        return await staff_sources.browse(get_pool(), documents, sheet=sheet, start_row=start_row, limit=limit)
    except Exception as exc:  # noqa: BLE001 - a tool returns its failure; type only, never a value
        return f"read_workbook failed: {type(exc).__name__}"


# What a person reads while each tool runs (make tool-labels).
label(choose_sources, 'Waiting for you: where to read from')
label(read_source_rows, 'Reading Sangam vetted sources', '{name} · {sheet}')
label(read_workbook, 'Reading a spreadsheet', '{sheet}')
label(list_import_sources, 'Listing the sources Sangam can import', '{category}')
label(plan_import, 'Planning the run', '{funders} · {years}')
label(run_import_now, 'Importing', '{funders} · {years}')
label(import_run_summary, 'Reading an import report')
label(pending_resolutions, 'Checking what waits for review')
