from __future__ import annotations

import json

from tests.evals import rescore


def test_rescore_counts_passes_and_failure_reasons_over_saved_runs(tmp_path, monkeypatch, capsys):
    ok = {"answer": "A Trust", "claims": [{"funder": "A Trust", "claim": "c", "kind": "theme",
                                            "verdict": "supported", "source": "tool:db_query"}], "stats": {}}
    empty = {"answer": "Which state?", "claims": [], "stats": {}}
    (tmp_path / "dev").mkdir()
    for n, out in enumerate((ok, empty)):
        (tmp_path / "dev" / f"base-run{n}-shard0.json").write_text(json.dumps({"ask-web": {"q1": out}}))
    (tmp_path / "dev" / "branch-run0-shard0.json").write_text(json.dumps({"ask-web": {"q1": empty}}))
    (tmp_path / "dev" / "base-run0-shard1.json").write_text(json.dumps({"ask-web": {"q1": {"failures": ["boom"]}}}))
    cases = tmp_path / "cases.jsonl"
    cases.write_text(json.dumps({"id": "q1", "must_not_ask_only": True}) + "\n\n")

    table = rescore.rescore({"q1": {"id": "q1", "must_not_ask_only": True}}, rescore.load([tmp_path], "base"))
    assert table == {"q1": {"passed": 1, "runs": 3, "reasons": {"the answer names no funder": 1, "boom": 1}}}

    monkeypatch.setenv("ANALYST_CASES", str(cases))
    assert rescore.main([str(tmp_path), "--side", "branch"]) == 0
    assert "0/1  q1" in capsys.readouterr().out
