"""public_research: funders, open calls, schemes and CSR reports on the open web, for themes and places Sangam names."""

from __future__ import annotations

import asyncio
from typing import Any

from langchain_core.tools import tool

from app.agentkit.models import resolve_model
from app.core.config import get_settings
from app.core.security import chat_user_id
from app.db.pool import agent_caller, get_pool
from app.matching import research, scan, scan_org
from app.repositories import matching, quick_scan

REFUSED = "public_research refused: public research is for Sangam staff and organisations' stewards and admins."
# The middleware lets a call that searched nothing be retried with fixed ids.
COULD_NOT_RUN = "public_research could not run"


def _ids_problem(themes: list[int], places: list[int], ask: str) -> str | None:
    if ask not in research.QUERIES:
        return f"ask is one of {', '.join(research.QUERIES)}"
    if not (themes or places):
        return "give at least one theme or place id (look them up in tags and locations)"
    if len(themes) > research.MAX_IDS or len(places) > research.MAX_IDS:
        return f"at most {research.MAX_IDS} theme ids and {research.MAX_IDS} place ids"
    return None


async def _search_and_read(ask: str, labels: str, names: str, settings: Any) -> tuple[list[dict], research.Leads]:
    about = research.queries(ask, labels, names, research.today())
    results = await scan.search("", settings.tavily_api_key, about)
    if not results:
        return [], research.Leads()
    return results, await research.read(resolve_model(settings.utility_model), ask, " / ".join(about), results)


@tool
async def public_research(themes: list[int], places: list[int], ask: research.Ask = "funders") -> str:
    """Find funders, open calls, government schemes or CSR reports on the open web, for themes and places.

    Call it when the user asks who funds a kind of work or a place, after db_query, and either the user asks for
    what is on the web or fewer than 3 funders Sangam holds share the place or theme. Call it once per question. It builds two web searches
    from Sangam's own names for the ids you give, reads the pages, and keeps only leads whose sentence is on
    the page it cites. A funder Sangam holds comes back with its [funder:N]: use compare_fit for its fit.

    Args:
        themes: up to 3 tags ids (themes or sub-themes), looked up in tags first.
        places: up to 3 locations ids (states or districts), looked up in locations first.
        ask: one of funders, open_calls, government_schemes, csr_reports.

    Returns text: a PUBLIC RESEARCH header, then one lead per line with what, where, when, the amount, the
    website and the sentence it rests on. A lead marked "not in Sangam" is a web lead, not a record: say so,
    name its website, and never give it a [funder:N]. Repeat a closing date as printed. Leads not in Sangam are
    kept as draft briefs Sangam staff can review in Scout.

    Only Sangam staff and organisations' stewards and admins may run it. For anyone else it returns
    "refused": answer from the catalog alone.
    """
    try:
        themes, places = list(themes or []), list(places or [])
        if problem := _ids_problem(themes, places, ask):
            return f"{COULD_NOT_RUN}: {problem}. Nothing was searched; call it again with fixed ids."
        pool, settings, user = get_pool(), get_settings(), chat_user_id.get()
        caller = agent_caller.get()
        if caller is None or caller[0] == "anon" or not await matching.may_scan(pool, user):
            return REFUSED
        tax, known, _ = await matching.scan_reference(pool, timeout_ms=settings.sql_timeout_ms)
        labels, names, unknown = research.terms(tax, known, themes, places)
        if unknown:
            return (f"{COULD_NOT_RUN}: no {', '.join(unknown)}. Themes are tags ids of kind theme or sub_theme "
                    "(not sector), places are locations ids. Nothing was searched; call it again with fixed ids.")
        if await quick_scan.scans_today(pool, scan_org.ALL_SCANS) >= settings.quick_scan_daily_cap:
            return "public_research refused: today's quick scans are used up. Try again tomorrow."
        if not settings.tavily_api_key:
            return "public_research failed: web search is not configured here."
        try:
            results, leads = await asyncio.wait_for(_search_and_read(ask, labels, names, settings),
                                                    scan.SCAN_SECONDS)
        except TimeoutError:
            return f"public_research: the search did not finish in {scan.SCAN_SECONDS} s. Say so; the user may retry."
        found = research.checked(leads, results, ask, research.today())
        about = "; ".join(p for p in (labels, names) if p)
        if not found:
            return (f"public_research · {ask} · {about}: the web search found no lead whose sentence is on its page. "
                    "Say so, and answer from the catalog.")
        lines, saved = [], 0
        urls = [r["url"] for r in results]
        for lead in found:
            held = await quick_scan.held_funder(pool, lead.funder)
            if held is None and saved < research.MAX_SAVED and (kept := research.brief(lead, urls)):
                saved += await quick_scan.keep_brief(pool, kept, scan.slug(lead.funder), user) is not None
            lines.append(research.line(lead, held))
        return "\n".join([
            f"public_research · {ask} · {about} · PUBLIC RESEARCH: two web searches today, not checked by a person.",
            *lines])
    except Exception as exc:  # noqa: BLE001 - errors are return values: a raise aborts the run
        return f"public_research failed: {type(exc).__name__}: {exc}"
