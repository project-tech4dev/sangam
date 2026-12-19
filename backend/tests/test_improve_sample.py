from improve.notes import gather, newest
from improve.sample import Trace, collect, pick, queue


def traces(k: int) -> list[Trace]:
    return [Trace(f"t{i:03}", f"2026-11-{1 + i % 28:02}T{i % 24:02}:00:00Z", seconds=i % 7, usd=(i * 37 % 11) / 100)
            for i in range(k)]


class TestPick:
    def test_every_flagged_trace_is_read(self):
        pool = traces(300)
        for t in pool[::50]:
            t.flags.add("audit:grain")
        picked = {t.id for t, _ in pick(pool, 100)}
        assert {t.id for t in pool[::50]} <= picked

    def test_fewer_traces_than_n_reads_them_all(self):
        assert len(pick(traces(40), 100)) == 40

    def test_takes_n_with_a_reason_each_oldest_first(self):
        picked = pick(traces(300), 100)
        assert len(picked) == 100
        assert {r for _, r in picked} <= {"slow", "costly", "random"}
        starts = [t.start for t, _ in picked]
        assert starts == sorted(starts)

    def test_the_slowest_trace_is_read(self):
        pool = traces(300)
        pool[123].seconds = 999
        assert ("t123", "slow") in {(t.id, r) for t, r in pick(pool, 100)}

    def test_the_same_seed_picks_the_same_traces(self):
        assert pick(traces(300), 50, seed=3) == pick(traces(300), 50, seed=3)

    def test_more_flagged_than_n_keeps_n(self):
        pool = traces(30)
        for t in pool:
            t.flags.add("error")
        assert len(pick(pool, 10)) == 10


class FakeLangfuse:
    def __init__(self, rows: dict[str, list[dict]], existing: dict[str, list[dict]] | None = None):
        self.rows, self.existing, self.posts = rows, existing or {}, []

    def pages(self, path, **params):
        key = params.get("level") or ("failed" if "failed:" in params.get("filter", "") else None) or params.get("type") or path
        if params.get("isRootObservation"):
            key = "roots"
        return iter(self.rows.get(key, []))

    def numbered(self, path):
        return iter(self.existing.get(path, []))

    def find(self, path, name):
        return next((r for r in self.existing.get(path, []) if r["name"] == name), None)

    def post(self, path, body):
        self.posts.append((path, body))
        return {"id": f"new-{len(self.posts)}", **body}


SPEC = {"trace": "sangam_ask", "audit_score": "answer_audit", "audit_checks": ["grain", "numbers"]}


class TestCollect:
    def test_marks_time_cost_and_warnings(self):
        lf = FakeLangfuse({
            "roots": [
                {"traceId": "a", "startTime": "2026-12-01T10:00:00Z", "endTime": "2026-12-01T10:00:30Z",
                 "output": "fine"},
                {"traceId": "b", "startTime": "2026-12-02T10:00:00Z", "endTime": None,
                 "output": "I have no answer to give to that. Could you put the question another way?"},
            ],
            "GENERATION": [{"traceId": "a", "totalCost": 0.02}, {"traceId": "a", "totalCost": 0.01}],
            "ERROR": [{"traceId": "a"}, {"traceId": "elsewhere"}],
            "failed": [{"traceId": "b"}],
            "v3/scores": [
                {"subject": {"kind": "trace", "id": "a"}, "metadata": {"check": "grain"}},
                {"subject": {"kind": "observation", "id": "o", "traceId": "b"}, "metadata": '{"check": "unsupported"}'},
                {"subject": {"kind": "trace", "id": "b"}, "metadata": None},
            ],
        })
        got = {t.id: t for t in collect(lf, SPEC, "2026-11-01T00:00:00Z")}
        assert got["a"].seconds == 30 and got["a"].usd == 0.03
        assert got["a"].flags == {"error", "audit:grain"}
        assert got["b"].flags == {"canned_stop", "tool_failed", "unfinished", "audit"}
        assert set(got) == {"a", "b"}


class TestQueue:
    def test_reuses_what_exists_and_adds_each_trace_once(self):
        lf = FakeLangfuse({}, existing={
            "score-configs": [{"name": "open_coding", "id": "c1"}, {"name": "pass_fail", "id": "c2"}],
            "annotation-queues": [{"name": "2026-12 Open coding - Ask", "id": "q1"}],
            "annotation-queues/q1/items": [{"objectId": "t000"}],
        })
        picked = pick(traces(3), 3)
        assert queue(lf, "ask", picked, "2026-12") == ("q1", 2)
        assert [p for p, _ in lf.posts] == ["annotation-queues/q1/items"] * 2

    def test_a_trace_an_earlier_month_queued_is_not_queued_again(self):
        lf = FakeLangfuse({}, existing={
            "score-configs": [{"name": "open_coding", "id": "c1"}, {"name": "pass_fail", "id": "c2"}],
            "annotation-queues": [{"name": "2026-12 Open coding - Ask", "id": "q1"},
                                  {"name": "2027-01 Open coding - Ask", "id": "q2"}],
            "annotation-queues/q1/items": [{"objectId": "t000"}, {"objectId": "t001"}],
        })
        assert queue(lf, "ask", pick(traces(3), 3), "2027-01") == ("q2", 1)

    def test_creates_the_configs_and_the_queue_when_missing(self):
        lf = FakeLangfuse({})
        _, added = queue(lf, "ask", pick(traces(2), 2), "2026-12")
        paths = [p for p, _ in lf.posts]
        assert paths[:3] == ["score-configs", "score-configs", "annotation-queues"]
        assert lf.posts[2][1]["scoreConfigIds"] == ["new-1", "new-2"] and added == 2


class TestNotes:
    def test_reads_labels_text_and_comments_and_lists_fails_first(self):
        lf = FakeLangfuse({"v3/scores": [
            {"name": "pass_fail", "value": "Pass", "subject": {"id": "a"}},
            {"name": "pass_fail", "value": "Fail", "subject": {"id": "b"}, "comment": "named the wrong funder"},
            {"name": "open_coding", "value": "counted grants, not funders", "subject": {"id": "c"}},
            {"name": "pass_fail", "value": 0, "subject": {"id": "c"}},
            {"name": "pass_fail", "value": "Pass", "subject": {}},
        ]}, existing={"annotation-queues/q1/items": [{"status": "COMPLETED"}, {"status": "PENDING"}]})
        status, notes = gather(lf, "q1")
        assert status == {"COMPLETED": 1, "PENDING": 1}
        assert [(n.trace_id, n.verdict, n.text) for n in notes] == [
            ("b", "Fail", "named the wrong funder"), ("c", "Fail", "counted grants, not funders"), ("a", "Pass", "")]

    def test_an_unknown_verdict_is_blank_not_fail(self):
        lf = FakeLangfuse({"v3/scores": [{"name": "pass_fail", "value": None, "subject": {"id": "a"}}]})
        assert [n.verdict for n in gather(lf, "q1")[1]] == [""]

    def test_without_a_month_the_newest_queue_of_the_agent(self):
        lf = FakeLangfuse({}, existing={"annotation-queues": [
            {"name": "2026-12 Open coding - Ask", "id": "q1"}, {"name": "2027-01 Open coding - Ask", "id": "q2"},
            {"name": "2027-02 Open coding - Scout", "id": "q3"}]})
        assert newest(lf, "ask", None)["id"] == "q2"
        assert newest(lf, "ask", "2026-12")["id"] == "q1"
