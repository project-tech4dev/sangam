"""Agent tool over the Graphiti knowledge graph (relationship facts)."""

from __future__ import annotations

from typing import Literal

from langchain_core.tools import tool

from app.agentkit.labels import label
from app.core.config import get_settings
from app.integrations import graphiti
from app.repositories import graph_search

EntityType = Literal[
    "Organization", "Funder", "GovernmentBody", "Program", "Scheme", "Location", "Theme", "PopulationGroup",
    "Network", "Person",
]
CITED = ("org:", "funder:")  # the catalog ids that are also Ask Sangam citation markers


def _end(end: dict | None) -> str:
    if not end:
        return "?"
    sangam_id = end.get("sangam_id") or ""
    cite = f" [{sangam_id}]" if sangam_id.startswith(CITED) else ""
    return f"{end['name']} ({end['type']}){cite}"


@tool
async def search_graph(query: str, types: list[EntityType] | None = None) -> str:
    """Search the knowledge graph for RELATIONSHIPS and connections between
    organisations, funders, government bodies, people, places, programmes,
    schemes, themes, population groups and networks — e.g. "what
    links KABIL to Tata Trusts?" or "which intermediaries co-implement with Axis
    Bank Foundation?".

    The graph holds only these entity types: Organization, Funder,
    GovernmentBody, Program, Scheme, Location, Theme, PopulationGroup, Network
    and Person (Scheme, Theme and PopulationGroup are Sangam's taxonomy); and
    only these relationships: FUNDS (with funding_type grant, in_kind or loan
    when stated), PARTNERS_WITH, RUNS, IMPLEMENTS (an organisation delivering a
    programme another body runs or funds, or work on a scheme), WORKS_IN (role
    headquartered, operates, or priority for a funder's stated focus),
    FOCUSES_ON, SERVES, LOCATED_IN, PART_OF, LEADS, MEMBER_OF (role member,
    founder or secretariat) and AFFILIATE_OF (role arm, subsidiary or
    same_group: a company and its foundation, or two trusts of one group).
    Pass `types` to keep only facts between those entity types, e.g.
    ["Funder", "Organization"] for who funds or partners with whom,
    ["Organization", "GovernmentBody"] for government partnerships,
    ["Organization", "Network"] for which coalitions an organisation shares
    with others, or ["Person", "Organization"] for organisations that share a
    founder or trustee, or ["Funder"] for which funders belong to one group.
    Money passed through an intermediary is two FUNDS facts
    (funder → intermediary → organisation).

    Use this for connection/relationship questions; use db_query for factual
    record lookups. Returns temporal facts with [graph:ID] citation markers,
    each end's type and, when the entity is in Sangam's catalog, its [org:N] or
    [funder:N] marker, and validity dates.
    """
    try:
        if graphiti.client is None:
            reason = graphiti.graph_status(get_settings())
            return (
                "The knowledge graph is not available"
                + (f" ({reason})" if reason != "ok" else "")
                + ". Answer from the database tools instead, and say the "
                "relationship graph is not configured."
            )
        facts = await graph_search.search(graphiti.client, query=query, group_id=None, limit=10, types=types)
        if not facts:
            return f"No graph facts found for {query!r}."
        lines = []
        for f in facts:
            when = ""
            if f["valid_at"]:
                when = f" (valid from {f['valid_at']:%d %b %Y}"
                when += f" to {f['invalid_at']:%d %b %Y})" if f["invalid_at"] else ", still current)"
            ends = f"{_end(f['source'])} -{f['name']}-> {_end(f['target'])}"
            lines.append(f"[graph:{f['uuid'][:8]}] {f['fact']}{when} — {ends}")
        return "\n".join(lines)
    except Exception as exc:  # noqa: BLE001 - error-as-string tool discipline
        return f"search_graph failed: {exc}"


# What a person reads while each tool runs (make tool-labels).
label(search_graph, 'Searching how organisations connect', '{query}')
