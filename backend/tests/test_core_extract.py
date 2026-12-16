"""The PDF reader in core/extract.py: a fake page list for the paging rules, real PDFs for pdfium."""

from __future__ import annotations

import io
import json
import subprocess
import sys

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
import pytest
from PIL import Image

from app.core import extract
from tests.pdfs import pdf as _pdf


@pytest.mark.parametrize("line, expected", [
    ("A N N U A L  R E P O R T", "ANNUAL REPORT"),
    ("an ordinary line of text", "an ordinary line of text"),
])
def test_letter_spaced_lines_are_collapsed(line, expected):
    assert extract._normalize_line(line) == expected


def _fake_reader(monkeypatch, tmp_path, pages, asked=None):
    def read(path, first=1, last=sys.maxsize, budget=0):
        if asked is not None:
            asked.append((first, last))
        return len(pages), [t or "" for t in pages[first - 1:last]]
    monkeypatch.setattr(extract, "_read_pages", read)
    extract._pdf_pages.cache_clear()
    (path := tmp_path / "x.pdf").write_bytes(b"%PDF-")
    return path


def test_extract_reads_the_range_and_normalises(monkeypatch, tmp_path):
    path = _fake_reader(monkeypatch, tmp_path, ["one", None, "H E L L O  T H E R E", "four"])
    text, total = extract.extract_pdf_text(path, 0, 3)
    assert total == 4
    assert text == "--- page 1 ---\none\n\n--- page 3 ---\nHELLO THERE"


def test_extract_stops_early_on_a_long_document(monkeypatch, tmp_path):
    path = _fake_reader(monkeypatch, tmp_path, ["x" * (extract.PDF_TEXT_CHARS * 3), "never read"])
    text, _ = extract.extract_pdf_text(path)
    assert "never read" not in text


def test_extract_without_a_cap_reads_every_page(monkeypatch, tmp_path):
    path = _fake_reader(monkeypatch, tmp_path, ["x" * (extract.PDF_TEXT_CHARS * 3), "the last page"])
    text, _ = extract.extract_pdf_text(path, max_chars=None)
    assert "the last page" in text


def test_a_real_pdf_is_read_by_pdfium(tmp_path):
    path = tmp_path / "r.pdf"
    path.write_bytes(_pdf(["Annual report 2026", "", "Grants in Assam"], "D:20260101000000Z"))
    text, total = extract.extract_pdf_text(path)
    assert total == 3
    assert text == "--- page 1 ---\nAnnual report 2026\n\n--- page 3 ---\nGrants in Assam"
    assert extract.pdf_page_count(path) == 3


def test_find_reads_a_real_pdf(tmp_path):
    path = tmp_path / "f.pdf"
    path.write_bytes(_pdf(["nothing here", "", "CSR obligation met"], "D:20260101000000Z"))
    assert extract.find_in_pdf(path, ["csr obligation"]) == ([(3, "CSR obligation met")], 3, 1)


def test_windows_line_ends_are_made_plain(monkeypatch, tmp_path):
    path = _fake_reader(monkeypatch, tmp_path, ["one\r\ntwo"])
    assert extract.extract_pdf_text(path)[0] == "--- page 1 ---\none\ntwo"


def test_a_pdf_that_takes_too_long_is_given_up(monkeypatch, tmp_path):
    path = tmp_path / "slow.pdf"
    path.write_bytes(_pdf("Annual report 2026", "D:20260101000000Z"))
    monkeypatch.setattr(extract, "PDF_SECONDS", 0.001)
    extract._pdf_pages.cache_clear()
    with pytest.raises(extract.PdfTooSlow, match="took over"):
        extract.extract_pdf_text(path)


def test_a_damaged_pdf_raises(tmp_path):
    path = tmp_path / "bad.pdf"
    path.write_bytes(b"%PDF-1.4 not really")
    with pytest.raises(ValueError):
        extract.extract_pdf_text(path)


def test_text_running_past_the_page_edge_is_kept(tmp_path):
    path = tmp_path / "wide.pdf"
    path.write_bytes(_pdf("grants in Assam " * 30 + "LASTWORD", "D:20260101000000Z"))
    assert extract.extract_pdf_text(path)[0].endswith("LASTWORD")


def test_a_page_range_reads_only_those_pages(monkeypatch, tmp_path):
    asked: list = []
    path = _fake_reader(monkeypatch, tmp_path, [f"page {n}" for n in range(1, 1501)], asked)
    text, total = extract.extract_pdf_text(path, 10, 12)
    assert total == 1500 and asked == [(10, 12)]
    assert text == "--- page 10 ---\npage 10\n\n--- page 11 ---\npage 11\n\n--- page 12 ---\npage 12"
    assert extract._pdf_pages.cache_info().currsize == 0


def test_the_child_reads_a_range_and_stops_past_its_budget(tmp_path):
    path = tmp_path / "r.pdf"
    path.write_bytes(_pdf(["first page", "second page", "third page"], "D:20260101000000Z"))
    total, pages = extract._read_pages(str(path), 2, 3)
    assert total == 3 and [p.strip() for p in pages] == ["second page", "third page"]
    assert len(extract._read_pages(str(path), 1, sys.maxsize, 5)[1]) == 1


def test_a_pdf_that_timed_out_fails_fast_the_second_time(monkeypatch, tmp_path):
    path = tmp_path / "slow.pdf"
    path.write_bytes(_pdf("Annual report 2026", "D:20260101000000Z"))
    monkeypatch.setattr(extract, "PDF_SECONDS", 0.001)
    with pytest.raises(extract.PdfTooSlow):
        extract.extract_pdf_text(path)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("a timed-out read must not run again"))
    with pytest.raises(extract.PdfTooSlow):
        extract.extract_pdf_text(path)


def test_the_child_keeps_pythonpath(monkeypatch, tmp_path):
    (fake := tmp_path / "site" / "pypdfium2").mkdir(parents=True)
    (fake / "__init__.py").write_text("raise ImportError('read from PYTHONPATH')")
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "site"))
    path = tmp_path / "p.pdf"
    path.write_bytes(_pdf("Annual report 2026", "D:20260101000000Z"))
    with pytest.raises(ValueError, match="read from PYTHONPATH"):
        extract.pdf_page_count(path)


def test_the_child_sees_the_parents_import_path(monkeypatch, tmp_path):
    # Vercel adds packages to sys.path at run time; the child must find them there too.
    (fake := tmp_path / "site" / "pypdfium2").mkdir(parents=True)
    (fake / "__init__.py").write_text("raise ImportError('read from the parent sys.path')")
    monkeypatch.delenv("PYTHONPATH", raising=False)
    monkeypatch.syspath_prepend(str(tmp_path / "site"))
    path = tmp_path / "p.pdf"
    path.write_bytes(_pdf("Annual report 2026", "D:20260101000000Z"))
    with pytest.raises(ValueError, match="read from the parent sys.path"):
        extract.pdf_page_count(path)


def test_first_pages_keeps_only_the_first_n():
    cut = extract.first_pages(_pdf(["one", "two", "three"]), 2)
    assert cut is not None and cut.startswith(b"%PDF")
    assert [p for p in _pages_of(cut)] == ["one", "two"]


def test_first_pages_is_none_when_nothing_needs_cutting():
    assert extract.first_pages(_pdf(["one", "two"]), 2) is None


def test_a_slow_cut_is_too_slow(monkeypatch):
    def hang(*a, **kw):
        raise subprocess.TimeoutExpired(a[0], extract.PDF_SECONDS)

    monkeypatch.setattr(extract.subprocess, "run", hang)
    with pytest.raises(extract.PdfTooSlow):
        extract.first_pages(_pdf("one"), 1)


def test_a_damaged_pdf_cannot_be_cut():
    with pytest.raises(ValueError):
        extract.first_pages(b"%PDF-1.4 not really", 1)


def _pages_of(data: bytes) -> list[str]:
    doc = pdfium.PdfDocument(data)
    return [doc[i].get_textpage().get_text_range() for i in range(len(doc))]


def test_a_word_hyphenated_across_a_line_keeps_its_hyphen():
    # PDFium marks a line-end hyphen with U+FFFE; quotes and fingerprints expect the hyphen and the break.
    assert extract._clean(["multi\ufffeyear grants", "Inter\ufffe\r\nnational"]) == (
        "multi-\nyear grants", "Inter-\nnational")


def test_pdf_page_texts_keeps_an_empty_page_in_its_place(tmp_path):
    path = tmp_path / "a.pdf"
    path.write_bytes(_pdf(["first", None, "third"]))
    total, texts = extract.pdf_page_texts(path)
    assert total == 3 and texts[1] == "" and "third" in texts[2]


def test_render_pages_returns_a_greyscale_jpeg_per_page(tmp_path):
    path = tmp_path / "a.pdf"
    path.write_bytes(_pdf([None, None]))
    images = extract.render_pages(path, [2])
    assert list(images) == [2] and images[2][:3] == b"\xff\xd8\xff"
    assert Image.open(io.BytesIO(images[2])).mode == "L"


def test_render_caps_the_long_side(tmp_path):
    path = tmp_path / "big.pdf"
    path.write_bytes(_pdf(None, size=(8500, 600)))
    assert max(Image.open(io.BytesIO(extract.render_pages(path, [1])[1])).size) <= 2000


def test_pdf_bookmarks_is_empty_without_an_outline(tmp_path):
    path = tmp_path / "a.pdf"
    path.write_bytes(_pdf("x"))
    assert extract.pdf_bookmarks(path) == []


def test_pdf_bookmarks_reads_a_real_outline(tmp_path):
    path = tmp_path / "a.pdf"
    path.write_bytes(_pdf(["a", "b", "c"], outline=[("Contents", 1), ("Annexure II", 3)]))
    assert extract.pdf_bookmarks(path) == [(0, 1, "Contents"), (0, 3, "Annexure II")]


def test_pdf_bookmarks_reads_level_page_and_title(tmp_path, monkeypatch):
    monkeypatch.setattr(extract, "_child", lambda *a: b'[[0, 3, "Contents"], [1, 12, "Annexure II"]]')
    assert extract.pdf_bookmarks(tmp_path / "a.pdf") == [(0, 3, "Contents"), (1, 12, "Annexure II")]


def _with_image(data: bytes, page: int, share: float) -> bytes:
    """The PDF with a grey image across `share` of one page's width, its full height."""
    doc = pdfium.PdfDocument(data)
    target = doc[page - 1]
    width, height = target.get_size()
    image, bitmap = pdfium.PdfImage.new(doc), pdfium.PdfBitmap.new_native(4, 4, pdfium_c.FPDFBitmap_BGRA)
    bitmap.fill_rect((128, 128, 128, 255), 0, 0, 4, 4)
    image.set_bitmap(bitmap)
    image.set_matrix(pdfium.PdfMatrix().scale(width * share, height))
    target.insert_obj(image)
    target.gen_content()
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def test_a_heading_over_an_image_of_the_page_is_read_as_a_scan(tmp_path):
    heading = "INCOME AND EXPENDITURE STATEMENT 2025"  # over SCANNED_CHARS, so text alone calls it a text page
    data = _with_image(_with_image(_pdf([heading, heading, "x" * 300, ""]), 1, 0.8), 2, 0.2)
    path = tmp_path / "report.pdf"
    path.write_bytes(data)
    texts = list(enumerate(extract.pdf_page_texts(path)[1], 1))
    assert extract.scanned_of(path, texts) == [1, 4]  # page 2's image is small, page 3 is text, page 4 is blank
    assert extract.scanned_pages(path) == [4]  # a whole-file count stays text-only: a captioned photo is no scan


def test_the_child_measures_the_page_its_largest_top_level_image_covers(tmp_path, capsys):
    from app.core import pdf_pages
    path = tmp_path / "report.pdf"
    path.write_bytes(_with_image(_pdf(["INCOME AND EXPENDITURE STATEMENT 2025", "x" * 300]), 1, 0.8))
    pdf_pages.covered(str(path), [1, 2])
    assert json.loads(capsys.readouterr().out) == {"1": 0.8, "2": 0.0}
