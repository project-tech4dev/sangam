"""Step 11 of the change check: fetch today's version, and never mistake a failed fetch for a change."""

from __future__ import annotations

import asyncio
import threading
from datetime import date
from pathlib import Path

import httpx
import pytest

from app.core.extract import PdfTooSlow
from app.ingest.reading import fetch
from app.ingest.reading.fetch import Fetched
from app.ingest.reading.fingerprint import bytes_hash, text_hash
from app.ingest.refresh import compare, fetch_status
from app.ingest.refresh.baseline import Baseline
from app.ingest.refresh.discover import Lead
from app.ingest.refresh.fetch_status import DEAD, OK, UNVERIFIED, classify
from app.integrations import storage
from app.integrations.storage import safe_name
from tests.pdfs import pdf as _pdf

URL = "https://funder.example/about"
REAL_CLIENT = fetch._client


def source(url: str = URL, kind: str = "page") -> Baseline:
    return Baseline(url, 7, kind, "h" * 64, "k", 31, date(2026, 11, 14))


class TestClassify:
    @pytest.mark.parametrize("got, status", [
        (Fetched(URL, refused="REFUSED: robots.txt disallows it"), UNVERIFIED),
        (Fetched(URL, status=404), DEAD),
        (Fetched(URL, status=410), DEAD),
        (Fetched(URL, status=403), UNVERIFIED),
        (Fetched(URL, status=429), UNVERIFIED),
        (Fetched(URL, status=503), UNVERIFIED),
        (Fetched(URL, error="ReadTimeout: timed out"), UNVERIFIED),
        (Fetched(URL, status=200, too_large=True), UNVERIFIED),
        (Fetched(URL, final_url="https://funder.example/", status=200), DEAD),
        (Fetched(URL, final_url=URL, status=200, document="PDF"), UNVERIFIED),
        (Fetched(URL, final_url=URL, status=200), UNVERIFIED),
    ])
    def test_each_failure_has_its_status(self, got, status):
        assert classify(got, got.text).status == status

    def test_a_404_on_a_document_download_is_dead(self):
        got = Fetched(URL, status=404, error="HTTPStatusError: Client error '404 Not Found'")
        assert classify(got, "").status == DEAD

    def test_a_page_with_text_is_ok_and_keeps_it(self):
        today = classify(Fetched(URL, final_url=URL + "/", status=200, text="We fund schools."), "We fund schools.")
        assert (today.status, today.text) == (OK, "We fund schools.")

    def test_a_url_that_always_landed_on_the_home_page_is_not_dead_while_it_reads_the_same(self):
        got = Fetched(URL, final_url="https://funder.example/", status=200, text="Welcome")
        assert classify(got, "Welcome", text_hash("Welcome")).status == OK
        assert classify(got, "Welcome", text_hash("Something else")).status == DEAD

    def test_the_home_page_itself_is_not_a_soft_404(self):
        home = "https://funder.example/"
        assert classify(Fetched(home, final_url=home, status=200), "Welcome").status == OK

    def test_a_document_that_now_serves_a_web_page_is_unverified(self, tmp_path):
        got = Fetched(URL, final_url="https://funder.example/login", status=200,
                      content_type="text/html; charset=utf-8", path=tmp_path / "ar-2024.pdf")
        today = classify(got, "")
        assert (today.status, today.reason) == (UNVERIFIED, "now serves a web page, not a document")

    def test_a_full_disk_is_unverified_with_a_plain_reason(self):
        today = classify(Fetched(URL, refused="ERROR: ...", disk_full=True), "")
        assert (today.status, today.reason) == (UNVERIFIED, "Sangam's disk was full")

    def test_a_scanned_document_is_ok_by_its_file(self, tmp_path):
        got = Fetched(URL, final_url=URL, status=200, path=tmp_path / "scan.pdf")
        assert classify(got, "").status == OK


class TestFetchToday:
    async def test_a_lead_without_an_extension_that_serves_a_pdf_is_read_as_one(self, monkeypatch, tmp_path):
        async def fetch_page(url):
            return Fetched(url, final_url=url, status=200, document="PDF")

        async def download(url, filename, directory):
            (directory / "r.pdf").write_bytes(b"%PDF report")
            return Fetched(url, final_url=url, status=200, path=directory / "r.pdf")
        monkeypatch.setattr(fetch_status, "fetch_page", fetch_page)
        monkeypatch.setattr(fetch_status, "download", download)
        monkeypatch.setattr(fetch_status, "document_text", lambda path: "Annual report")
        lead = Lead("https://funder.example/download?id=42", "Annual report", "", "page")
        assert (await fetch_status.fetch_today(lead, tmp_path)).status == OK
        page = await fetch_status.fetch_today(source("https://funder.example/download?id=42"), tmp_path)
        assert page.status == UNVERIFIED  # a baseline page that now serves a PDF is still not compared as one

    async def test_a_discovered_lead_has_no_baseline_and_is_still_fetched(self, monkeypatch):
        async def fetch_page(url):
            return Fetched(url, final_url="https://funder.example/", status=200, text="Welcome")
        monkeypatch.setattr(fetch_status, "fetch_page", fetch_page)
        lead = Lead("https://funder.example/new-report", "New report", "", "page")
        assert (await fetch_status.fetch_today(lead, Path("."))).status == DEAD

    async def test_a_page_is_fetched_as_a_page(self, monkeypatch, tmp_path):
        async def page(url):
            return Fetched(url, final_url=url, status=200, text="Grants")
        monkeypatch.setattr(fetch_status, "fetch_page", page)
        assert (await fetch_status.fetch_today(source(), tmp_path)).text == "Grants"

    async def test_a_document_is_downloaded_into_scratch(self, monkeypatch, tmp_path):
        seen = []

        async def download(url, filename, directory):
            seen.append(directory)
            (directory / "ar.pdf").write_bytes(b"%PDF")
            return Fetched(url, final_url=url, status=200, path=directory / "ar.pdf")
        monkeypatch.setattr(fetch_status, "download", download)
        monkeypatch.setattr(fetch_status, "document_text", lambda path: "Annual report")
        today = await fetch_status.fetch_today(source(kind="document"), tmp_path)
        assert seen[0].parent == tmp_path and (today.status, today.text) == (OK, "Annual report")

    async def test_two_documents_with_the_same_name_keep_their_own_files(self, monkeypatch, tmp_path):
        async def download(url, filename, directory):
            (directory / "annual-report.pdf").write_bytes(url.encode())
            return Fetched(url, final_url=url, status=200, path=directory / "annual-report.pdf")
        monkeypatch.setattr(fetch_status, "download", download)
        monkeypatch.setattr(fetch_status, "document_text", lambda path: "")
        urls = ["https://funder.example/2023/annual-report.pdf", "https://funder.example/2024/annual-report.pdf"]
        today = [await fetch_status.fetch_today(source(u, "document"), tmp_path) for u in urls]
        assert [t.path.read_bytes() for t in today] == [u.encode() for u in urls]

    async def test_a_document_is_fingerprinted_by_the_tools_rule(self, monkeypatch, tmp_path):
        async def download(url, filename, directory):
            (directory / "ar.pdf").write_bytes(b"%PDF long report")
            return Fetched(url, final_url=url, status=200, path=directory / "ar.pdf")
        monkeypatch.setattr(fetch_status, "download", download)
        monkeypatch.setattr(fetch_status, "document_text", lambda path: "Annual report")
        monkeypatch.setattr(fetch_status, "document_hash", lambda path, text: f"tools:{text}")
        today = await fetch_status.fetch_today(source(kind="document"), tmp_path)
        assert today.fingerprint == "tools:Annual report"


    async def test_a_document_sent_home_is_fingerprinted_off_the_event_loop(self, monkeypatch, tmp_path):
        loop_thread = threading.get_ident()
        hashed_on = []

        async def download(url, filename, directory):
            (directory / "ar.pdf").write_bytes(b"%PDF")
            return Fetched(url, final_url="https://funder.example/", status=200, path=directory / "ar.pdf")
        monkeypatch.setattr(fetch_status, "download", download)
        monkeypatch.setattr(fetch_status, "document_text", lambda path: "Annual report")
        monkeypatch.setattr(fetch_status, "document_hash", lambda path, text: hashed_on.append(threading.get_ident()))
        await fetch_status.fetch_today(source(kind="document"), tmp_path)
        assert hashed_on and loop_thread not in hashed_on  # a PDF read can take PDF_SECONDS

    async def test_a_pdf_archived_as_pdf_but_fetched_without_a_suffix_is_unchanged(self, monkeypatch, tmp_path):
        pdf = _pdf("Annual report 2026")
        archived = tmp_path / "annual-report.pdf"
        archived.write_bytes(pdf)
        url = "https://funder.example/download.php?id=3"
        was = Baseline(url, 7, "document", fetch.document_hash(archived), "archive/funder/annual-report.pdf", 31,
                       date(2026, 11, 14))

        async def download(url, filename, directory):
            (directory / "download.php_id_3").write_bytes(pdf)
            return Fetched(url, final_url=url, status=200, content_type="application/pdf",
                           path=directory / "download.php_id_3")
        monkeypatch.setattr(fetch_status, "download", download)
        scratch = tmp_path / "scratch"
        scratch.mkdir()
        today = await fetch_status.fetch_today(was, scratch)
        assert [c.status for c in compare.compare([was], [today])] == [compare.UNCHANGED]

    async def test_a_document_url_that_now_serves_html_is_unverified(self, monkeypatch, tmp_path):
        async def download(url, filename, directory):
            (directory / "ar-2024.pdf").write_bytes(b"<html><body>Please log in</body></html>")
            return Fetched(url, final_url="https://funder.example/login", status=200,
                           content_type="text/html; charset=utf-8", path=directory / "ar-2024.pdf")
        monkeypatch.setattr(fetch_status, "download", download)
        today = await fetch_status.fetch_today(source("https://funder.example/reports/ar-2024.pdf", "document"),
                                               tmp_path)
        assert today.status == UNVERIFIED and today.fingerprint is None

    async def test_fetch_all_runs_a_few_at_once_and_keeps_the_order(self, monkeypatch, tmp_path):
        running, peak = 0, 0

        async def fetch_today(source, folder):
            nonlocal running, peak
            running += 1
            peak = max(peak, running)
            await asyncio.sleep(0.01)
            running -= 1
            return fetch_status.Today(source.url, OK, "HTTP 200")
        monkeypatch.setattr(fetch_status, "fetch_today", fetch_today)
        urls = [f"https://funder.example/{n}" for n in range(8)]
        today = await fetch_status.fetch_all([source(u) for u in urls], tmp_path)
        assert [t.url for t in today] == urls
        assert peak == fetch_status.FETCH_AT_ONCE

class TestFetchingWritesNothing:
    @pytest.fixture(autouse=True)
    def no_writes(self, monkeypatch):
        async def allowed(url):
            return None

        async def refuse(*a):
            pytest.fail("the check must not archive or record")
        monkeypatch.setattr(fetch, "check_url", allowed)
        monkeypatch.setattr(fetch.storage, "upload", refuse)
        monkeypatch.setattr(fetch, "remember", refuse)

    def serve(self, monkeypatch, handler):
        monkeypatch.setattr(fetch, "_client",
                            lambda original, **kw: REAL_CLIENT(original, transport=httpx.MockTransport(handler), **kw))

    async def test_a_page(self, monkeypatch):
        self.serve(monkeypatch, lambda r: httpx.Response(200, text="Grants", headers={"content-type": "text/plain"}))
        got = await fetch.fetch_page(URL)
        assert (got.status, got.text, got.final_url) == (200, "Grants", URL)

    async def test_a_404_page_keeps_its_status(self, monkeypatch):
        self.serve(monkeypatch, lambda r: httpx.Response(404))
        assert (await fetch.fetch_page(URL)).status == 404

    async def test_a_document_lands_in_the_directory_asked(self, monkeypatch, tmp_path):
        self.serve(monkeypatch, lambda r: httpx.Response(200, content=b"%PDF-1.4",
                                                         headers={"content-type": "application/pdf"}))
        got = await fetch.download("https://funder.example/ar.pdf", None, tmp_path)
        name = f"{fetch.url_tag('https://funder.example/ar.pdf')}-ar.pdf"
        assert got.path == tmp_path / name and got.path.read_bytes() == b"%PDF-1.4"

    async def test_a_long_name_is_saved_under_the_name_the_reader_looks_up(self, monkeypatch, tmp_path):
        self.serve(monkeypatch, lambda r: httpx.Response(200, content=b"%PDF-1.4",
                                                         headers={"content-type": "application/pdf"}))
        got = await fetch.download(f"https://funder.example/{'a' * 118}.pdf", None, tmp_path)
        assert len(got.path.name) <= 120 and got.path.suffix == ".pdf"
        assert safe_name(got.path.name) == got.path.name and got.path.exists()

    async def test_a_gone_document_keeps_its_status(self, monkeypatch, tmp_path):
        self.serve(monkeypatch, lambda r: httpx.Response(410))
        assert (await fetch.download("https://funder.example/ar.pdf", None, tmp_path)).status == 410

    async def test_a_document_declaring_a_size_over_the_limit_is_not_read(self, monkeypatch, tmp_path):
        async def body():
            pytest.fail("the body must not be read")
            yield b""
        monkeypatch.setattr(fetch, "MAX_DOWNLOAD_MB", 1)
        self.serve(monkeypatch, lambda r: httpx.Response(200, content=body(), headers={
            "content-type": "application/pdf", "content-length": str(2 * 1024 * 1024)}))
        got = await fetch.download("https://funder.example/ar.pdf", None, tmp_path)
        assert got.too_large and list(tmp_path.iterdir()) == []

    async def test_a_malformed_content_length_is_ignored(self, monkeypatch, tmp_path):
        self.serve(monkeypatch, lambda r: httpx.Response(200, content=b"%PDF-1.4", headers={
            "content-type": "application/pdf", "content-length": "8, 8"}))
        got = await fetch.download("https://funder.example/ar.pdf", None, tmp_path)
        assert got.path is not None and got.path.read_bytes() == b"%PDF-1.4"

    async def test_a_download_below_the_minimum_speed_is_an_error_not_a_slow_host(self, monkeypatch, tmp_path):
        async def body():
            while True:
                await asyncio.sleep(0.01)
                yield b"x"
        monkeypatch.setattr(fetch, "DOWNLOAD_SECONDS", 0.1)
        self.serve(monkeypatch, lambda r: httpx.Response(200, content=body(),
                                                         headers={"content-type": "application/pdf"}))
        got = await fetch.download("https://funder.example/ar.pdf", None, tmp_path)
        assert not got.timed_out and f"slower than {fetch.MIN_KB_PER_SECOND} KB/s" in got.error
        assert got.path is None and list(tmp_path.iterdir()) == []

    async def test_a_download_above_the_minimum_speed_runs_past_download_seconds(self, monkeypatch, tmp_path):
        async def body():
            for _ in range(10):
                await asyncio.sleep(0.01)
                yield b"x" * 1024
        monkeypatch.setattr(fetch, "DOWNLOAD_SECONDS", 0.02)
        monkeypatch.setattr(fetch, "MIN_KB_PER_SECOND", 1)
        self.serve(monkeypatch, lambda r: httpx.Response(200, content=body(),
                                                         headers={"content-type": "application/pdf"}))
        got = await fetch.download("https://funder.example/ar.pdf", None, tmp_path)
        assert got.error is None and got.size == 10 * 1024


    async def test_a_download_past_download_longest_gives_up_as_too_long(self, monkeypatch, tmp_path):
        async def body():
            while True:
                await asyncio.sleep(0.01)
                yield b"x" * 1024
        monkeypatch.setattr(fetch, "DOWNLOAD_SECONDS", 60)
        monkeypatch.setattr(fetch, "DOWNLOAD_LONGEST", 0.1)
        self.serve(monkeypatch, lambda r: httpx.Response(200, content=body(),
                                                         headers={"content-type": "application/pdf"}))
        got = await fetch.download("https://funder.example/ar.pdf", None, tmp_path)
        assert not got.timed_out and got.error == fetch._TOO_LONG


def test_the_download_limit_is_100_mb():
    assert fetch.MAX_DOWNLOAD_MB == 100


def test_a_steady_modest_host_finishes_a_mid_sized_report():
    # 10 MB at 100 KB/s: above the floor after DOWNLOAD_SECONDS, and done well inside DOWNLOAD_LONGEST.
    assert 100 > fetch.MIN_KB_PER_SECOND and 10 * 1024 / 100 < fetch.DOWNLOAD_LONGEST


def test_one_limit_for_downloads_and_every_bucket():
    from pathlib import Path
    assert fetch.MAX_DOWNLOAD_MB * 1024 * 1024 == storage.MAX_ARCHIVE_BYTES
    sql = (Path(__file__).parents[2] / "db/migrations/0083_storage_buckets_100mb.sql").read_text()
    assert f"file_size_limit = {storage.MAX_ARCHIVE_BYTES}" in sql
    assert all(f"'{b}'" in sql and f"'{b}-local'" in sql for b in storage.BUCKETS)


async def test_a_document_over_the_old_50_mb_cap_is_archived(monkeypatch, tmp_path):
    seen = {}

    async def upload(bucket, key, data, content_type, *, max_bytes=storage.MAX_ARCHIVE_BYTES, **_):
        seen["max_bytes"] = max_bytes
        return key
    monkeypatch.setattr(storage, "upload", upload)
    path = tmp_path / "ar.pdf"
    path.write_bytes(b"%PDF")
    assert await fetch.archive_document("https://funder.example/ar.pdf", path, "application/pdf")
    assert seen["max_bytes"] == storage.MAX_ARCHIVE_BYTES == 100 * 1024 * 1024


async def test_a_pdf_too_slow_to_read_is_unverified_not_rehashed_by_its_bytes(monkeypatch, tmp_path):
    async def download(url, filename, directory):
        (directory / "ar.pdf").write_bytes(b"%PDF")
        return Fetched(url, final_url=url, status=200, path=directory / "ar.pdf")

    def too_slow(*args):
        raise PdfTooSlow("reading the PDF took over 60 seconds")
    monkeypatch.setattr(fetch_status, "download", download)
    monkeypatch.setattr(fetch_status, "document_text", too_slow)
    today = await fetch_status.fetch_today(source(kind="document"), tmp_path)
    assert (today.status, today.reason, today.fingerprint) == (UNVERIFIED, "reading the PDF took over 60 seconds", None)


async def test_a_slow_pdf_whose_bytes_match_its_baseline_is_unchanged(monkeypatch, tmp_path):
    # A report over MAX_HASHED_PAGES is fingerprinted by its bytes, so the same bytes need no text.
    async def download(url, filename, directory):
        (directory / "ar.pdf").write_bytes(b"%PDF long report")
        return Fetched(url, final_url=url, status=200, path=directory / "ar.pdf")

    def too_slow(*args):
        raise PdfTooSlow("reading the PDF took over 60 seconds")
    monkeypatch.setattr(fetch_status, "download", download)
    monkeypatch.setattr(fetch_status, "document_text", too_slow)
    baseline = Baseline(URL, 7, "document", bytes_hash(b"%PDF long report"), "k", 31, date(2026, 11, 14))
    today = await fetch_status.fetch_today(baseline, tmp_path)
    assert (today.status, today.fingerprint) == (OK, bytes_hash(b"%PDF long report"))
    [c] = compare.compare([baseline], [today])
    assert c.status == compare.UNCHANGED


def test_document_text_and_hash_let_a_slow_read_through(monkeypatch, tmp_path):
    def too_slow(*args, **kwargs):
        raise PdfTooSlow("too slow")
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(fetch, "extract_pdf_text", too_slow)
    with pytest.raises(PdfTooSlow):
        fetch.document_text(tmp_path / "a.pdf")
    monkeypatch.setattr(fetch, "pdf_page_count", too_slow)
    with pytest.raises(PdfTooSlow):
        fetch.document_hash(tmp_path / "a.pdf")


def test_describe_counts_and_explains_the_failures():
    today = [fetch_status.Today(URL, OK, "HTTP 200"),
             fetch_status.Today("https://funder.example/old", DEAD, "HTTP 410"),
             fetch_status.Today("https://funder.example/x", UNVERIFIED, "HTTP 403")]
    out = fetch_status.describe("zz", today).splitlines()
    assert out[0] == "zz: fetched 3 · 1 ok · 1 unverified · 1 dead"
    assert out[1] == f"  ok          {URL}" and out[2].endswith("(HTTP 410)") and "dead" in out[2]


def test_document_text_is_empty_for_anything_but_a_pdf(tmp_path: Path):
    (tmp_path / "a.docx").write_bytes(b"PK")
    assert fetch.document_text(tmp_path / "a.docx") == ""
