"""What Ask remembers: the caller lists, edits and deletes it here; only the chat's remember card adds a row."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response

from app.core.security import CurrentUser, require_principal
from app.db.pool import PoolDep
from app.repositories import ask_memory as repo
from app.schemas.ask_memory import AskMemoryOut, AskMemoryUpdate

router = APIRouter(prefix="/ask-memory", tags=["ask-memory"])
Principal = Annotated[CurrentUser, Depends(require_principal)]


@router.get("", response_model=list[AskMemoryOut], summary="What Ask remembers for the caller")
async def list_memory(pool: PoolDep, principal: Principal) -> list[AskMemoryOut]:
    return [AskMemoryOut.model_validate(r) for r in await repo.list_mine(pool)]


@router.patch("/{memory_id}", response_model=AskMemoryOut, summary="Edit a memory")
async def update_memory(memory_id: int, body: AskMemoryUpdate, pool: PoolDep, principal: Principal) -> AskMemoryOut:
    # A row RLS hides or refuses to write is the same 404 as one that does not exist.
    row = await repo.update_text(pool, memory_id, body.text)
    if row is None:
        raise HTTPException(404, f"memory {memory_id} not found")
    return AskMemoryOut.model_validate(row)


@router.delete("/{memory_id}", status_code=204, summary="Delete a memory")
async def delete_memory(memory_id: int, pool: PoolDep, principal: Principal) -> Response:
    if not await repo.delete(pool, memory_id):
        raise HTTPException(404, f"memory {memory_id} not found")
    return Response(status_code=204)
