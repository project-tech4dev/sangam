"""One saved run: every funder judged for one org, its fits written as the run's writer. The route and make match share it."""

from __future__ import annotations

import logging
from collections import Counter
from typing import Any
from uuid import UUID, uuid4

from psycopg_pool import AsyncConnectionPool

from app.matching.assessment import Match
from app.matching.match import match
from app.matching.rubric import RUBRIC_VERSION
from app.matching.rules import FunderProfile, has_places_or_themes
from app.repositories import funder_matches, matching

logger = logging.getLogger(__name__)

TIERS = ("strong", "medium", "weak", "not_scored")


def _kept(m: Match, keep: set[int]) -> bool:
    return m.tier in ("strong", "medium") or m.look == "place_unknown" or m.funder_id in keep


def rows(matches: list[Match], funders: list[FunderProfile], keep: set[int] = frozenset()) -> list[dict]:
    """The rows a run keeps: fits, Place unknown and `keep` (hidden funders, so they stay restorable), with the run's totals."""
    tiers = Counter(m.tier for m in matches)
    totals = {"checked": len(matches), **{t: tiers.get(t, 0) for t in TIERS}}
    # A run with no fit keeps its best row, so its date and totals are still saved.
    kept = [m for m in matches if _kept(m, keep)] or sorted(
        matches, key=lambda m: -1 if m.score is None else m.score["of_100"], reverse=True)[:1]
    # Whether the funder has any place or theme, so a saved unscored funder reads as a non-fit or as unknown.
    recorded = {f.id: has_places_or_themes(f) for f in funders}
    out = []
    for m in kept:
        scored = m.score is not None
        out.append({
            "funder_id": m.funder_id,
            "score": m.score["of_100"] if scored else None,
            "card": {"reasons": [r.model_dump() for r in m.card], "judged": m.score["judged_max"] if scored else None,
                     "checks": [{"key": c.key, "state": c.state} for c in m.checks], "look": m.look,
                     "run": totals},
            "detail": {
                "summary": m.summary,
                "criteria": [c.model_dump() for c in m.criteria] if scored else [],
                "score": m.score,
                "not_judged": m.not_judged if scored else [],
                "improve": m.improve,
                "checks": [c.model_dump() for c in m.checks],
                "recorded": recorded[m.funder_id],
            },
        })
    return out


async def run_and_save(reader: AsyncConnectionPool, writer: Any, org_id: int, run_by: UUID | None) -> dict:
    """Read as the owner, so every runner judges the same inputs; write as `writer`, under its RLS."""
    org, funders, places = await matching.load(reader, org_id, None)
    if org is None:
        raise LookupError(f"no organisation with id {org_id}")
    matches = [match(org, f, places) for f in funders]
    hidden = await funder_matches.hidden_ids(reader, org_id)
    saved = await funder_matches.insert_run(writer, org_id, uuid4(), run_by, RUBRIC_VERSION,
                                            rows(matches, funders, hidden))
    try:  # as the owner: no role may delete a run under RLS
        await funder_matches.prune_runs(reader, org_id, RUBRIC_VERSION)
    except Exception:  # the run is saved; the next one prunes again
        logger.warning("could not prune older Funder Match runs for org %s", org_id, exc_info=True)
    tiers = Counter(m.tier for m in matches)
    return {**saved, "org_id": org_id, "rubric_version": RUBRIC_VERSION, "funders_checked": len(matches),
            "tiers": {t: tiers.get(t, 0) for t in TIERS}}
