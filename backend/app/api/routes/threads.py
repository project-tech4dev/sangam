from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from langchain_core.messages import AIMessage

from app.core.lifespan import get_graph
from app.core.security import require_user
from app.db.pool import OwnerPoolDep, PoolDep
from app.repositories import threads as repo
from app.schemas.threads import ThreadMessagesOut, ThreadOut

router = APIRouter(prefix="/threads", tags=["threads"])

UserDep = Annotated[UUID, Depends(require_user)]


@router.get("", response_model=list[ThreadOut], summary="The caller's own chats, newest first")
async def list_threads(
    pool: PoolDep, user_id: UserDep
) -> list[ThreadOut]:
    rows = await repo.list_threads(pool, user_id=user_id)
    return [ThreadOut.model_validate(r) for r in rows]


@router.get("/{thread_id}/owned", status_code=status.HTTP_204_NO_CONTENT,
            summary="204 when the caller may post in this chat: theirs, or not yet claimed")
async def owned(thread_id: str, owner_pool: OwnerPoolDep, user_id: UserDep) -> None:
    # The post rule, not the read rule: staff and team members are 404 too. The chat runtime gates replay on it.
    owner = await repo.owner_of(owner_pool, thread_id=thread_id)
    if owner is not None and owner != user_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found")


@router.get("/{thread_id}/messages", response_model=ThreadMessagesOut, summary="One Ask chat's saved messages")
async def thread_messages(
    thread_id: str, request: Request, owner_pool: OwnerPoolDep, user_id: UserDep
) -> ThreadMessagesOut:
    return await saved_messages(request, owner_pool, user_id, thread_id, graph_name="ask_graph")


def _whole_answers(messages: list) -> list:
    """ag-ui-langgraph keeps an AI message's first text block only; a web answer is many, split at each citation."""
    out = []
    for m in messages:
        if isinstance(m, AIMessage) and isinstance(m.content, list):
            texts = [b.get("text", "") for b in m.content if isinstance(b, dict) and b.get("type") == "text"]
            if len(texts) > 1:
                rest = [b for b in m.content if isinstance(b, dict) and b.get("type") == "reasoning"]
                m = m.model_copy(update={"content": [*rest, {"type": "text", "text": "".join(texts)}]})
        out.append(m)
    return out


async def saved_messages(
    request: Request, owner_pool, user_id: UUID, thread_id: str, *, graph_name: str
) -> ThreadMessagesOut:
    """One thread's messages as AG-UI rebuilds them, after checking the caller may open it."""
    # Owner pool: checkpoints are closed to callers, so access is decided here, before anything is read.
    if not await repo.can_open(owner_pool, thread_id=thread_id, user_id=user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Thread not found")
    graph = await get_graph(request.app, graph_name)
    if graph is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Agent not loaded")
    from ag_ui_langgraph.utils import langchain_messages_to_agui  # 0.5 s import; only a reload needs it

    # The graph, not the saver: messages are rebuilt from writes, and a raw checkpoint can hold none.
    state = await graph.aget_state({"configurable": {"thread_id": thread_id}})
    messages = langchain_messages_to_agui(_whole_answers(state.values.get("messages", [])))
    return ThreadMessagesOut(
        thread_id=thread_id,
        messages=[m.model_dump(mode="json", by_alias=True, exclude_none=True) for m in messages],
    )
