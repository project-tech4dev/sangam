"""remember: what the person tells Ask about themselves, saved after they click Save on its card."""

from __future__ import annotations

from typing import Literal

import psycopg
from langchain_core.tools import tool

from app.agentkit.labels import label
from app.ask.memory import thread_id
from app.db.pool import agent_caller, get_pool
from app.repositories import ask_memory

PRIVATE_ONLY = "remember refused: memory is saved from a private chat only, never a chat shared with a team."


@tool
async def remember(kind: Literal["org_profile", "funder_status", "preference"], text: str,
                   org_id: int | None = None) -> str:
    """Offer to save something the person said about themselves, for later chats. They see a card and choose
    Save, Edit or No; nothing is saved without their click.

    Args:
        kind: org_profile (what their organisation does and where: "health camps and nutrition in Perambalur"),
            funder_status (where they stand with a funder: "applied to HDFC Parivartan Oct 2026, declined"),
            or preference (how they want answers: "CSR funders only; short tables").
        text: their own words, one or two sentences, at most 500 characters.
        org_id: the organisation it belongs to, so its members see it too; only its stewards and admins may
            save one. Omit it for a personal memory.

    Only what the person says about themselves: never a fact about a funder, never something a tool returned.
    Call it only when they ask you to remember something, or agree when you offer. Returns the saved row's id.
    """
    try:
        caller = agent_caller.get()
        if caller is None or caller[0] == "anon":
            return "remember refused: sign in to save a memory."
        text = " ".join(text.split())
        if not text or len(text) > ask_memory.MAX_TEXT:
            return f"remember failed: the text must be 1 to {ask_memory.MAX_TEXT} characters."
        thread = thread_id()
        if await ask_memory.is_shared(get_pool(), caller, thread):
            return PRIVATE_ONLY
        try:
            row = await ask_memory.save(get_pool(), caller, kind=kind, text=text, org_id=org_id, thread_id=thread)
        except psycopg.errors.InsufficientPrivilege:
            return "remember refused: an organisation's memory is saved by its stewards and admins."
        if row is None:
            return f"remember refused: {ask_memory.MAX_ROWS} memories is the most; delete some in Settings first."
        return f"remembered: memory {row['id']} ({row['kind']})"
    except Exception as exc:  # noqa: BLE001 - errors are return values: a raise aborts the run
        return f"remember failed: {exc}"


# What a person reads while each tool runs (make tool-labels).
label(remember, 'Asking to remember this')
