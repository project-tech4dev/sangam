from collections import Counter

from improve.releases import count, main, report


def test_traces_without_a_release_count_as_none():
    assert count([{"release": "abc1234"}, {"release": None}, {}]) == Counter({"abc1234": 1, "(none)": 2})


def test_report_names_missing_field_only_when_there_were_traces():
    lines = report(Counter({"(none)": 2}), "2026-12-13T00:00:00Z", {"id", "traceId"})
    assert lines[0] == "2 production traces since 2026-12-13"
    assert "no release field" in lines[-1]
    assert report(Counter(), "2026-12-13T00:00:00Z", set()) == ["0 production traces since 2026-12-13"]


def test_exit_is_zero_only_when_the_newest_trace_is_stamped(monkeypatch):
    found = [{"startTime": "2026-12-14T00:00:00Z", "release": None},
             {"startTime": "2026-12-15T00:00:00Z", "release": "abc1234"}]
    monkeypatch.setattr("improve.releases.Langfuse", lambda: None)
    monkeypatch.setattr("improve.releases.roots", lambda *a: found)
    assert main(["--agent", "ask"]) == 0
    monkeypatch.setattr("improve.releases.roots", lambda *a: found[:1])
    assert main(["--agent", "ask"]) == 1


def test_environment_option_reaches_the_query(monkeypatch):
    seen = []
    monkeypatch.setattr("improve.releases.Langfuse", lambda: None)
    monkeypatch.setattr("improve.releases.roots", lambda *a: seen.append(a[-1]) or [])
    assert main(["--environment", "aws"]) == 1
    assert seen == ["aws"]
    main([])
    assert seen[-1] == "production"
