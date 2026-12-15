"""Scanned PDF pages read by a vision model, kept on the file's source_snapshots row and never transcribed twice."""

from __future__ import annotations

import json
import logging

from app.db.pool import get_pool

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"

# One statement, so two readers keeping different pages of one file merge rather than overwrite.
KEEP_SQL = """
    UPDATE source_snapshots
    SET ocr = jsonb_set(COALESCE(ocr, jsonb_build_object('sha256', %(sha)s::text, 'pages', '{}'::jsonb)),
                        ARRAY['pages', %(page)s::text], %(record)s::jsonb)
    WHERE id = %(id)s
"""
KEPT_SQL = """
    SELECT p.key AS page, p.value->>'text' AS text
    FROM source_snapshots s, jsonb_each(s.ocr->'pages') p
    WHERE s.ocr->>'sha256' = %s
"""

_SNAPSHOTS: dict[str, int] = {}  # a downloaded file's bytes hash -> its snapshot id, set by fetch_document_file


def note_file(sha256: str, snapshot_id: int) -> None:
    _SNAPSHOTS[sha256] = snapshot_id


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
            await conn.execute(KEEP_SQL, {"id": snapshot_id, "sha": sha256, "page": page,
                                          "record": json.dumps(record)})
    except Exception:
        logger.warning("OCR page %d not kept on snapshot %d", page, snapshot_id, exc_info=True)
