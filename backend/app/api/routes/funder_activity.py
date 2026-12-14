from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.deps import PageParams
from app.core.security import get_current_user
from app.db.pool import PoolDep
from app.repositories import funder_activity as repo
from app.schemas.common import Page
from app.schemas.funder_activity import ActivityLineOut

router = APIRouter(prefix="/funder-activity", tags=["funder-activity"])


@router.get("", response_model=Page[ActivityLineOut], summary="Funder activity lines by id, any kind")
async def list_activity_lines(
    pool: PoolDep,
    page: Annotated[PageParams, Depends()],
    user_id: Annotated[UUID, Depends(get_current_user)],
    ids: Annotated[list[int], Query(min_length=1, max_length=100)],
) -> Page[ActivityLineOut]:
    rows, total = await repo.list_activity_lines(pool, ids=ids, limit=page.limit, offset=page.offset)
    return page.build_page(rows, total, ActivityLineOut)
