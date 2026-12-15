"""Scanned PDF pages read by a vision model, kept on the file's source_snapshots row and never transcribed twice."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from langchain_core.messages import HumanMessage

from app.agentkit.models import resolve_model
from app.core import extract
from app.core.config import get_settings
from app.db.pool import get_pool
from app.ingest.reading.fingerprint import bytes_hash

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
PROMPT = (
    "Transcribe this scanned page exactly. Write it as Markdown: headings as headings, every table as a Markdown table "
    "with its row and column labels. Copy every number exactly as printed, keeping its commas, brackets, minus signs "
    "and units (Indian grouping such as 1,23,45,678 stays as printed). Do not summarise, correct, translate or add "
    "anything. Mark a word you cannot read as [illegible]. If the page has no text, answer exactly: [blank page]"
)
AT_ONCE = 5
PAGE_SECONDS = 90
MAX_TOKENS = 6000


class Page(NamedTuple):
    text: str | None
    why: str | None  # set exactly when text is None; "limit" when this run's OCR budget is spent


RENDER_FAILED = "the page could not be rendered"
NO_MODEL = "the OCR model could not be loaded"
SLOW = "the file is too slow to render"
NOT_SENT = (RENDER_FAILED, NO_MODEL, SLOW)  # a page that never reached the model costs no budget
FINISHED = (None, "end_turn", "stop", "STOP")  # Anthropic's stop_reason, OpenAI's and Gemini's finish_reason

# Pages this researcher run may still transcribe; _open_run opens one per launched subagent.
_LEFT: ContextVar[list[int] | None] = ContextVar("ocr_pages_left", default=None)


@contextmanager
def budget() -> Iterator[None]:
    token = _LEFT.set([get_settings().ocr_max_pages])
    try:
        yield
    finally:
        _LEFT.reset(token)


def enabled() -> bool:
    return bool(get_settings().ocr_model)

# One statement, so two readers keeping different pages of one file merge rather than overwrite.
KEEP_SQL = """
    UPDATE source_snapshots
    SET ocr = jsonb_set(COALESCE(ocr, jsonb_build_object('sha256', %(sha)s::text, 'pages', '{}'::jsonb)),
                        ARRAY['pages', %(page)s::text], %(record)s::jsonb)
    WHERE id = %(id)s AND (ocr IS NULL OR ocr->>'sha256' = %(sha)s)  -- one snapshot row can hold two scans
"""
KEPT_SQL = """
    SELECT p.key AS page, p.value->>'text' AS text
    FROM source_snapshots s, jsonb_each(s.ocr->'pages') p
    WHERE s.ocr->>'sha256' = %s
"""

SNAPSHOTS_KEPT = 1000  # a file is read soon after its download, so older entries are never asked for
_SNAPSHOTS: dict[str, int] = {}  # a downloaded file's bytes hash -> its snapshot id, set by fetch_document_file


def note_file(sha256: str, snapshot_id: int) -> None:
    _SNAPSHOTS.pop(sha256, None)
    _SNAPSHOTS[sha256] = snapshot_id
    if len(_SNAPSHOTS) > SNAPSHOTS_KEPT:
        del _SNAPSHOTS[next(iter(_SNAPSHOTS))]  # the oldest; a dict keeps insertion order


def snapshot_for(sha256: str) -> int | None:
    return _SNAPSHOTS.get(sha256)


async def kept_pages(sha256: str) -> dict[int, str]:
    """Pages of this file already transcribed, from any row with its bytes. Never raises."""
    try:
        async with get_pool().connection() as conn:
            rows = await (await conn.execute(KEPT_SQL, (sha256,))).fetchall()
    except Exception:
        logger.warning("kept OCR pages not read for %s", sha256[:12], exc_info=True)
        return {}
    return {int(r["page"]): r["text"] for r in rows if r["text"]}


async def keep_page(snapshot_id: int, sha256: str, page: int, record: dict) -> None:
    """Never raises: a page read must not fail because keeping it did."""
    try:
        async with get_pool().connection() as conn:
            cur = await conn.execute(KEEP_SQL, {"id": snapshot_id, "sha": sha256, "page": page,
                                                "record": json.dumps(record)})
            if cur.rowcount == 0:  # the row holds another version of the file
                logger.info("OCR page %d not kept: snapshot %d holds another file", page, snapshot_id)
    except Exception:
        logger.warning("OCR page %d not kept on snapshot %d", page, snapshot_id, exc_info=True)


@lru_cache(maxsize=16)
def _file_hash(path: str, mtime_ns: int, size: int) -> str:
    return bytes_hash(Path(path).read_bytes())


async def _sha(path: Path) -> str:
    stat = path.stat()
    return await asyncio.to_thread(_file_hash, str(path), stat.st_mtime_ns, stat.st_size)


def _left() -> list[int]:
    return _LEFT.get() or [get_settings().ocr_max_pages]  # no run open (Pitch): the cap is per call


async def fits(path: Path, pages: list[int]) -> bool:
    """Whether the pages not yet kept fit what this run may still transcribe."""
    kept = await kept_pages(await _sha(path))
    return sum(1 for n in pages if n not in kept) <= _left()[0]


async def read_scanned(path: Path, pages: list[int]) -> dict[int, Page]:
    """Each page's transcription: kept ones first, then new ones up to this run's budget. Never raises."""
    sha = await _sha(path)
    kept = await kept_pages(sha)
    out = {n: Page(kept[n], None) for n in pages if n in kept}
    left = _left()
    todo = [n for n in pages if n not in kept]
    take, over = todo[:max(left[0], 0)], todo[max(left[0], 0):]
    left[0] -= len(take)
    out.update({n: Page(None, "limit") for n in over})
    if take:
        done = await _transcribe_all(path, sha, take)
        left[0] += sum(1 for p in done.values() if p.why and p.why.startswith(NOT_SENT))
        out.update(done)
    return {n: out[n] for n in pages}


async def _transcribe_all(path: Path, sha: str, pages: list[int]) -> dict[int, Page]:
    spec = get_settings().ocr_model
    try:
        model = resolve_model(spec).bind(max_tokens=MAX_TOKENS)
    except Exception as exc:  # noqa: BLE001 - a bad OCR_MODEL fails the pages, never the read
        return {n: Page(None, f"{NO_MODEL}: {exc}") for n in pages}
    snapshot_id, out = snapshot_for(sha), {}

    async def one(n: int, jpeg: bytes) -> Page:
        page, record = await _transcribe(model, jpeg)
        if record is not None and snapshot_id is not None:
            await keep_page(snapshot_id, sha, n, {**record, "model": spec})
        return page

    for i in range(0, len(pages), AT_ONCE):  # one render per batch, so a slow file times out a batch, not the read
        batch = pages[i:i + AT_ONCE]
        try:
            images = await asyncio.to_thread(extract.render_pages, path, batch)
        except extract.PdfTooSlow as exc:  # the rest of the file would time out too: one wait, not one per batch
            out.update({n: Page(None, f"{SLOW}: {exc}") for n in pages[i:]})
            break
        except Exception as exc:  # noqa: BLE001 - a damaged or slow PDF raises many types
            out.update({n: Page(None, f"{RENDER_FAILED}: {exc}") for n in batch})
            continue
        out.update(zip(batch, await asyncio.gather(*(one(n, images[n]) for n in batch)), strict=True))
    return out


async def _transcribe(model, jpeg: bytes) -> tuple[Page, dict | None]:
    """One page, retried once when the answer is empty; an error is returned, never raised."""
    image = {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64.b64encode(jpeg).decode()}"}}
    message = HumanMessage(content=[{"type": "text", "text": PROMPT}, image])
    for _ in range(2):
        try:
            reply = await asyncio.wait_for(model.ainvoke([message]), PAGE_SECONDS)
        except TimeoutError:
            return Page(None, f"the model took over {PAGE_SECONDS} seconds"), None
        except Exception as exc:  # noqa: BLE001 - any provider error fails only this page
            return Page(None, f"the model failed: {type(exc).__name__}: {exc}"), None
        meta = reply.response_metadata
        text, stop = reply.text.strip(), meta.get("stop_reason") or meta.get("finish_reason")
        if text and stop not in FINISHED:
            return Page(None, "the answer was cut short"), None  # the same request would stop at the same place
        if text:
            usage = reply.usage_metadata or {}
            return Page(text, None), {"text": text, "prompt": PROMPT_VERSION, "at": datetime.now(UTC).isoformat(),
                                      "tokens_in": usage.get("input_tokens"),
                                      "tokens_out": usage.get("output_tokens"), "check": None}
    return Page(None, "the answer was empty"), None
