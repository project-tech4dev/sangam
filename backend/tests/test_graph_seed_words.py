"""What the graph cites as a fact's source is plain words: no table names, no "hand-vetting"."""

import pathlib
import sys
from datetime import UTC, datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))  # repo root, for `seed`

from seed import graph_seed

ROWS = [
    [{"name": "F", "funder_type": "csr", "india_csr": True, "profile": {}, "focus_sectors": [], "geographies": []}],
    [{"name": "O", "legal_form": "Trust", "registration_date": None, "district": "D", "state": "S", "sectors": [], "ids": ""}],
    [{"title": "Water", "status": None, "start_date": None, "end_date": None, "notes": None, "funder_name": "F",
      "org_name": "O", "program_name": None}],
    [{"org_name": "O", "funder_name": "F", "label": "Geography", "reason": "works there",
      "adjusted_at": datetime(2025, 1, 2, 9, 30, tzinfo=UTC)}],
]


class FakeConn:
    def __init__(self):
        self.calls = iter(ROWS)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, _sql):
        rows = next(self.calls)
        return type("Result", (), {"fetchall": lambda _self: rows})()


def test_episode_sources_read_as_plain_words(monkeypatch):
    monkeypatch.setattr(graph_seed.psycopg, "connect", lambda *a, **k: FakeConn())
    episodes = graph_seed.collect_episodes("postgresql://unused")
    for ep in episodes:
        assert "vetting" not in ep["description"].lower() or ep["description"].startswith("Sangam vetting team")
        assert "hand-vetting" not in (ep["description"] + ep["body"]).lower()
        assert "_" not in ep["description"], ep["description"]
    assert episodes[-1]["description"] == "Sangam vetting team · checked 2025-01-02"
