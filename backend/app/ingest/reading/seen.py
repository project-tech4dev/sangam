"""The URLs one researcher actually opened, so a URL it only cites earns no trust."""

from __future__ import annotations

from contextvars import ContextVar
from urllib.parse import urlsplit

import httpx

from app.ingest.reading.access import canonical_url
from app.ingest.reading.registry import normal_host

# Set per researcher by draft.drafting(); None outside a researcher, where nothing is checked.
READ: ContextVar[set[str] | None] = ContextVar("import_read_urls", default=None)


def key(url: str) -> str:
    """Scheme, www., a trailing slash, a #fragment and dot segments never make two URLs different."""
    try:
        parts = urlsplit(canonical_url((url or "").strip()))
    except (ValueError, httpx.InvalidURL):
        return ""
    query = f"?{parts.query}" if parts.query else ""
    return f"{normal_host(parts.hostname)}{parts.path.rstrip('/')}{query}"


def note(*urls: str | None) -> None:
    read = READ.get()
    if read is not None:
        read.update(k for k in map(key, filter(None, urls)) if k)
