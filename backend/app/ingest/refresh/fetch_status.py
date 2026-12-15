"""Fetch today's version of each baseline source, and sort a failed fetch from a real answer."""

from __future__ import annotations

import asyncio
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from app.core.extract import PdfTooSlow
from app.ingest.reading.fetch import GONE, Fetched, document_hash, document_text, download, fetch_page
from app.ingest.reading.fingerprint import bytes_hash, text_hash

OK, UNVERIFIED, DEAD = "ok", "unverified", "dead"
# A few at once: far quicker than one by one, and still no burst for a funder's site.
FETCH_AT_ONCE = 3


class Source(Protocol):
    """A baseline, or a page discovery found: all a fetch needs is where it is and whether it is a document."""

    url: str
    kind: str | None


@dataclass(frozen=True)
class Today:
    url: str
    status: str
    reason: str
    text: str = ""  # a page's cleaned text, or a PDF's extracted text
    path: Path | None = None  # a downloaded document; gone once the check's scratch folder is
    fingerprint: str | None = None  # hashed the way the tools hash it, so it compares with the baseline


async def fetch_today(source: Source, scratch: Path) -> Today:
    """Today's text for one source; a document gets its own folder under scratch, so two annual-report.pdf never collide."""
    known = getattr(source, "text_hash", None)
    if source.kind != "document":
        got = await fetch_page(source.url)
        # A new lead from /download?id=42 is a page by its URL; read it as the document it serves.
        if not (got.document and known is None):
            today = classify(got, got.text, known)
            return replace(today, fingerprint=text_hash(today.text)) if today.status == OK else today
    got = await download(source.url, None, Path(tempfile.mkdtemp(dir=scratch)))
    try:
        text = await asyncio.to_thread(document_text, got.path) if got.path else ""
        today = await asyncio.to_thread(classify, got, text, known)  # a redirect home hashes the PDF, up to PDF_SECONDS
        if today.status != OK or today.path is None:
            return today
        # The tools' own rule, page cap included, or a long report would never match its baseline.
        return replace(today, fingerprint=await asyncio.to_thread(document_hash, today.path, text))
    except PdfTooSlow as exc:
        # The very bytes a long report's baseline hashed are unchanged; any other bytes hash is a false change.
        path = got.path
        if path is not None and known and await asyncio.to_thread(lambda: bytes_hash(path.read_bytes())) == known:
            return Today(got.url, OK, f"HTTP {got.status}", path=path, fingerprint=known)
        return Today(got.url, UNVERIFIED, str(exc))


async def fetch_all(sources: list[Source], scratch: Path) -> list[Today]:
    """In the sources' order, a few at a time."""
    gate = asyncio.Semaphore(FETCH_AT_ONCE)

    async def one(source: Source) -> Today:
        async with gate:
            return await fetch_today(source, scratch)

    return list(await asyncio.gather(*(one(s) for s in sources)))


def classify(got: Fetched, text: str, known: str | None = None) -> Today:
    """A failure is unverified, never a change; only a 404, a 410 or a fall back to the home page is dead.
    `known` is the baseline's fingerprint: a URL that already landed on the home page when it was read is not dead."""
    url = got.url
    if got.disk_full:
        return Today(url, UNVERIFIED, "Sangam's disk was full")
    if got.refused:
        return Today(url, UNVERIFIED, got.refused)
    if got.status in GONE:
        return Today(url, DEAD, f"HTTP {got.status}")
    if got.too_large:
        return Today(url, UNVERIFIED, "larger than the download limit")
    if got.error:
        return Today(url, UNVERIFIED, got.error)
    if got.status is not None and not 200 <= got.status < 300:
        return Today(url, UNVERIFIED, f"HTTP {got.status}")
    if _sent_home(url, got.final_url) and not _reads_as_before(got, text, known):
        return Today(url, DEAD, f"redirected to the home page {got.final_url}")
    if got.document:
        return Today(url, UNVERIFIED, f"now serves a {got.document}, not a page")
    if got.path is not None and "html" in got.content_type.lower():
        return Today(url, UNVERIFIED, "now serves a web page, not a document")
    if not text.strip() and got.path is None:
        return Today(url, UNVERIFIED, "no readable text")
    return Today(url, OK, f"HTTP {got.status}", text=text, path=got.path)


def _reads_as_before(got: Fetched, text: str, known: str | None) -> bool:
    if not known:
        return False
    if got.path is not None:
        return document_hash(got.path, text) == known
    return bool(text.strip()) and text_hash(text) == known


def _sent_home(url: str, final_url: str | None) -> bool:
    """A page that redirects to its site's root is a soft 404: the page is gone, the site isn't."""
    if not final_url:
        return False
    asked, landed = urlsplit(url), urlsplit(final_url)
    return asked.path.strip("/") != "" and landed.path.strip("/") == "" and not landed.query


def describe(slug: str, today: list[Today]) -> str:
    counts = {s: sum(t.status == s for t in today) for s in (OK, UNVERIFIED, DEAD)}
    head = f"{slug}: fetched {len(today)} · {counts[OK]} ok · {counts[UNVERIFIED]} unverified · {counts[DEAD]} dead"
    lines = [head]
    lines += [f"  {t.status:10}  {t.url}" + ("" if t.status == OK else f"  ({t.reason[:160]})") for t in today]
    return "\n".join(lines)
