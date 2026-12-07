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


_WEB_RULE = (Path(__file__).parent / "web.md").read_text(encoding="utf-8").strip()
_PUBLIC_RESEARCH_RULE = re.compile(r"^23\. Beyond the catalog\..*$", re.MULTILINE)


def render_prompt(settings: Settings) -> str:
    """The prompt with the catalog's table list in it; .replace, not .format, as the file is full of braces."""
    text = _INSTRUCTIONS_MD.replace("{{TABLE_MAP}}", TABLE_MAP)
    if settings.ask_web == "native":
        # With Anthropic's own search and fetch, Ask decides when to search; rule 23 is public_research's.
        text, swapped = _PUBLIC_RESEARCH_RULE.subn(lambda _: _WEB_RULE, text)
        if swapped != 1:
            raise RuntimeError("rule 23 not found in instructions.md; web.md has nothing to replace")
    return text


# For tests and tooling; build_agent renders from the Settings it was given.
SYSTEM_PROMPT = render_prompt(get_settings())

