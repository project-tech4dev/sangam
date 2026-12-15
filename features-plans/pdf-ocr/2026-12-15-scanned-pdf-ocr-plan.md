# Scanned PDF OCR Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `read_document_pages` transcribes the scanned pages a researcher asks for with a vision model, keeps each page's text on the file's `source_snapshots` row, and never transcribes the same file's page twice.

**Architecture:** The PDF child (`app/core/pdf_pages.py`) gains a render mode and a bookmarks mode. A new
`app/ingest/reading/ocr.py` owns the model call, the per-run page budget and the `source_snapshots.ocr` reads and
writes. `read_document_pages` becomes async and asks `ocr.py` for the pages in its range that have no text.

**Tech Stack:** pypdfium2 + Pillow (render and JPEG encode in the child), langchain via `resolve_model`
(Langfuse sees the call), psycopg jsonb, Postgres migration.

**Spec:** `features-plans/pdf-ocr/2026-12-15-scanned-pdf-ocr.md`

## Global Constraints

- Branch from `origin/master`. Do not push, open a PR or run `make wiki-update`. Leave `features-plans/ngo-pool/` untracked.
- Comments are 1–2 lines; no new layers; the R1–R7 rules in `CLAUDE.md` hold (`tests/test_architecture.py`).
- Unit tests never touch a database: monkeypatch `ocr.kept_pages` / `ocr.keep_page`, never the pool.
- No real funder or NGO name, URL or file in any test, doc or commit.
- Render: greyscale JPEG, 150 dpi, quality 85; the long side is capped at 2,000 px.
- Model call: `OCR_MODEL` (default `RESEARCH_MODEL`; `off` or `compat:` disables). 5 pages at once, 90 s per page,
  `max_tokens` 6,000, one retry on empty output or a `stop_reason` other than `end_turn`.
- `OCR_MAX_PAGES` (default 30) newly transcribed pages per researcher run; kept pages do not count.
- A transcribed page is headed exactly `--- page N (transcribed by OCR) ---`.
- Stored shape: `{"sha256": <bytes_hash of the file>, "pages": {"N": {"text", "model", "prompt": "v1", "at",
  "tokens_in", "tokens_out", "check": null}}}`.

## Decisions this plan makes (beyond the spec)

- **A scanned page** is one whose cleaned text has fewer than 30 non-space characters (a stray header or page number
  on an image does not make it a text page).
- **One read transcribes at most 10 new pages** (`OCR_PAGES_PER_READ`), from the start of its range; the reply says
  where to read on. Without it, one `read_document_pages(1, 126)` spends the whole run's budget.
- **Finding the snapshot row:** `fetch_document_file` already archives and fingerprints the file; it now also calls
  `ocr.note_file(bytes_hash(file), snapshot_id)`, with `remember()` returning the id. The read hashes the file and
  looks the id up there. A restart or an unarchived file has no id: pages are transcribed, not kept.
- **Reuse is by `ocr->>'sha256'` across every row**, so the same bytes at two URLs are transcribed once.
- **Pitch** shares the tool. Its runs do not open a budget, so without one the cap applies per call.
- **A blank page:** the prompt asks for the literal `[blank page]`, so an empty answer can stay an error.

## Review Focus

1. **Two researchers transcribe different pages of one file at once**: both pages are kept (an integration test in Task 2).
2. **A page that is a huge drawing or poster** renders capped at 2,000 px on its long side, not a 10,000 px image the API refuses (Task 1).
3. **The model is down, slow or returns a truncated page**: the reader gets a per-page error line saying to record a `blocked` gap, the other pages still come back, and the tool does not raise (Task 3).
4. **A partly scanned file** (text pages with some scanned annexures): text pages read as today, only the scanned ones are transcribed, and the order is by page (Task 4).
5. **OCR is off, or the model is `compat:`**: no render, no model call, and today's "most likely scanned" reply (Task 4).

---

### Task 1: Render and bookmarks in the PDF child

**Files:**
- Modify: `backend/app/core/pdf_pages.py`, `backend/app/core/extract.py`, `backend/pyproject.toml`, `backend/uv.lock`
- Test: `backend/tests/test_core_extract.py`

**Interfaces:**
- Produces, in `app/core/extract.py`:
  - `pdf_page_texts(source: Path, first: int = 1, last: int | None = None, max_chars: int | None = PDF_TEXT_CHARS * 2) -> tuple[int, list[str]]`: (page count, cleaned text of each page first..last; an empty page is `""`). `extract_pdf_text` is rebuilt on it, unchanged in behaviour.
  - `render_pages(source: Path, pages: list[int]) -> dict[int, bytes]`: JPEG bytes per 1-indexed page.
  - `pdf_bookmarks(source: Path) -> list[tuple[int, int, str]]`: (level, 1-indexed page, title); `[]` when none.
  - `snippet(text, terms, width=80)`: `_snippet` renamed, since `ocr.py` searches transcribed text with it.

- [ ] **Step 1: Write the failing tests**

```python
def test_pdf_page_texts_keeps_an_empty_page_in_its_place(tmp_path):
    path = tmp_path / "a.pdf"; path.write_bytes(pdf(["first", None, "third"]))
    total, texts = extract.pdf_page_texts(path)
    assert total == 3 and texts[1] == "" and "third" in texts[2]

def test_render_pages_returns_a_greyscale_jpeg_per_page(tmp_path):
    path = tmp_path / "a.pdf"; path.write_bytes(pdf([None, None]))
    images = extract.render_pages(path, [2])
    assert list(images) == [2] and images[2][:3] == b"\xff\xd8\xff"
    assert Image.open(io.BytesIO(images[2])).mode == "L"

def test_render_caps_the_long_side(tmp_path):  # a 3 m wide page, built with a big MediaBox in tests/pdfs.py
    path = tmp_path / "big.pdf"; path.write_bytes(pdf(None, size=(8500, 600)))
    assert max(Image.open(io.BytesIO(extract.render_pages(path, [1])[1])).size) <= 2000

def test_pdf_bookmarks_is_empty_without_an_outline(tmp_path):
    path = tmp_path / "a.pdf"; path.write_bytes(pdf("x"))
    assert extract.pdf_bookmarks(path) == []
```

`tests/pdfs.py::pdf` gains `size: tuple[int, int] = (612, 792)` for the MediaBox. A bookmarks test with an outline
is not built byte by byte; `pdf_bookmarks`' mapping of `get_toc()` items is covered by monkeypatching `_child`.

- [ ] **Step 2: Run to see them fail**

Run: `cd backend && pytest tests/test_core_extract.py -k "page_texts or render or bookmarks" -v`
Expected: FAIL, `AttributeError: module 'app.core.extract' has no attribute 'pdf_page_texts'`

- [ ] **Step 3: Implement**

- `pyproject.toml`: add `"pillow>=11"`; `uv lock`.
- `pdf_pages.py`: `--render OUTDIR PATH PAGE...` writes `OUTDIR/<page>.jpg` with
  `page.render(scale=min(150 / 72, 2000 / max(page.get_size())), grayscale=True).to_pil()` saved at quality 85;
  `--toc PATH` prints `[[level, page_index + 1, title], ...]` from `doc.get_toc()`, skipping items with no page.
- `render_pages` runs the child into a `tempfile.TemporaryDirectory` and reads the files back. Both new calls go
  through `_child`, so `PDF_SECONDS` applies.

- [ ] **Step 4: Run the file**

Run: `cd backend && pytest tests/test_core_extract.py tests/test_fingerprint.py -q`
Expected: all pass

- [ ] **Step 5: Commit**: `feat(pdf): render pages and read bookmarks in the PDF child (#551)`

---

### Task 2: The column, the settings, and keeping a page

**Files:**
- Create: `db/migrations/0084_source_snapshots_ocr.sql`, `backend/app/ingest/reading/ocr.py`
- Modify: `backend/app/core/config.py`, `.env.example`, `backend/app/ingest/reading/snapshots.py:43-52`
- Test: `backend/tests/test_ocr.py` (new, settings tests included), `backend/tests/test_sql_integration.py`

**Interfaces:**
- Produces:
  - `Settings.ocr_model: str` (`""` = off) and `Settings.ocr_max_pages: int = 30`.
  - `snapshots.remember(...) -> int | None`: the snapshot id it recorded (None when it recorded nothing).
  - In `ocr.py`: `PROMPT_VERSION = "v1"`; `note_file(sha256: str, snapshot_id: int) -> None`;
    `snapshot_for(sha256: str) -> int | None`;
    `async kept_pages(sha256: str) -> dict[int, str]` (never raises; `{}` on failure);
    `async keep_page(snapshot_id: int, sha256: str, page: int, record: dict) -> None` (never raises).

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("value,expected", [("", "anthropic:claude-sonnet-5-5"), ("off", ""),
                                            ("anthropic:claude-haiku-5-5", "anthropic:claude-haiku-5-5")])
def test_ocr_model_follows_the_research_tier(value, expected):
    assert Settings(ocr_model=value, _env_file=None).ocr_model == expected

def test_a_compat_research_tier_turns_ocr_off():  # every tier on compat:, as _compat_runs_alone requires
    assert Settings(**ALL_COMPAT, _env_file=None).ocr_model == ""

def test_note_file_maps_bytes_to_a_snapshot():
    ocr.note_file("ab" * 32, 7)
    assert ocr.snapshot_for("ab" * 32) == 7 and ocr.snapshot_for("cd" * 32) is None
```

In `test_sql_integration.py` (integration mark), against a fresh `source_snapshots` row:

```python
async def test_two_pages_kept_at_once_both_survive(...):
    await asyncio.gather(ocr.keep_page(sid, SHA, 3, rec("three")), ocr.keep_page(sid, SHA, 4, rec("four")))
    assert await ocr.kept_pages(SHA) == {3: "three", 4: "four"}
```

- [ ] **Step 2: Run to see them fail**

Run: `cd backend && pytest tests/test_ocr.py -v`
Expected: FAIL, `ModuleNotFoundError: No module named 'app.ingest.reading.ocr'`

- [ ] **Step 3: Implement**

- Migration: `ALTER TABLE source_snapshots ADD COLUMN IF NOT EXISTS ocr jsonb;` and
  `CREATE INDEX IF NOT EXISTS source_snapshots_ocr_sha256 ON source_snapshots ((ocr->>'sha256')) WHERE ocr IS NOT NULL;`
- Config: in `_judge_follows_the_utility_tier`, `ocr_model` follows the `identity_model` pattern with
  `research_model` as its default, then becomes `""` when it starts with `compat:`. `_compat_runs_alone` lists
  `OCR_MODEL` when set. `.env.example` gets both variables with a one-line comment.
- `keep_page` is one statement, so concurrent pages merge rather than overwrite:

```sql
UPDATE source_snapshots
SET ocr = jsonb_set(COALESCE(ocr, jsonb_build_object('sha256', %(sha)s::text, 'pages', '{}'::jsonb)),
                    ARRAY['pages', %(page)s::text], %(record)s::jsonb)
WHERE id = %(id)s
```

- `kept_pages` merges `ocr->'pages'` of every row with that sha256. The `note_file` map is a plain module dict.

- [ ] **Step 4: Run**

Run: `cd backend && pytest tests/test_ocr.py tests/test_snapshots.py -q && pytest -m integration tests/test_sql_integration.py -k ocr -q`
Expected: all pass (the integration one needs `make migrate` on the compose Postgres)

- [ ] **Step 5: Commit**: `feat(ocr): source_snapshots.ocr, OCR_MODEL and OCR_MAX_PAGES (#551)`

---

### Task 3: Transcribing pages

**Files:**
- Modify: `backend/app/ingest/reading/ocr.py`, `backend/app/ingest/middleware.py:352-355`
- Test: `backend/tests/test_ocr.py`

**Interfaces:**
- Consumes: `extract.render_pages` (Task 1), `kept_pages` / `keep_page` / `snapshot_for` (Task 2).
- Produces:
  - `class Page(NamedTuple): text: str | None; why: str | None` (`why` is set exactly when `text` is None).
  - `budget() -> contextmanager` opening a per-run count of newly transcribed pages; `_open_run` enters it.
  - `async read_scanned(path: Path, pages: list[int]) -> dict[int, Page]`: kept pages first, then up to the budget
    left, transcribed 5 at a time; a page past the budget is `Page(None, "limit")`.
  - `enabled() -> bool`: `bool(get_settings().ocr_model)`.

- [ ] **Step 1: Write the failing tests** (a fake chat model replaces `resolve_model`; `render_pages` monkeypatched to return `b"jpg"`)

```python
async def test_a_kept_page_is_not_transcribed_again(...):  # kept_pages -> {4: "old"}
    assert (await ocr.read_scanned(path, [4])) == {4: ocr.Page("old", None)} and fake_model.calls == 0

async def test_a_new_page_is_kept_with_its_model_and_tokens(...):
    assert saved[0][2] == 5 and saved[0][3]["prompt"] == "v1" and saved[0][3]["tokens_out"] == 12

async def test_an_empty_answer_is_retried_once_then_an_error(...):  # replies: "", ""
    assert (await ocr.read_scanned(path, [2]))[2].text is None and fake_model.calls == 2

async def test_a_truncated_answer_is_retried(...):  # stop_reason "max_tokens", then "end_turn"
    assert (await ocr.read_scanned(path, [2]))[2].text == "full page"

async def test_a_raising_model_fails_only_its_page(...):  # page 3 raises, page 4 answers
    out = await ocr.read_scanned(path, [3, 4]); assert out[3].text is None and out[4].text

async def test_the_budget_counts_new_pages_only(monkeypatch):  # OCR_MAX_PAGES=2, page 1 kept
    with ocr.budget():
        out = await ocr.read_scanned(path, [1, 2, 3, 4])
    assert out[4] == ocr.Page(None, "limit") and fake_model.calls == 2

async def test_without_a_snapshot_the_page_is_read_but_not_kept(...): assert saved == []

async def test_the_image_reaches_the_model_as_a_jpeg(...):
    assert "data:image/jpeg;base64," in json.dumps(fake_model.messages[0][0].content)
```

- [ ] **Step 2: Run to see them fail**

Run: `cd backend && pytest tests/test_ocr.py -v`
Expected: FAIL, `AttributeError: module 'app.ingest.reading.ocr' has no attribute 'read_scanned'`

- [ ] **Step 3: Implement**

- The model is `resolve_model(settings.ocr_model).bind(max_tokens=6000)`, called with `ainvoke` under
  `asyncio.wait_for(..., 90)` behind an `asyncio.Semaphore(5)`; render runs in `asyncio.to_thread`.
- The message is one `HumanMessage` with the prompt and
  `{"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}`.
- `stop_reason` from `response_metadata`, tokens from `usage_metadata`. The file's sha256 is `bytes_hash` of its
  bytes, cached by (path, mtime_ns, size).
- Exact prompt (v1):

```text
Transcribe this scanned page exactly. Write it as Markdown: headings as headings, every table as a Markdown table with
its row and column labels. Copy every number exactly as printed, keeping its commas, brackets, minus signs and units
(Indian grouping such as 1,23,45,678 stays as printed). Do not summarise, correct, translate or add anything. Mark a
word you cannot read as [illegible]. If the page has no text, answer exactly: [blank page]
```

- No budget open (Pitch, tests): the cap applies to the one call.

- [ ] **Step 4: Run**

Run: `cd backend && pytest tests/test_ocr.py tests/test_ingest_middleware.py -q`
Expected: all pass

- [ ] **Step 5: Commit**: `feat(ocr): transcribe scanned pages with OCR_MODEL, kept per file (#551)`

---

### Task 4: `read_document_pages` reads scanned pages

**Files:**
- Modify: `backend/app/ingest/tools/research_tools.py:190-226`, `backend/app/ingest/reading/fetch.py:396-401`
- Test: `backend/tests/test_cov_ingest_tools_research.py`, and switch every `read_document_pages.invoke` in
  `tests/test_ingest.py`, `tests/test_snapshots.py`, `tests/test_proposal_readers.py`, `tests/test_storage.py`,
  `tests/test_harness.py`, `tests/test_ingest_middleware.py` to `await ....ainvoke`.

**Interfaces:**
- Consumes: `extract.pdf_page_texts` (Task 1), `ocr.read_scanned`, `ocr.enabled`, `ocr.note_file`, `remember() -> int | None` (Tasks 2–3).
- Produces: `async def read_document_pages(...)` with the same arguments; `OCR_PAGES_PER_READ = 10`.

- [ ] **Step 1: Write the failing tests** (`ocr.read_scanned` monkeypatched)

```python
async def test_a_scanned_page_comes_back_transcribed_in_page_order(...):  # pdf(["intro", None, "end"])
    out = await research_tools.read_document_pages.ainvoke({"filename": "ar.pdf"})
    assert out.index("--- page 1 ---") < out.index("--- page 2 (transcribed by OCR) ---") < out.index("--- page 3 ---")

async def test_a_failed_page_says_to_record_a_blocked_gap(...):  # read_scanned -> {2: Page(None, "timed out")}
    assert "page 2: could not be transcribed (timed out)" in out and "blocked" in out

async def test_past_the_limit_a_page_is_scanned_not_read(...):  # {2: Page(None, "limit")}
    assert "page 2: scanned, not read" in out and "30" in out

async def test_one_read_transcribes_at_most_ten_pages(...):  # 14 blank pages
    assert asked == list(range(1, 11)) and "read on from page 11" in out

async def test_with_ocr_off_a_scan_reads_as_before(...):  # ocr.enabled -> False
    assert "most likely scanned" in out and asked == []

async def test_fetch_notes_the_file_for_ocr(...):  # remember -> 41
    await fetch.fetch_document_file(URL, "ar.pdf"); assert ocr.snapshot_for(bytes_hash(PDF)) == 41
```

- [ ] **Step 2: Run to see them fail**

Run: `cd backend && pytest tests/test_cov_ingest_tools_research.py -k "scanned or transcribed or limit or ocr" -v`
Expected: FAIL (the tool is sync and has no OCR path)

- [ ] **Step 3: Implement**

- The tool turns `async`; file reads go through `asyncio.to_thread`. Its docstring replaces "A scanned PDF … returns
  nothing" with: a scanned page is transcribed by a model and headed `(transcribed by OCR)`; say a figure came from a
  transcribed page; a page that could not be transcribed is a `blocked` gap.
- Per-page lines, exact copy: `--- page N: could not be transcribed ({why}); record it as a blocked gap if you need
  it ---` and `--- page N: scanned, not read: this run's OCR limit of {OCR_MAX_PAGES} pages is spent ---`. Past
  `OCR_PAGES_PER_READ` the reply ends `Scanned pages after page N were not transcribed; read on from page N+1.`
- The reply keeps its `[filename: N pages]` head and the `max_chars` cap of `extract_pdf_text`.
- `fetch_document_file`: after `remember(...)` returns an id, `ocr.note_file(bytes_hash(bytes), id)`.

- [ ] **Step 4: Run the unit tier**

Run: `cd backend && pytest -m "not integration" -q`
Expected: all pass

- [ ] **Step 5: Commit**: `feat(ocr): read_document_pages transcribes the scanned pages it is asked for (#551)`

---

### Task 5: `find` in a scanned file, and the docs

**Files:**
- Modify: `backend/app/ingest/tools/research_tools.py` (`_find_pages`), `docs/ARCHITECTURE.md`, `docs/CHANGELOG.md`
- Test: `backend/tests/test_cov_ingest_tools_research.py`

**Interfaces:**
- Consumes: `extract.find_in_pdf`, `extract.snippet`, `extract.pdf_bookmarks`, `ocr.read_scanned`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_find_transcribes_a_short_scan_then_searches_it(...):  # 3 blank pages, page 2 says "Annexure II"
    out = await research_tools.read_document_pages.ainvoke({"filename": "s.pdf", "find": "annexure"})
    assert "page 2 (transcribed)" in out

async def test_find_in_a_long_scan_lists_bookmarks_and_asks_for_pages(...):  # 120 blank pages, budget 30
    assert "Contents" in out and "start_page" in out and asked == []

async def test_find_in_a_long_scan_without_bookmarks_says_so(...):
    assert "no bookmarks" in out and "blocked" not in out
```

- [ ] **Step 2: Run to see them fail**

Run: `cd backend && pytest tests/test_cov_ingest_tools_research.py -k find -v`
Expected: the new tests FAIL; the existing find tests still pass.

- [ ] **Step 3: Implement**

- When OCR is on and the file has scanned pages: if their count, less those already kept, fits the budget left,
  transcribe them all and add their hits, marked `(transcribed)`. Otherwise list up to 40 bookmarks as
  `page N: title` and ask for page numbers. With OCR off, today's reply.
- `ARCHITECTURE.md`: a short OCR paragraph in the reading section (the column, reuse by bytes, the two caps, Pitch).
  `CHANGELOG.md`: one line under the Import reading subsystem, and "Not finished": the Doc Vault, the totals check,
  the skim.

- [ ] **Step 4: Run the unit tier and the linter**

Run: `cd backend && pytest -m "not integration" -q && ruff check .`
Expected: all pass, no lint errors

- [ ] **Step 5: Commit**: `feat(ocr): find in a scanned file transcribes it or lists its bookmarks (#551)`
