"""Web searches failing in a row in this process: the pool worker pauses on it rather than pay for empty research."""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from typing import Any

from langchain_tavily import TavilySearch

FAILS_TO_PAUSE = 10
# A spent plan (432), a spent pay-as-you-go limit (433) or a bad key (401) needs a person, not a retry.
NEEDS_A_PERSON = re.compile(r"\bError (401|432|433)\b")
# Any other 4xx is the query's fault (too long, malformed), not search being down.
QUERY_ERROR = re.compile(r"\bError 4(?!01|29|32|33)\d\d\b")
# langchain_tavily raises an empty answer as an error with this text.
NO_RESULTS = "No search results found"
# Seconds to the next test search while paused: 5 min, 15 min, then hourly.
RETRY_AFTER = (300, 900, 3600)
PROBE_QUERY = "annual report"
PROBE_TIMEOUT = 30


def error_of(raw: Any) -> str | None:
    """langchain_tavily returns an API error as {"error": exc} instead of raising it."""
    if isinstance(raw, dict) and raw.get("error"):
        err = raw["error"]
        return f"{type(err).__name__}: {err}" if isinstance(err, BaseException) else str(err)
    return None


@dataclass
class Health:
    failed: int = 0
    last_error: str = ""
    probes: int = 0
    probe_at: float = 0.0

    def record(self, error: str | None) -> None:
        if error and QUERY_ERROR.search(error):
            return
        if error is None:
            self.failed, self.probes = 0, 0
            return
        self.failed += 1
        self.last_error = error
        if self.failed == FAILS_TO_PAUSE:
            self.probe_at = time.monotonic() + RETRY_AFTER[0]

    @property
    def down(self) -> bool:
        return self.failed >= FAILS_TO_PAUSE

    @property
    def needs_a_person(self) -> bool:
        return self.down and bool(NEEDS_A_PERSON.search(self.last_error))

    async def recovered(self, api_key: str) -> bool:
        """One test search when it is due; a credit or key failure is never retried, only a worker restart clears it."""
        if self.needs_a_person or time.monotonic() < self.probe_at:
            return False
        try:
            probe = TavilySearch(max_results=1, tavily_api_key=api_key).ainvoke({"query": PROBE_QUERY})
            error = error_of(await asyncio.wait_for(probe, timeout=PROBE_TIMEOUT))  # a hung probe must not stall the tick
        except Exception as exc:  # noqa: BLE001 - a failed probe keeps the pause
            error = f"{type(exc).__name__}: {exc}"
        self.record(error)
        if error is None:
            return True
        self.probes += 1
        self.probe_at = time.monotonic() + RETRY_AFTER[min(self.probes, len(RETRY_AFTER) - 1)]
        return False


HEALTH = Health()
