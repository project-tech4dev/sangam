"""The agent's system prompt, authored as markdown in instructions.md."""

from __future__ import annotations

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


# The web section is its own file, so a caller without web tools swaps the whole of it, whatever it says.
_WEB = Path(__file__).parent / "web.md"
WEB = _WEB.read_text(encoding="utf-8").strip()
# Empty, the swap below would insert NO_WEB between every character.
if not WEB:
    raise RuntimeError(f"agent web instructions are empty: {_WEB}")
NO_WEB = ("## The web\n\nYou have no web search here. Answer from Sangam's records and the quick scans, "
          "and say plainly what they leave open.")


def without_web(text: str) -> str:
    """The prompt for an Ask with no web tools, so it never claims a search it cannot make."""
    return text.replace(WEB, NO_WEB)


def render_prompt(settings: Settings) -> str:
    """The prompt with the catalog's table list in it; .replace, not .format, as the file is full of braces."""
    text = _INSTRUCTIONS_MD.replace("{{TABLE_MAP}}", TABLE_MAP)
    return f"{text.rstrip()}\n\n{WEB if settings.ask_web_enabled else NO_WEB}\n"


# For tests and tooling; build_agent renders from the Settings it was given.
SYSTEM_PROMPT = render_prompt(get_settings())

