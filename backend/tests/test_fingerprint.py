"""Fingerprints: the same page or report, spaced, encoded or re-exported differently, hashes the same."""

import hashlib
import zlib

import pytest

from app.core.extract import PDF_TEXT_CHARS
from app.ingest.reading.fetch import document_hash
from app.ingest.reading.fingerprint import bytes_hash, normalise, text_hash
from tests.pdfs import pdf as _pdf

ZERO_WIDTH, SOFT_HYPHEN, BOM, NBSP = chr(0x200B), chr(0x00AD), chr(0xFEFF), chr(0x00A0)
E_ACUTE, COMBINING_ACUTE = chr(0x00E9), chr(0x0301)


class TestNormalise:
    def test_spacing_does_not_matter(self):
        assert normalise("a  b\n") == normalise("a b") == "a b"

    def test_line_breaks_and_tabs_collapse(self):
        assert normalise("  a\n\n\tb \r\n c  ") == "a b c"

    def test_nfc_and_nfd_are_equal(self):
        assert normalise("Caf" + E_ACUTE) == normalise("Cafe" + COMBINING_ACUTE)

    def test_case_is_kept(self):
        assert normalise("A") != normalise("a")

    def test_invisible_characters_are_dropped(self):
        assert normalise(f"a{ZERO_WIDTH} b{SOFT_HYPHEN}c{BOM}") == "a bc"

    def test_a_non_breaking_space_is_a_space(self):
        assert normalise(f"a{NBSP}{NBSP}b") == "a b"

    def test_a_changed_word_still_differs(self):
        assert normalise("grants of 400 crore") != normalise("grants of 500 crore")


class TestTextHash:
    def test_two_spacings_hash_the_same(self):
        assert text_hash("Grants of 400 crore\n\n\nin Assam.") == text_hash("Grants of 400 crore in Assam.")

    def test_one_changed_word_hashes_differently(self):
        assert text_hash("Grants of 400 crore") != text_hash("Grants of 500 crore")

    def test_it_is_sha256_of_the_normalised_text(self):
        assert text_hash(" a  b ") == hashlib.sha256(b"a b").hexdigest()


class TestDocumentHash:
    def test_a_re_export_with_a_new_date_is_not_a_change(self, tmp_path):
        first, second = tmp_path / "a.pdf", tmp_path / "b.pdf"
        first.write_bytes(_pdf("Annual report 2026", "D:20260101000000Z"))
        second.write_bytes(_pdf("Annual report 2026", "D:20261118000000Z"))
        assert first.read_bytes() != second.read_bytes()
        assert document_hash(first) == document_hash(second)

    def test_changed_text_in_a_pdf_is_a_change(self, tmp_path):
        first, second = tmp_path / "a.pdf", tmp_path / "b.pdf"
        first.write_bytes(_pdf("Annual report 2026", "D:20260101000000Z"))
        second.write_bytes(_pdf("Annual report 2027", "D:20260101000000Z"))
        assert document_hash(first) != document_hash(second)

    def test_a_change_past_the_readers_cap_is_a_change(self, tmp_path):
        pages = [f"Page {n}: " + "grants to partners in Assam " * 40 for n in range(1, 41)]
        assert sum(len(p) for p in pages) > PDF_TEXT_CHARS * 2
        first, second = tmp_path / "a.pdf", tmp_path / "b.pdf"
        first.write_bytes(_pdf(pages, "D:20260101000000Z"))
        second.write_bytes(_pdf([*pages[:-1], "Page 40: total spend 500 crore"], "D:20260101000000Z"))
        assert document_hash(first) != document_hash(second)

    def test_a_pdf_over_the_page_cap_hashes_its_bytes_without_parsing(self, tmp_path, monkeypatch):
        monkeypatch.setattr("app.ingest.reading.fetch.MAX_HASHED_PAGES", 2)
        monkeypatch.setattr("app.ingest.reading.fetch.extract_pdf_text", lambda *a, **k: pytest.fail("parsed"))
        long = tmp_path / "long.pdf"
        long.write_bytes(_pdf(["one", "two", "three"], "D:20260101000000Z"))
        assert document_hash(long) == bytes_hash(long.read_bytes())

    def test_a_pdf_with_no_text_hashes_its_bytes(self, tmp_path):
        scan = tmp_path / "scan.pdf"
        scan.write_bytes(_pdf("", "D:20260101000000Z"))
        assert document_hash(scan) == bytes_hash(scan.read_bytes())

    def test_a_broken_pdf_hashes_its_bytes(self, tmp_path):
        broken = tmp_path / "broken.pdf"
        broken.write_bytes(b"not a pdf at all")
        assert document_hash(broken) == bytes_hash(b"not a pdf at all")

    @pytest.mark.parametrize("error", [KeyError("/Root"), ValueError("bad xref"), zlib.error("bad stream"),
                                       RecursionError("deep object tree")])
    def test_any_pdf_failure_hashes_its_bytes(self, tmp_path, monkeypatch, error):
        def explode(*_args, **_kwargs):
            raise error

        monkeypatch.setattr("app.ingest.reading.fetch.extract_pdf_text", explode)
        odd = tmp_path / "odd.pdf"
        odd.write_bytes(_pdf("Annual report 2026", "D:20260101000000Z"))
        assert document_hash(odd) == bytes_hash(odd.read_bytes())

    def test_a_pdf_saved_without_its_extension_is_hashed_by_its_text(self, tmp_path):
        first, second = tmp_path / "download", tmp_path / "download-again"
        first.write_bytes(_pdf("Annual report 2026", "D:20260101000000Z"))
        second.write_bytes(_pdf("Annual report 2026", "D:20261118000000Z"))
        assert document_hash(first) == document_hash(second)
        assert document_hash(first) != bytes_hash(first.read_bytes())

    def test_another_file_hashes_its_bytes(self, tmp_path):
        word = tmp_path / "report.docx"
        word.write_bytes(b"PK zipped")
        assert document_hash(word) == bytes_hash(b"PK zipped")
