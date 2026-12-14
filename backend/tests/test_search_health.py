from __future__ import annotations

import asyncio

import pytest

from app.ingest.reading import search_health
from app.ingest.reading.search_health import FAILS_TO_PAUSE, RETRY_AFTER, Health, error_of


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(search_health.time, "monotonic", lambda: now[0])
    return now


@pytest.fixture
def tavily(monkeypatch):
    calls = []

    def answer(raw):
        class Search:
            def __init__(self, **kw):
                pass

            async def ainvoke(self, payload):
                calls.append(payload)
                if isinstance(raw, Exception):
                    raise raw
                return raw
        monkeypatch.setattr(search_health, "TavilySearch", Search)
    return answer, calls


def test_error_of_reads_the_wrapper_s_error_dict():
    assert error_of({"error": ValueError("Error 503: x")}) == "ValueError: Error 503: x"
    assert error_of({"results": []}) is None and error_of([]) is None


def test_ten_failures_in_a_row_pause_and_one_answer_clears_them():
    health = Health()
    for _ in range(FAILS_TO_PAUSE - 1):
        health.record("Exception: Error 503: down")
    assert not health.down
    health.record("Exception: Error 503: down")
    assert health.down and not health.needs_a_person
    health.record(None)
    assert not health.down


@pytest.mark.parametrize("code", ["401", "432", "433"])
async def test_a_credit_or_key_failure_is_never_probed(code, tavily):
    answer, calls = tavily
    answer({"results": []})
    health = Health(failed=FAILS_TO_PAUSE, last_error=f"Exception: Error {code}: x", probe_at=0)
    assert health.needs_a_person and not await health.recovered("k")
    assert calls == []


async def test_an_outage_is_probed_at_5_then_15_minutes_then_hourly(clock, tavily):
    answer, calls = tavily
    answer({"error": Exception("Error 503: down")})
    health = Health()
    for _ in range(FAILS_TO_PAUSE):
        health.record("Exception: Error 503: down")
    assert not await health.recovered("k") and calls == []  # not due yet
    for wait in RETRY_AFTER + (RETRY_AFTER[-1],):
        clock[0] += wait
        assert not await health.recovered("k")
    assert len(calls) == 4 and health.probe_at == clock[0] + RETRY_AFTER[-1]


async def test_a_probe_that_answers_resumes(clock, tavily):
    answer, _ = tavily
    answer({"results": []})
    health = Health(failed=FAILS_TO_PAUSE, last_error="Exception: Error 503: down", probe_at=clock[0])
    assert await health.recovered("k") and not health.down


async def test_a_probe_that_raises_keeps_the_pause(clock, tavily):
    answer, _ = tavily
    answer(TimeoutError("slow"))
    health = Health(failed=FAILS_TO_PAUSE, last_error="Exception: Error 503: down", probe_at=clock[0])
    assert not await health.recovered("k") and health.last_error == "TimeoutError: slow"


def test_only_the_status_marks_a_credit_or_key_failure():
    health = Health(failed=FAILS_TO_PAUSE, last_error="ConnectError: port 433 refused")
    assert health.down and not health.needs_a_person


def test_a_rate_limit_counts_but_a_bad_query_does_not():
    health = Health()
    health.record("Exception: Error 400: bad")
    assert health.failed == 0
    health.record("Exception: Error 429: slow down")
    assert health.failed == 1


async def test_a_hung_probe_times_out_and_keeps_the_pause(monkeypatch):  # no clock: the loop reads it too
    class Search:
        def __init__(self, **kw):
            pass

        async def ainvoke(self, payload):
            await asyncio.sleep(60)

    monkeypatch.setattr(search_health, "TavilySearch", Search)
    monkeypatch.setattr(search_health, "PROBE_TIMEOUT", 0.01)
    health = Health(failed=FAILS_TO_PAUSE, last_error="Exception: Error 503: down")
    assert not await health.recovered("k") and health.last_error.startswith("TimeoutError")
