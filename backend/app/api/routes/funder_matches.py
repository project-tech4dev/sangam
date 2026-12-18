from __future__ import annotations

from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response

from app.core.security import CurrentUser, require_principal
from app.db.pool import OwnerPoolDep, PoolDep
from app.matching import service
from app.matching.rubric import held_back, tier
from app.repositories import funder_matches as repo
from app.schemas.funder_matches import MatchDetailOut, MatchListOut, RunOut

router = APIRouter(prefix="/funder-matches", tags=["funder-matches"])
TIERS = ("strong", "medium", "weak", "not_scored")
HIDE_REFUSED = "Hiding a funder is for the org's stewards, admins and Sangam staff"


@router.get("", response_model=MatchListOut, summary="An org's latest run, ranked by score")
async def list_matches(
    pool: PoolDep, principal: Annotated[CurrentUser, Depends(require_principal)], org: str | None = None
) -> MatchListOut:
    """Without `org`, the caller's first organisation by name."""
    found, run, rows = await repo.read_latest(pool, org)
    # Not a member: 404, so a stranger cannot tell an unrun org from a hidden one.
    if found is None or not found["may_read"]:
        raise HTTPException(404, f"org {org} not found" if org else "You are not a member of an organisation")
    matches = []
    for r in rows:
        floor = r["card"].get("judged")  # None on a v2 row: no floor
        matches.append({**r, "tier": tier(r["score"], floor), "held_back": held_back(r["score"], floor),
                        "funder": {"id": r["funder_id"], "slug": r["funder_slug"], "name": r["funder_name"],
                                   "funder_type": r["funder_type"]}})
    matches.sort(key=lambda m: (TIERS.index(m["tier"]), -(m["score"] or 0), m["funder"]["name"].lower()))
    counts = {t: sum(m["tier"] == t and not m["hidden"] for m in matches) for t in TIERS}
    counts["hidden"] = sum(m["hidden"] for m in matches)
    if matches and (totals := matches[0]["card"].get("run")):  # a run keeps only its fits; its totals count the rest
        counts.update({t: totals[t] - sum(m["hidden"] and m["tier"] == t for m in matches)
                       for t in ("weak", "not_scored")})
    return MatchListOut.model_validate(
        {"org": found, "may_run": found["may_run"], "run": run, "counts": counts, "matches": matches}
    )


@router.get("/{match_id}/detail", response_model=MatchDetailOut, summary="One match's full reasoning")
async def match_detail(
    match_id: int, pool: PoolDep, principal: Annotated[CurrentUser, Depends(require_principal)]
) -> MatchDetailOut:
    row = await repo.get_detail(pool, match_id)
    if row is None:
        raise HTTPException(404, f"match {match_id} not found")
    return MatchDetailOut.model_validate(row)


@router.post("/runs", response_model=RunOut, status_code=201, summary="Run and save a match for an org")
async def create_run(
    org: str,
    pool: PoolDep,
    owner: OwnerPoolDep,
    principal: Annotated[CurrentUser, Depends(require_principal)],
) -> RunOut:
    found = await repo.find_org(pool, org)
    if found is None:
        raise HTTPException(404, f"org {org} not found")
    if not found["may_run"]:
        raise HTTPException(403, "Running a match is for the org's stewards, admins and Sangam staff")
    return RunOut.model_validate(await service.run_and_save(owner, pool, found["id"], principal.id))


async def _hide_gate(pool, org: str) -> int:
    # Checked here: under RLS a refused DELETE matches no rows instead of raising.
    found = await repo.find_org(pool, org)
    if found is None or not found["may_read"]:
        raise HTTPException(404, f"org {org} not found")
    if not found["may_run"]:
        raise HTTPException(403, HIDE_REFUSED)
    return found["id"]


@router.put("/hidden/{funder_id}", status_code=204, summary="Hide a funder from an org's match list")
async def hide_funder(
    funder_id: int, org: str, pool: PoolDep, principal: Annotated[CurrentUser, Depends(require_principal)]
) -> Response:
    org_id = await _hide_gate(pool, org)
    try:
        await repo.hide(pool, org_id, funder_id)
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(404, f"funder {funder_id} not found") from None
    return Response(status_code=204)


@router.delete("/hidden/{funder_id}", status_code=204, summary="Bring a hidden funder back")
async def restore_funder(
    funder_id: int, org: str, pool: PoolDep, principal: Annotated[CurrentUser, Depends(require_principal)]
) -> Response:
    await repo.restore(pool, await _hide_gate(pool, org), funder_id)
    return Response(status_code=204)
