"""The Langfuse public API as the improvement loop uses it: no app imports, so a read-only command stays light."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from typing import Any

import httpx


def queue_name(month: str, agent: str) -> str:
    """This month's open-coding queue; with month "" the suffix every month's queue of the agent shares."""
    return f"{month} Open coding - {agent.title()}".lstrip()


def checked(response: httpx.Response) -> dict:
    """Langfuse explains a 400 in the body, which raise_for_status drops."""
    if response.is_error:
        sys.exit(f"Langfuse {response.status_code} on {response.request.url}: {response.text[:500]}")
    return response.json()


class Langfuse:
    def __init__(self) -> None:
        public, secret = os.environ.get("LANGFUSE_PUBLIC_KEY"), os.environ.get("LANGFUSE_SECRET_KEY")
        if not (public and secret):
            sys.exit("LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are not set.")
        host = os.environ.get("LANGFUSE_BASE_URL") or os.environ.get("LANGFUSE_HOST") or "https://cloud.langfuse.com"
        self.http = httpx.Client(base_url=host, auth=(public, secret), timeout=60)

    def get(self, path: str, **params: Any) -> dict:
        return checked(self.http.get(f"/api/public/{path}", params=params))

    def post(self, path: str, body: dict) -> dict:
        return checked(self.http.post(f"/api/public/{path}", json=body))

    def pages(self, path: str, **params: Any) -> Iterator[dict]:
        cursor = None
        while True:
            page = self.get(path, limit=100, **params, **({"cursor": cursor} if cursor else {}))
            yield from page["data"]
            if not (cursor := page.get("meta", {}).get("cursor")):
                return

    def numbered(self, path: str) -> Iterator[dict]:
        """The older list endpoints page by number, not cursor."""
        page = 1
        while rows := self.get(path, page=page, limit=100)["data"]:
            yield from rows
            page += 1

    def find(self, path: str, name: str) -> dict | None:
        return next((row for row in self.numbered(path) if row["name"] == name), None)
