"""The agent's system prompt, authored as markdown in instructions.md."""

from __future__ import annotations

import re
from pathlib import Path

from app.ask.tools.sql.catalog import TABLE_MAP
from app.core.config import Settings, get_settings

# Beside this module, not relative to the working directory: `make dev-backend` runs from backend/ while the
# container runs from /srv. Docker's `COPY app/ app/` and the compose mount of ./backend/app both carry .md.
_INSTRUCTIONS = Path(__file__).parent / "instructions.md"
_INSTRUCTIONS_MD = _INSTRUCTIONS.read_text(encoding="utf-8")

# An agent with no instructions answers from general knowledge and cites nothing,
# which is exactly the failure the prompt exists to prevent. Fail at import.
if not _INSTRUCTIONS_MD.strip():
    raise RuntimeError(f"agent instructions are empty: {_INSTRUCTIONS}")


_WEB_RULE = re.compile(r"^23\. The web\..*$", re.MULTILINE)
NO_WEB = ("23. The web. You have no web search here. Answer from Sangam's records and the quick scans, "
          "and say plainly what they leave open.")
# Checked at import, so swapping it out per call never has to fail.
if len(_WEB_RULE.findall(_INSTRUCTIONS_MD)) != 1:
    raise RuntimeError("rule 23, The web, must appear once in instructions.md")


def without_web(text: str) -> str:
    """The prompt for an Ask with no web tools, so it never claims a search it cannot make."""
    return _WEB_RULE.sub(lambda _: NO_WEB, text)


def render_prompt(settings: Settings) -> str:
    """The prompt with the catalog's table list in it; .replace, not .format, as the file is full of braces."""
    text = _INSTRUCTIONS_MD.replace("{{TABLE_MAP}}", TABLE_MAP)
    return text if settings.ask_web_enabled else without_web(text)


# For tests and tooling; build_agent renders from the Settings it was given.
SYSTEM_PROMPT = render_prompt(get_settings())

