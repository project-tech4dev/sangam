"""Every tool a person can watch run has a plain label, and the frontend's copy is fresh."""

import json
import re
from pathlib import Path

import pytest
from langchain_core.tools import tool

from app.agentkit.labels import NOT_OURS, package_tools, tool_labels

PLACEHOLDER = re.compile(r"\{(\w+)(?:\|(\w+))?\}")
FILTERS = {"host", "count", "file"}


def registered_names() -> set[str]:
    from app.ask import agent as ask
    from app.ingest import agent as ingest
    from app.proposals import agent as pitch

    names = {t.name for t in ask.TOOLS} | {w["name"] for w in ask.NATIVE_WEB}
    names |= {"read_file", "ls", "write_todos", "task"}
    for lst in (ingest.TOOLS, ingest.RESEARCHER_TOOLS, pitch.TOOLS, pitch.EVIDENCE_TOOLS,
                pitch.FUNDER_TOOLS, pitch.PUBLIC_TOOLS):
        names |= {t.name for t in lst}
    for spec in (ingest.CATALOG_WRITER, ingest.WORKBOOK_READER, ingest.VAULT_READER):
        names |= {t.name for t in spec["tools"]}
    return names


def test_every_registered_tool_has_a_label():
    labels = tool_labels()
    assert registered_names() - set(labels) == set()


def test_no_code_or_dash_in_any_label():
    for name, value in tool_labels().items():
        for text in filter(None, [value.get("label"), value.get("detail")]):
            bare = PLACEHOLDER.sub("", text)
            assert "_" not in bare, (name, text)
            assert "—" not in text and "–" not in text, (name, text)
            assert not re.search(r"#\d", text), (name, text)


def test_no_label_ends_in_a_preposition():
    # The detail joins with " · ", so "Checking what Sangam has on · X" would read broken.
    for name, value in tool_labels().items():
        if value.get("detail"):
            assert not re.search(r"\b(on|for|from|about|of|to)$", value["label"]), name


def test_every_placeholder_is_an_argument_of_its_tool():
    for t in package_tools():
        for arg, filt in PLACEHOLDER.findall((t.metadata or {}).get("detail") or ""):
            assert arg in t.args, (t.name, arg)
            assert not filt or filt in FILTERS, (t.name, filt)


def test_not_ours_placeholders_use_known_filters():
    for value in filter(None, NOT_OURS.values()):
        for _, filt in PLACEHOLDER.findall(value.get("detail") or ""):
            assert not filt or filt in FILTERS


def test_a_tool_with_no_label_raises():
    @tool
    def unlabelled(x: str) -> str:
        """A stub."""
        return x

    with pytest.raises(ValueError, match="unlabelled has no label"):
        tool_labels(extra=[unlabelled])


def test_ls_is_hidden():
    assert tool_labels()["ls"] == {"hidden": True}


def test_generated_file_is_fresh():
    path = Path(__file__).resolve().parents[2] / "frontend/lib/toolLabels.json"
    assert path.exists() and json.loads(path.read_text()) == tool_labels(), "run make tool-labels"
