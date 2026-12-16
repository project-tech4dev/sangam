"""Text from PDF, Word, Excel, PowerPoint and text files, for an upload's content_md and every reader.

Pure: file in, text out."""

from __future__ import annotations

import io
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path

SHEET_ROWS = 200  # an upload's text keeps this many rows a sheet; the vault reader pages the rest
PDF_TEXT_CHARS = 12_000
SCANNED_CHARS = 30  # a page with less text than this is read as a scan
# A page with a typed heading over an image of its content is a scan too: little text, and an image covering half of it.
LIGHT_CHARS = 200
IMAGE_SHARE = 0.5
PDF_SECONDS = 60  # one PDF's text, all pages; a file that hangs the reader is given up, not waited on
_PDF_CHILD = Path(__file__).with_name("pdf_pages.py")
LINE_MAX = 2_000  # a text file's line longer than this is split, so one minified line cannot fill a read
PART_MAX_BYTES = 20 * 1024 * 1024  # one slide's XML, unpacked; a zip can claim far more than it holds

_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def docx_paragraphs(data: bytes) -> list[str]:
    """Each paragraph, and each table row as `a | b | c`, in document order; empty ones dropped."""
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(io.BytesIO(data))
    out: list[str] = []
    for block in doc.element.body.iterchildren():
        tag = block.tag.rsplit("}", 1)[-1]
        if tag == "p":
            text = Paragraph(block, doc).text.strip()
            if text:
                out.append(text)
        elif tag == "tbl":
            for row in Table(block, doc).rows:
                # A merged cell repeats across the row as the same element; keep it once.
                cells = list({id(c._tc): c.text.strip() for c in row.cells}.values())
                if any(cells):
                    out.append(" | ".join(cells))
    return out


def docx_range(data: bytes, start: int = 1, end: int | None = None) -> tuple[str, int]:
    """(paragraphs start..end, each led by [para N]; how many the file has), so a Word file pages like a PDF."""
    paras = docx_paragraphs(data)
    last = min(end or len(paras), len(paras))
    return "\n".join(f"[para {n}] {paras[n - 1]}" for n in range(max(start, 1), last + 1)), len(paras)


def pptx_slides(data: bytes) -> list[str]:
    """Each slide's text in presentation order, a table row as `a | b | c`; an empty slide keeps its place as ""."""
    from lxml import etree

    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        def part(name: str):
            if z.getinfo(name).file_size > PART_MAX_BYTES:
                raise ValueError(f"{name} unpacks to more than {PART_MAX_BYTES} bytes")
            return etree.fromstring(z.read(name), parser)

        links = part("ppt/_rels/presentation.xml.rels").iter(f"{_REL}Relationship")
        rels = {r.get("Id"): r.get("Target") for r in links}
        slides = []
        for sld in part("ppt/presentation.xml").iter(f"{_P}sldId"):
            target = rels.get(sld.get(f"{_R}id"))
            if target:
                absolute = target.startswith("/")
                name = target.lstrip("/") if absolute else posixpath.normpath(posixpath.join("ppt", target))
                slides.append(_slide_text(part(name)))
    return slides


def _slide_text(root) -> str:
    def text(el) -> str:
        return "".join(t.text or "" for t in el.iter(f"{_A}t")).strip()

    lines = []
    for el in root.iter(f"{_A}tbl", f"{_A}p"):
        if el.tag == f"{_A}tbl":
            for row in el.iter(f"{_A}tr"):
                cells = [text(c) for c in row.iter(f"{_A}tc")]
                if any(cells):
                    lines.append(" | ".join(cells))
        elif not any(a.tag == f"{_A}tbl" for a in el.iterancestors()) and (line := text(el)):
            lines.append(line)
    return "\n".join(lines)


def text_lines(data: bytes) -> list[str]:
    """A markdown or text file's lines, a very long one split at a space, so every line fits one read."""
    lines: list[str] = []
    for raw in data.decode("utf-8", errors="replace").splitlines():
        line = raw.rstrip()
        while len(line) > LINE_MAX:
            cut = line.rfind(" ", 0, LINE_MAX)
            cut = cut if cut > 0 else LINE_MAX
            lines.append(line[:cut])
            line = line[cut:].lstrip()
        lines.append(line)
    return lines


def text_range(data: bytes, start: int = 1, end: int | None = None) -> tuple[str, int]:
    """(lines start..end, each led by [line N], blank ones skipped; how many the file has), paged like a PDF."""
    lines = text_lines(data)
    last = min(end or len(lines), len(lines))
    return "\n".join(f"[line {n}] {lines[n - 1]}" for n in range(max(start, 1), last + 1)
                     if lines[n - 1].strip()), len(lines)


def xlsx_markdown(data: bytes) -> str:
    """Every sheet as a heading and its first rows, cells joined by `|`."""
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    lines: list[str] = []
    try:
        for ws in wb.worksheets:
            lines.append(f"## {ws.title}")
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                if i >= SHEET_ROWS:
                    lines.append(f"… first {SHEET_ROWS} rows only")
                    break
                cells = ["" if v is None else str(v).strip() for v in row]
                if any(cells):
                    lines.append(" | ".join(cells))
    finally:
        wb.close()
    return "\n".join(lines)


def _normalize_line(line: str) -> str:
    # Design-heavy PDFs often store text letter-spaced ("A N N U A L  R E P O R T").
    # Detect lines that are mostly single-character tokens and collapse them:
    # runs of 2+ spaces separate words, single spaces separate letters.
    tokens = line.split(" ")
    if len(tokens) > 4 and sum(len(t) == 1 for t in tokens) / len(tokens) > 0.6:
        words = re.split(r"\s{2,}", line.strip())
        return " ".join(word.replace(" ", "") for word in words)
    return line


def snippet(text: str, terms: list[str], width: int = 80) -> str | None:
    """The text around the first term found, on one line; None when no term is there."""
    flat = " ".join(text.split())
    low = flat.lower()
    at = min((i for i in (low.find(t) for t in terms) if i >= 0), default=-1)
    if at < 0:
        return None
    start, end = max(at - width, 0), at + width * 2
    return ("…" if start else "") + flat[start:end].strip() + ("…" if end < len(flat) else "")


class PdfTooSlow(Exception):
    """The PDF's text took longer than PDF_SECONDS to read."""


_TIMED_OUT: set[tuple] = set()  # a file version and range that hit PDF_SECONDS, so a repeat fails at once


def _child(*args: str) -> bytes:
    """The child's stdout; PdfTooSlow past PDF_SECONDS, ValueError with its last stderr line when it fails."""
    try:
        # -P keeps the script's folder (app/core, with its logging.py) off sys.path; PYTHONPATH carries ours,
        # since a host such as Vercel adds packages to sys.path at run time rather than to the interpreter.
        paths = [os.environ.get("PYTHONPATH", ""), *sys.path]
        env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in paths if p)}
        done = subprocess.run([sys.executable, "-P", str(_PDF_CHILD), *args],
                              capture_output=True, timeout=PDF_SECONDS, check=False, env=env)
    except subprocess.TimeoutExpired:
        raise PdfTooSlow(f"reading the PDF took over {PDF_SECONDS} seconds") from None
    if done.returncode:
        lines = done.stderr.decode(errors="replace").strip().splitlines()
        raise ValueError(lines[-1] if lines else "the PDF could not be read")
    return done.stdout


def _read_pages(path: str, first: int = 1, last: int = sys.maxsize, budget: int = 0) -> tuple[int, list[str]]:
    """(page count, raw text of pages first..last), stopping once the text passes budget characters (0: no limit)."""
    stat = os.stat(path)
    key = (path, stat.st_mtime_ns, stat.st_size, first, last, budget)
    if key in _TIMED_OUT:
        raise PdfTooSlow(f"reading the PDF took over {PDF_SECONDS} seconds")
    try:
        out = json.loads(_child(path, str(first), str(last), str(budget)))
    except PdfTooSlow:
        _TIMED_OUT.add(key)
        raise
    return out["total"], out["pages"]


def first_pages(data: bytes, keep: int) -> bytes | None:
    """The PDF cut to its first `keep` pages, or None when it has no more than that."""
    with tempfile.NamedTemporaryFile(suffix=".pdf") as handle:
        handle.write(data)
        handle.flush()
        return _child("--keep", str(keep), handle.name) or None


def pdf_page_count(path: Path) -> int:
    """Opens the file but reads no page's text."""
    return _read_pages(str(path), 1, 0)[0]


def _clean(texts: list[str]) -> tuple[str, ...]:
    # PDFium writes a line-end hyphen as U+FFFE; put back the hyphen and the break that quotes and fingerprints expect.
    pages = (t.replace("\r\n", "\n").replace("\r", "\n").replace("\ufffe\n", "\ufffe").replace("\ufffe", "-\n").strip()
             for t in texts)
    return tuple("\n".join(_normalize_line(l) for l in t.splitlines()) for t in pages)


@lru_cache(maxsize=4)
def _pdf_pages(path: str, mtime_ns: int, size: int) -> tuple[str, ...]:
    """Every page's text, kept per file version, so a second find in the same report extracts nothing again."""
    return _clean(_read_pages(path)[1])


def find_in_pdf(source: Path, terms: list[str]) -> tuple[list[tuple[int, str]], int, int]:
    """(page, snippet) for each page naming any term, the page count, and how many pages had no text to search."""
    stat = source.stat()
    pages = _pdf_pages(str(source), stat.st_mtime_ns, stat.st_size)
    hits = [(n, s) for n, t in enumerate(pages, 1) if t and (s := snippet(t, terms)) is not None]
    return hits, len(pages), sum(1 for t in pages if not t)


def scanned_pages(source: Path) -> list[int]:
    """Pages with no text: a whole-file search's count, where captioned photo pages must not pass as scans."""
    stat = source.stat()
    pages = _pdf_pages(str(source), stat.st_mtime_ns, stat.st_size)
    return [n for n, t in enumerate(pages, 1) if len("".join(t.split())) < SCANNED_CHARS]


def scanned_of(source: Path, pages: list[tuple[int, str]]) -> list[int]:
    """The pages of a read to transcribe: almost no text, or a little text over an image that covers half the page."""
    chars = {n: len("".join(t.split())) for n, t in pages}
    light = [n for n, k in chars.items() if SCANNED_CHARS <= k < LIGHT_CHARS]
    shares = {int(k): v for k, v in json.loads(_child("--covered", str(source), *map(str, light))).items()} if light else {}
    return [n for n, k in chars.items() if k < SCANNED_CHARS or shares.get(n, 0.0) >= IMAGE_SHARE]


def find_in_docx(data: bytes, terms: list[str]) -> tuple[list[tuple[int, str]], int]:
    """(paragraph, snippet) for each paragraph naming any term, and the paragraph count."""
    paras = docx_paragraphs(data)
    return [(n, s) for n, p in enumerate(paras, 1) if (s := snippet(p, terms)) is not None], len(paras)


def pdf_page_texts(source: Path, first: int = 1, last: int | None = None,
                   max_chars: int | None = PDF_TEXT_CHARS * 2) -> tuple[int, list[str]]:
    """(page count, cleaned text of each page first..last, "" for a page with none); max_chars=None reads every page."""
    # The child stops at twice the cap, which cleaning seldom halves; text that cleans down to less ends short.
    total, texts = _read_pages(str(source), max(first, 1), last or sys.maxsize, 2 * max_chars if max_chars else 0)
    return total, list(_clean(texts))


def render_pages(source: Path, pages: list[int]) -> dict[int, bytes]:
    """A greyscale JPEG of each 1-indexed page, for a model to read."""
    with tempfile.TemporaryDirectory() as outdir:
        _child("--render", outdir, str(source), *(str(n) for n in pages))
        return {n: (Path(outdir) / f"{n}.jpg").read_bytes() for n in pages}


def pdf_bookmarks(source: Path) -> list[tuple[int, int, str]]:
    """(level, 1-indexed page, title) for each outline entry that points at a page."""
    return [(level, page, title) for level, page, title in json.loads(_child("--toc", str(source)))]


def extract_pdf_text(source: Path, start_page: int = 1, end_page: int | None = None,
                     max_chars: int | None = PDF_TEXT_CHARS * 2) -> tuple[str, int]:
    """Return (extracted_text, total_pages) for a PDF file. Text may be empty
    if the PDF has no embedded text layer (scanned/image-only documents); max_chars=None reads every page."""
    start = max(start_page, 1)
    total, texts = pdf_page_texts(source, start, end_page, max_chars)
    parts: list[str] = []
    for number, page in enumerate(texts, start):
        if page:
            parts.append(f"--- page {number} ---\n{page}")
        if max_chars is not None and sum(len(p) for p in parts) > max_chars:
            break
    return "\n\n".join(parts), total
