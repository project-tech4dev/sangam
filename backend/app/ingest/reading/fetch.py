"""Fetch and clean a page or document, the one way both the researcher and the change check do it."""

from __future__ import annotations

import asyncio
import errno
import hashlib
import json
import shutil
import time
import uuid
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import trafilatura

from app.core.config import get_settings
from app.core.egress import TRUST
from app.core.extract import PdfTooSlow, extract_pdf_text, pdf_page_count
from app.ingest.adapters._http import TIMEOUT_SECONDS, USER_AGENT
from app.ingest.reading import ocr
from app.ingest.reading.access import canonical_url, check_url, source_banner
from app.ingest.reading.fingerprint import bytes_hash, text_hash
from app.ingest.reading.links import HEADING, MAX_LINKS, link_list, same_site_links
from app.ingest.reading.registry import rule_for_url
from app.ingest.reading.seen import note as note_read
from app.ingest.reading.snapshots import SavedReading, remember, saved_reading
from app.integrations import storage
from app.integrations.storage import safe_name


def downloads_dir() -> Path:
    directory = Path(get_settings().downloads_dir)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def free_disk_mb() -> int:
    return shutil.disk_usage(downloads_dir()).free // (1024 * 1024)


def prune_downloads(max_age_min: int) -> int:
    """Delete downloads older than max_age_min; runs share the folder, so age is the only safe test."""
    cutoff = time.time() - max_age_min * 60
    removed = 0
    for path in downloads_dir().iterdir():
        try:
            if path.is_file() and path.stat().st_mtime < cutoff:
                path.unlink()
                removed += 1
        except OSError:  # another worker removed it first
            continue
    return removed


def url_tag(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:8]


DISK_FULL_LEAD = "ERROR: Sangam's server ran out of disk space"
DISK_FULL = (DISK_FULL_LEAD + " while saving {url}. The source is fine: "
             "do not record this as a gap in it. Move on without this document.")


MAX_DOWNLOAD_MB = storage.MAX_ARCHIVE_BYTES // (1024 * 1024)  # whatever is read can be archived
# Between bytes: a stalled download gives up (NSE held 9 reads for 8 min).
DOCUMENT_TIMEOUT = 30
# Past DOWNLOAD_SECONDS only a trickle under MIN_KB_PER_SECOND gives up; a slow, steady host finishes within DOWNLOAD_LONGEST.
DOWNLOAD_SECONDS = 90
MIN_KB_PER_SECOND = 20
DOWNLOAD_LONGEST = 600
# A host that timed out this often in SLOW_FOR seconds is not asked again; in memory, so a restart forgets it.
SLOW_AFTER = 2
SLOW_FOR = 3600  # shared by every run on the instance, so a short outage costs an hour, not a day
_TIMEOUTS: dict[str, list[float]] = {}
# A longer PDF is fingerprinted by its bytes: parsing all of a 400-page report held the tool's reply for minutes.
MAX_HASHED_PAGES = 100
WORD = "wordprocessingml"  # in a .docx's content type
PAGE_HEADERS = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,*/*",
                "Accept-Encoding": "gzip, deflate"}


class _Stop(Exception):
    """Raised from the request hook: a redirect led somewhere this tool may not go."""

    def __init__(self, reply: str):
        super().__init__(reply)
        self.reply = reply


def _client(original: str, **kwargs: Any) -> httpx.AsyncClient:
    """A client that runs check_url on every hop BEFORE it is requested; httpx calls request hooks per redirect.
    A read that starts on a path-scoped source must stay on that source's allowed paths."""
    start = rule_for_url(original)
    scoped = start[1] if start and start[1].path_scoped else None

    async def guard(request: httpx.Request) -> None:
        target = str(request.url)
        if target == canonical_url(original):
            return  # the caller checked this exact URL already; both sides are httpx's form
        here = rule_for_url(target)
        if scoped is not None and (here is None or here[1].key != scoped.key):
            raise _Stop(f"REFUSED: {original} led to {target}, which is off {scoped.name}'s allowed paths "
                        f"and was not requested. Report this; do not follow it another way.")
        refusal = await check_url(target)
        if refusal:
            raise _Stop(f"REFUSED: {original} led to {target}, which was not requested. {refusal}")

    return httpx.AsyncClient(follow_redirects=True, event_hooks={"request": [guard]}, verify=TRUST, **kwargs)


def _compact_json(text: str) -> str:
    """A GitHub directory listing as one line per entry; any other JSON as it came."""
    try:
        data = json.loads(text)
    except ValueError:
        return text
    if isinstance(data, list) and data and all(isinstance(e, dict) and "name" in e and "type" in e for e in data):
        return "\n".join(f"{e['name']} · {e['type']} · {e.get('download_url') or e.get('path', '')}" for e in data)
    return text


@dataclass(frozen=True)
class Fetched:
    """One fetch, before anything is archived: the text or file, or why there is none."""

    url: str
    final_url: str | None = None
    status: int | None = None
    content_type: str = ""
    text: str = ""
    document: str | None = None  # "PDF" or "Word file" when a page URL served a file
    path: Path | None = None  # where a downloaded document was saved
    size: int = 0
    refused: str | None = None  # the whole REFUSED message
    error: str | None = None  # "<ExceptionType>: <message>" when no usable answer came back
    too_large: bool = False
    timed_out: bool = False
    disk_full: bool = False  # Sangam's own disk, not the source
    links: tuple[tuple[str, str], ...] = ()  # (text, url) same-site links, most wanted first


async def fetch_page(url: str, links: bool = False) -> Fetched:
    """Fetch and clean a page with the same access checks as research, and write nothing."""
    url = canonical_url(url)
    refusal = await check_url(url)
    if refusal:
        return Fetched(url, refused=f"REFUSED: {refusal}")
    try:
        async with _client(url, timeout=TIMEOUT_SECONDS, headers=PAGE_HEADERS) as client:
            response = await client.get(url)
    except _Stop as stop:
        return Fetched(url, refused=stop.reply)
    except httpx.HTTPError as exc:
        return Fetched(url, error=f"{type(exc).__name__}: {exc}", timed_out=isinstance(exc, httpx.TimeoutException))
    content_type = response.headers.get("content-type", "").lower()
    seen = Fetched(url, final_url=str(response.url), status=response.status_code, content_type=content_type,
                   size=len(response.content))
    if not response.is_success:
        return seen
    if kind := document_kind(content_type, url):
        return replace(seen, document=kind)
    # trafilatura finds nothing in JSON (GuideStar's search, GitHub listings) or raw markdown (a dossier).
    if "json" in content_type:
        text = _compact_json(response.text)
    elif content_type.startswith("text/plain") or "markdown" in content_type:
        text = response.text
    else:
        # trafilatura drops links, which left the researcher guessing paths; they are kept apart.
        text = trafilatura.extract(response.text, url=url) or ""
        if links:
            return replace(seen, text=text, links=_readable_links(response.text, seen.final_url or url))
    return replace(seen, text=text)


def _readable_links(html: str, url: str) -> tuple[tuple[str, str], ...]:
    """A path-scoped source lists only its allowed paths; anything else would be a REFUSED read."""
    links = same_site_links(html, url, limit=None)
    start = rule_for_url(url)
    if start and start[1].path_scoped:
        source = start[1]
        links = [(t, u) for t, u in links
                 if (here := rule_for_url(u)) and here[1].key == source.key and source.path_refusal(u) is None]
    return tuple(links[:MAX_LINKS])


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").removeprefix("www.")


def slow_host(url: str) -> str | None:
    """The host, when it timed out SLOW_AFTER times in the last SLOW_FOR seconds."""
    host, now = _host(url), time.monotonic()
    recent = [t for t in _TIMEOUTS.get(host, []) if now - t < SLOW_FOR]
    if recent:
        _TIMEOUTS[host] = recent
    else:
        _TIMEOUTS.pop(host, None)
    return host if len(recent) >= SLOW_AFTER else None


def _note_timeout(got: Fetched) -> None:
    if got.timed_out:
        _TIMEOUTS.setdefault(_host(got.url), []).append(time.monotonic())


def _slow_reply(url: str, host: str) -> str:
    return (f"ERROR: {host} timed out {SLOW_AFTER} times in the last hour, so {url} was not requested. "
            "Find the fact on another source, or record a gap that names this one.")


GONE = (404, 410)
# A host's home page links, fetched once an hour however many of its guessed paths 404.
_HOME_LINKS: dict[str, tuple[float, tuple[tuple[str, str], ...]]] = {}


def already_read(url: str, seen: SavedReading) -> str:
    return (f"ALREADY READ: this version of {url} is unchanged since the saved research read it on "
            f"{seen.researched_on:%d %b %Y}, and its facts are in that research. Not sent again. "
            "If you need its text for an open item, call read_page again and the text comes back.")


async def _home_links(home: str) -> tuple[tuple[str, str], ...]:
    now = time.monotonic()
    if (cached := _HOME_LINKS.get(home)) and now - cached[0] < SLOW_FOR:
        return cached[1]
    if slow_host(home):
        return ()
    page = await fetch_page(home, links=True)
    _note_timeout(page)
    if page.status is not None and 200 <= page.status < 300:  # a failed fetch is tried again next time
        _HOME_LINKS[home] = (now, page.links)
    return page.links


async def _gone_reply(url: str, status: int) -> str:
    """A missing page, with its site's home page links: most 404s were guessed paths on a site that works."""
    reply = f"ERROR: {url} returned HTTP {status}. Nothing was read."
    parts = urlsplit(url)
    home = f"{parts.scheme}://{parts.netloc}/"
    if url.rstrip("/") == home.rstrip("/"):
        return reply
    links = link_list(list(await _home_links(home)), f"The home page, {home}, links to these; open one, or "
                                                     "search, rather than guessing another path:")
    return f"{reply}\n\n{links}" if links else reply


async def read_page_text(url: str, subject: str | None = None) -> str:
    """`subject` is the slug of the saved research a Scout top-up builds on; a page it read is not sent again."""
    if host := slow_host(canonical_url(url)):
        return _slow_reply(canonical_url(url), host)
    page = await fetch_page(url, links=True)
    _note_timeout(page)
    url = page.url
    if page.refused:
        return page.refused
    if page.error:
        return f"ERROR: fetching {url} failed ({page.error})."
    if page.status in GONE:
        return await _gone_reply(url, page.status)
    if page.status is not None and not 200 <= page.status < 300:
        return f"ERROR: {url} returned HTTP {page.status}. Nothing was read."
    if page.document:
        return (
            f"{url} is a {page.document} ({page.size:,} bytes). Use fetch_document to save it, "
            f"then read_document_pages to read it."
        )
    text = page.text
    links = link_list(list(page.links), HEADING)
    if not text.strip():
        # A page built in JavaScript often still has its menu: the links are what the researcher needs.
        return f"No readable text could be extracted from {url}." + (f"\n\n{links}" if links else "")
    fingerprint = text_hash(text)
    note_read(url, page.final_url)
    if saved := await saved_reading(url, fingerprint, subject):
        await remember(url, "page", fingerprint, saved.archive_key)
        return already_read(url, saved)
    # Kept as read, so a fact outlives a page that changes; silent like fetch_document's archive.
    await remember(url, "page", fingerprint, await archive_page(url, text))
    # Uncut: a long page is evicted to a file the researcher pages back with read_file, so links go first.
    return source_banner(page.final_url or url) + (f"{links}\n\n" if links else "") + text


def document_kind(content_type: str, url: str) -> str | None:
    path = url.lower().split("?")[0]
    if "pdf" in content_type or path.endswith(".pdf"):
        return "PDF"
    if WORD in content_type or path.endswith(".docx"):
        return "Word file"
    return None


async def archive_page(url: str, text: str) -> str | None:
    """A page's cleaned text in the source archive; its key, or None when Storage is off or the upload failed."""
    data = text.encode()
    return await storage.upload(storage.SOURCE_ARCHIVE, storage.archive_key(url, data, page_name(url)), data,
                                "text/markdown; charset=utf-8")


async def archive_document(url: str, path: Path, content_type: str | None) -> str | None:
    data = path.read_bytes()
    return await storage.upload(storage.SOURCE_ARCHIVE, storage.archive_key(url, data, path.name.removeprefix(f"{url_tag(url)}-")),
                                data, content_type or "application/octet-stream")


def page_name(url: str) -> str:
    """A readable file name for an archived page: axisbankfoundation.org-what-we-do.md."""
    rest = url.split("://", 1)[-1].split("?")[0].split("#")[0].strip("/")
    host, _, path = rest.partition("/")
    stem = "-".join(p for p in [host.removeprefix("www."), *path.split("/")] if p)
    return safe_name(stem.removesuffix(".html").removesuffix(".htm"))[:100] + ".md"


async def download(url: str, filename: str | None, directory: Path | None = None) -> Fetched:
    """Download a document with the same access checks as research, and archive nothing."""
    url = canonical_url(url)
    refusal = await check_url(url)
    if refusal:
        return Fetched(url, refused=f"REFUSED: {refusal}")
    limit = MAX_DOWNLOAD_MB * 1024 * 1024
    part: Path | None = None
    loop = asyncio.get_running_loop()
    try:
        async with asyncio.timeout(DOWNLOAD_LONGEST), \
                _client(url, timeout=DOCUMENT_TIMEOUT, headers=PAGE_HEADERS) as client, \
                client.stream("GET", url) as response:
            response.raise_for_status()
            declared = response.headers.get("content-length", "")
            if declared.isdigit() and int(declared) > limit:
                return Fetched(url, status=response.status_code, too_large=True)
            # Runs share the folder: the URL's hash keeps two sources' report.pdf apart.
            base = safe_name(filename or url.split('?')[0].rstrip('/').rsplit('/', 1)[-1])
            name = safe_name(f"{url_tag(url)}-{base}")
            content_type = response.headers.get("content-type", "application/octet-stream")
            # A Word file served from a link without its extension is still paged by paragraph.
            if WORD in content_type.lower() and not name.lower().endswith(".docx"):
                name = safe_name(f"{name}.docx")
            destination = (directory or downloads_dir()) / name
            # Written aside and renamed into place, so a run reading the same URL never sees half a file.
            part = destination.with_name(f"{name}.{uuid.uuid4().hex[:8]}.part")
            size, started = 0, loop.time()
            # Blocking write of a bounded download, behind the run gate.
            # An async file layer would cost more than it saves here.
            with open(part, "wb") as fh:  # noqa: ASYNC230
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > limit:
                        return Fetched(url, status=response.status_code, too_large=True)
                    fh.write(chunk)
                    elapsed = loop.time() - started
                    if elapsed > DOWNLOAD_SECONDS and size < MIN_KB_PER_SECOND * 1024 * elapsed:
                        return Fetched(url, error=_TOO_SLOW)
            final_url = str(response.url)
        part.replace(destination)
    except _Stop as stop:
        return Fetched(url, refused=stop.reply)
    except httpx.HTTPStatusError as exc:
        return Fetched(url, status=exc.response.status_code, error=f"{type(exc).__name__}: {exc}")
    except httpx.HTTPError as exc:
        return Fetched(url, error=f"{type(exc).__name__}: {exc}", timed_out=isinstance(exc, httpx.TimeoutException))
    except TimeoutError:
        # Not timed_out: a big file from a slow but working host must not block the host for SLOW_FOR.
        return Fetched(url, error=_TOO_LONG)
    except OSError as exc:
        if exc.errno not in (errno.ENOSPC, errno.EDQUOT):
            raise
        return Fetched(url, refused=DISK_FULL.format(url=url), disk_full=True)
    finally:
        if part is not None:
            part.unlink(missing_ok=True)  # already gone once renamed into place
    return Fetched(url, final_url=final_url, status=200, content_type=content_type, path=destination, size=size)


_TOO_SLOW = f"the download ran slower than {MIN_KB_PER_SECOND} KB/s"
_TOO_LONG = f"the download took over {DOWNLOAD_LONGEST} seconds"


async def fetch_document_file(url: str, filename: str | None, subject: str | None = None) -> str:
    if host := slow_host(canonical_url(url)):
        return _slow_reply(canonical_url(url), host)
    got = await download(url, filename)
    _note_timeout(got)
    url = got.url
    if got.refused:
        return got.refused
    if got.too_large:
        return f"ERROR: {url} is larger than the {MAX_DOWNLOAD_MB} MB limit."
    if got.error or got.path is None:
        return f"ERROR: download of {url} failed ({got.error})."
    destination, name = got.path, got.path.name
    note_read(url, got.final_url)
    # Archive it, so a fact outlives its source URL. Silent either way: the
    # model cannot act on a storage failure, and downloads_dir is still where
    # read_document_pages looks.
    key = await archive_document(url, destination, got.content_type)
    if key:
        # Hashed afresh, not looked up by key: a hash stored by an older PDF engine would never match today's.
        try:
            fingerprint = await asyncio.to_thread(document_hash, destination)
        except PdfTooSlow:  # by its bytes; a change check that is as slow to read it says unverified, not changed
            fingerprint = await asyncio.to_thread(lambda: bytes_hash(destination.read_bytes()))
        seen = await saved_reading(url, fingerprint, subject)
        if (snapshot_id := await remember(url, "document", fingerprint, key)) and ocr.enabled():
            ocr.note_file(await asyncio.to_thread(lambda: bytes_hash(destination.read_bytes())), snapshot_id)
        if seen:
            return (f"Saved {name} ({got.size:,} bytes). It is the version the saved research read on "
                    f"{seen.researched_on:%d %b %Y}, so its facts are in that research: read its pages only for an "
                    f"open item, with read_document_pages('{name}').")
    return f"Saved {name} ({got.size:,} bytes). Read it with read_document_pages('{name}')."


def document_text(path: Path) -> str:
    """A PDF's whole text; empty for a scan, a damaged PDF, or any other file."""
    if not _is_pdf(path):
        return ""
    try:
        text, _ = extract_pdf_text(path, max_chars=None)  # every page: a change on page 80 is a change
    except PdfTooSlow:
        raise  # a slow read is not an empty one: the caller decides
    except Exception:  # noqa: BLE001 - a damaged PDF raises many types, and the read must not fail
        return ""
    return text if text.strip() else ""


def _is_pdf(path: Path) -> bool:
    """By its first bytes, not its name: a PDF from /download?id=42 is saved without .pdf."""
    with open(path, "rb") as fh:
        return b"%PDF-" in fh.read(1024)


def document_hash(path: Path, text: str | None = None) -> str:
    """A PDF by its text, so a re-export with new dates is not a change; a scan, a PDF over MAX_HASHED_PAGES
    or any other file by its bytes. Pass `text` when document_text already read it."""
    if _page_count(path) > MAX_HASHED_PAGES:
        return bytes_hash(path.read_bytes())
    text = document_text(path) if text is None else text
    return text_hash(text) if text else bytes_hash(path.read_bytes())


def _page_count(path: Path) -> int:
    """Without reading any page's text, so a long report is not parsed to fingerprint it."""
    if not _is_pdf(path):
        return 0
    try:
        return pdf_page_count(path)
    except PdfTooSlow:
        raise
    except Exception:  # noqa: BLE001 - a damaged PDF is hashed by its bytes anyway
        return 0
