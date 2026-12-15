"""OCR of scanned PDF pages: the settings, the file-to-snapshot map, and transcribing."""

from __future__ import annotations

import base64
import json
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage

from app.core.config import Settings
from app.ingest.reading import ocr
from app.ingest.reading.fingerprint import bytes_hash

ALL_COMPAT = {"model": "compat:m", "research_model": "compat:m", "utility_model": "compat:m",
              "sql_audit_model": "off", "research_judge_model": "off", "identity_model": "off",
              "compat_base_url": "http://x", "compat_api_key": "k"}


@pytest.mark.parametrize("value,expected", [("", "anthropic:claude-sonnet-5-5"), ("off", ""),
                                            ("anthropic:claude-haiku-5-5", "anthropic:claude-haiku-5-5")])
def test_ocr_model_follows_the_research_tier(value, expected):
    assert Settings(ocr_model=value, _env_file=None).ocr_model == expected


def test_a_compat_research_tier_turns_ocr_off():
    assert Settings(**ALL_COMPAT, _env_file=None).ocr_model == ""


def test_ocr_max_pages_defaults_to_30():
    assert Settings(ocr_max_pages="", _env_file=None).ocr_max_pages == 30


def test_the_snapshot_map_keeps_only_the_latest_files(monkeypatch):
    monkeypatch.setattr(ocr, "_SNAPSHOTS", {})
    for n in range(ocr.SNAPSHOTS_KEPT + 1):
        ocr.note_file(f"{n:064x}", n)
    assert len(ocr._SNAPSHOTS) == ocr.SNAPSHOTS_KEPT
    assert ocr.snapshot_for(f"{0:064x}") is None and ocr.snapshot_for(f"{ocr.SNAPSHOTS_KEPT:064x}") == ocr.SNAPSHOTS_KEPT


def test_note_file_maps_bytes_to_a_snapshot():
    ocr.note_file("ab" * 32, 7)
    assert ocr.snapshot_for("ab" * 32) == 7 and ocr.snapshot_for("cd" * 32) is None


async def test_kept_pages_never_raises(monkeypatch):
    def broken():
        raise RuntimeError("no pool")
    monkeypatch.setattr(ocr, "get_pool", broken)
    assert await ocr.kept_pages("ab" * 32) == {}
    await ocr.keep_page(1, "ab" * 32, 2, {"text": "x"})


class FakeModel:
    """Answers each page from a list of (text, stop_reason), or raises when the text is an exception."""

    def __init__(self, replies):
        self.replies, self.calls, self.messages = list(replies), 0, []

    def bind(self, **kwargs):
        return self

    async def ainvoke(self, messages, *args, **kwargs):
        self.calls += 1
        self.messages.append(messages)
        text, stop = self.replies.pop(0)
        if isinstance(text, Exception):
            raise text
        meta = stop if isinstance(stop, dict) else {"stop_reason": stop}
        return AIMessage(content=text, response_metadata=meta,
                         usage_metadata={"input_tokens": 900, "output_tokens": 12, "total_tokens": 912})


@pytest.fixture
def scan(monkeypatch, tmp_path):
    """A one-file setup: path, the fake model to fill, kept pages, and what keep_page saved."""
    path = tmp_path / "scan.pdf"
    path.write_bytes(b"%PDF fake")
    state = SimpleNamespace(path=path, model=FakeModel([]), kept={}, saved=[], max_pages=30)
    monkeypatch.setattr(ocr, "get_settings", lambda: SimpleNamespace(ocr_model="anthropic:m",
                                                                     ocr_max_pages=state.max_pages))
    monkeypatch.setattr(ocr, "resolve_model", lambda spec: state.model)
    monkeypatch.setattr(ocr.extract, "render_pages", lambda p, pages: {n: b"jpg" for n in pages})

    async def kept(sha):
        return dict(state.kept)

    async def keep(sid, sha, page, record):
        state.saved.append((sid, sha, page, record))
    monkeypatch.setattr(ocr, "kept_pages", kept)
    monkeypatch.setattr(ocr, "keep_page", keep)
    ocr.note_file(bytes_hash(path.read_bytes()), 11)
    return state


async def test_a_kept_page_is_not_transcribed_again(scan):
    scan.kept = {4: "old"}
    assert await ocr.read_scanned(scan.path, [4]) == {4: ocr.Page("old", None)} and scan.model.calls == 0


async def test_a_new_page_is_kept_with_its_model_and_tokens(scan):
    scan.model.replies = [("page five", "end_turn")]
    assert (await ocr.read_scanned(scan.path, [5]))[5] == ocr.Page("page five", None)
    sid, _, page, record = scan.saved[0]
    assert (sid, page) == (11, 5) and record["prompt"] == "v1" and record["tokens_out"] == 12
    assert record["model"] == "anthropic:m" and record["check"] is None and record["text"] == "page five"


async def test_an_empty_answer_is_retried_once_then_an_error(scan):
    scan.model.replies = [("", "end_turn"), ("  ", "end_turn")]
    page = (await ocr.read_scanned(scan.path, [2]))[2]
    assert page.text is None and page.why and scan.model.calls == 2 and scan.saved == []


async def test_a_truncated_answer_is_an_error_not_retried(scan):
    scan.model.replies = [("half a pa", "max_tokens"), ("full page", "end_turn")]
    page = (await ocr.read_scanned(scan.path, [2]))[2]
    assert page.text is None and "cut short" in page.why and scan.model.calls == 1 and scan.saved == []


@pytest.mark.parametrize("meta", [{"finish_reason": "length"}, {"finish_reason": "MAX_TOKENS"}])
async def test_another_providers_token_limit_is_cut_short_too(scan, meta):
    scan.model.replies = [("half a pa", meta)]
    page = (await ocr.read_scanned(scan.path, [2]))[2]
    assert page.text is None and "cut short" in page.why and scan.saved == []


@pytest.mark.parametrize("meta", [{"finish_reason": "stop"}, {"finish_reason": "STOP"}])
async def test_another_providers_normal_stop_is_kept(scan, meta):
    scan.model.replies = [("page two", meta)]
    assert (await ocr.read_scanned(scan.path, [2]))[2].text == "page two"


async def test_a_model_that_will_not_load_fails_its_pages_and_gives_them_back(scan, monkeypatch):
    def bad(spec):
        raise ValueError("Invalid model spec")
    monkeypatch.setattr(ocr, "resolve_model", bad)
    scan.max_pages = 2
    with ocr.budget():
        out = await ocr.read_scanned(scan.path, [1, 2])
        assert out[1].text is None and "Invalid model spec" in out[1].why
        assert ocr._left()[0] == 2


async def test_pages_render_a_few_at_a_time_and_a_bad_batch_fails_only_its_pages(scan, monkeypatch):
    batches = []

    def render(p, pages):
        batches.append(list(pages))
        if 1 in pages:
            raise ValueError("too slow")
        return {n: b"jpg" for n in pages}
    monkeypatch.setattr(ocr.extract, "render_pages", render)
    scan.model.replies = [(f"p{n}", "end_turn") for n in range(6, 13)]
    with ocr.budget():
        out = await ocr.read_scanned(scan.path, list(range(1, 13)))
        assert max(len(b) for b in batches) <= ocr.AT_ONCE
        assert out[1].text is None and out[12].text == "p12"
        assert ocr._left()[0] == 30 - 7  # the five unrendered pages are given back


async def test_a_render_that_times_out_stops_the_rest_of_the_file(scan, monkeypatch):
    batches = []

    def render(p, pages):
        batches.append(list(pages))
        raise ocr.extract.PdfTooSlow("reading the PDF took over 60 seconds")
    monkeypatch.setattr(ocr.extract, "render_pages", render)
    with ocr.budget():
        out = await ocr.read_scanned(scan.path, list(range(1, 13)))
        assert len(batches) == 1 and all(p.why.startswith(ocr.SLOW) for p in out.values())
        assert ocr._left()[0] == 30 and scan.model.calls == 0


async def test_a_raising_model_fails_only_its_page(scan):
    scan.model.replies = [(RuntimeError("overloaded"), None), ("page four", "end_turn")]
    out = await ocr.read_scanned(scan.path, [3, 4])
    assert out[3].text is None and "overloaded" in out[3].why and out[4].text == "page four"


async def test_a_page_that_will_not_render_is_an_error_not_a_raise(scan, monkeypatch):
    def broken(p, pages):
        raise ValueError("damaged")
    monkeypatch.setattr(ocr.extract, "render_pages", broken)
    out = await ocr.read_scanned(scan.path, [1])
    assert out[1].text is None and "damaged" in out[1].why and scan.model.calls == 0


async def test_a_failed_render_gives_its_pages_back_to_the_budget(scan, monkeypatch):
    def broken(p, pages):
        raise ValueError("too slow")
    scan.max_pages = 2
    scan.model.replies = [("one", "end_turn"), ("two", "end_turn")]
    with ocr.budget():
        monkeypatch.setattr(ocr.extract, "render_pages", broken)
        await ocr.read_scanned(scan.path, [1, 2])
        monkeypatch.undo()
        assert await ocr.fits(scan.path, [1, 2])


async def test_the_budget_counts_new_pages_only(scan):
    scan.max_pages, scan.kept = 2, {1: "kept"}
    scan.model.replies = [("two", "end_turn"), ("three", "end_turn")]
    with ocr.budget():
        out = await ocr.read_scanned(scan.path, [1, 2, 3, 4])
        assert out[4] == ocr.Page(None, "limit") and scan.model.calls == 2
        assert (await ocr.read_scanned(scan.path, [5]))[5] == ocr.Page(None, "limit")


async def test_without_a_budget_the_cap_applies_to_the_one_call(scan):
    scan.max_pages = 1
    scan.model.replies = [("one", "end_turn"), ("two", "end_turn")]
    assert (await ocr.read_scanned(scan.path, [1, 2]))[2] == ocr.Page(None, "limit")
    assert (await ocr.read_scanned(scan.path, [2]))[2].text == "two"


async def test_without_a_snapshot_the_page_is_read_but_not_kept(scan, tmp_path):
    other = tmp_path / "other.pdf"
    other.write_bytes(b"%PDF unarchived")
    scan.model.replies = [("text", "end_turn")]
    assert (await ocr.read_scanned(other, [1]))[1].text == "text" and scan.saved == []


async def test_the_image_reaches_the_model_as_a_jpeg(scan):
    scan.model.replies = [("x", "end_turn")]
    await ocr.read_scanned(scan.path, [1])
    content = scan.model.messages[0][0].content
    assert "data:image/jpeg;base64," + base64.b64encode(b"jpg").decode() in json.dumps(content)
    assert "Indian grouping" in json.dumps(content)


def test_enabled_follows_the_setting(monkeypatch):
    monkeypatch.setattr(ocr, "get_settings", lambda: SimpleNamespace(ocr_model=""))
    assert not ocr.enabled()
