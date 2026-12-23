"""The system prompt's contract with the tools."""

from __future__ import annotations

import re
import runpy
from pathlib import Path

import pytest

from app.ask import prompt as prompt_module
from app.ask.prompt import SYSTEM_PROMPT

TOOLS_DIR = Path(__file__).resolve().parents[1] / "app" / "ask" / "tools"

# Markers written as literal f-strings, e.g. f"[graph:{edge.uuid[:8]}]".
_LITERAL = re.compile(r"\[([a-z_]+):\{")


def emitted_markers() -> set[str]:
    """Every citation kind a tool can put in front of a row."""
    from app.ask.tools.sql.catalog import CITE_COLUMNS

    literal = {
        kind
        for path in TOOLS_DIR.glob("*.py")
        for kind in _LITERAL.findall(path.read_text(encoding="utf-8"))
    }
    return literal | set(CITE_COLUMNS.values())


def test_tools_emit_the_markers_we_think_they_do():
    """Guards the guard: if either source stops producing kinds, the test below
    passes vacuously."""
    assert emitted_markers() == {"org", "funder", "activity", "score", "news", "mca", "graph"}


def test_prompt_documents_every_marker_the_tools_emit():
    missing = [kind for kind in sorted(emitted_markers()) if f"[{kind}:" not in SYSTEM_PROMPT]
    assert not missing, (
        f"tools emit {missing} but app/ask/instructions.md never names "
        f"{'them' if len(missing) > 1 else 'it'} — the model will not repeat "
        f"markers it was not told about, so those rows become uncitable"
    )


def test_prompt_is_loaded_not_empty():
    """A missing or truncated instructions.md would leave the agent answering from
    general knowledge with no citations — the exact failure the prompt prevents."""
    assert len(SYSTEM_PROMPT.strip()) > 500
    assert "Sangam" in SYSTEM_PROMPT


def test_an_empty_web_file_stops_the_import(monkeypatch):
    """Empty, the swap would insert NO_WEB between every character; run in a fresh namespace so WEB stays intact."""
    real = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: "" if self.name == "web.md" else real(self, *a, **k))
    with pytest.raises(RuntimeError, match="web instructions are empty"):
        runpy.run_path(prompt_module.__file__)


def test_prompt_names_every_registered_tool():
    """Routing rules reference tools by their exact Python identifier, so a renamed or newly added tool
    leaves the prompt pointing at nothing — or"""
    from app.ask.agent import TOOLS

    missing = [t.name for t in TOOLS if t.name not in SYSTEM_PROMPT]
    assert not missing, f"registered but never mentioned in instructions.md: {missing}"


def test_retry_budget_in_the_prompt_matches_the_middleware():
    """The prompt asks the model to stop after N attempts and the middleware enforces N. If they drift,
    the model either gives up early or is cut off"""
    from app.ask.middleware import MAX_SQL_ATTEMPTS

    words = {3: "three", 4: "four", 5: "five", 6: "six"}
    said = rf"after ({MAX_SQL_ATTEMPTS}|{words.get(MAX_SQL_ATTEMPTS, MAX_SQL_ATTEMPTS)}) failed attempts"
    assert re.search(said, SYSTEM_PROMPT, re.IGNORECASE)


def test_the_prompt_lists_every_table():
    from app.ask.tools.sql.catalog import CATALOG

    assert "{{" not in SYSTEM_PROMPT
    missing = [name for name, t in CATALOG.items() if f"  {name} — {t.description}" not in SYSTEM_PROMPT]
    assert not missing, f"tables missing from the prompt's table map: {missing}"


def test_the_prompt_forbids_engineering_words_in_answers():
    assert "never name a tool, table, column, id, code or rubric version" in SYSTEM_PROMPT.lower()
