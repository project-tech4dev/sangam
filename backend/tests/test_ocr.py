"""OCR of scanned PDF pages: the settings, the file-to-snapshot map, and transcribing."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.ingest.reading import ocr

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


def test_note_file_maps_bytes_to_a_snapshot():
    ocr.note_file("ab" * 32, 7)
    assert ocr.snapshot_for("ab" * 32) == 7 and ocr.snapshot_for("cd" * 32) is None


async def test_kept_pages_never_raises(monkeypatch):
    def broken():
        raise RuntimeError("no pool")
    monkeypatch.setattr(ocr, "get_pool", broken)
    assert await ocr.kept_pages("ab" * 32) == {}
    await ocr.keep_page(1, "ab" * 32, 2, {"text": "x"})
