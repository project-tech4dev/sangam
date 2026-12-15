# OCR for scanned PDF pages (#551, PR 2)

Approved 2026-12-15. The spike and model choice are in the #551 comments.

## Why

Scanned PDFs (audit reports, FCRA returns, older annual reports) have no text layer, so a researcher today records a
`blocked` gap. For NGOs these files are often the only source of income and foreign-contribution figures.

## Goals

- A scanned page a reader asks for is transcribed by a model and returned, marked as transcribed.
- What was transcribed is kept for good and never transcribed twice for the same file.
- What is kept carries enough (model, prompt version, tokens, an empty `check`) for a later quality check.

## Non-goals (later)

- The Doc Vault reader (`reading/vault.py`): PR 3, with the same column on the upload's `documents` row.
- A totals check on transcribed pages; only its `check` slot ships now.
- A low-resolution skim to find pages in a long scan.

## Anti-goals

- Never OCR at download or a whole long file unasked.
- A failed or empty page never comes back as an empty page: the reader sees an error.
- No private text in `source_snapshots`, which holds public files only.

## Approaches considered

- **A table, one row per page.** Easy to query; a new table and migration. Not chosen: one column does it.
- **A JSON column on `documents`.** Not chosen: the row is written at save, minutes after reading, and one file can have
  several rows.
- **A JSON column on `source_snapshots` (chosen).** One row per file version, written at download, already pointing at
  the archived PDF by `archive_key`.

## Design

- **Migration:** `source_snapshots.ocr jsonb NULL`, shaped
  `{"sha256": <bytes hash of the file>, "pages": {"12": {"text", "model", "prompt", "at", "tokens_in", "tokens_out",
  "check": null}}}`. A page is merged in one statement, so two readers never overwrite each other.
- **Reuse:** before transcribing, look up kept pages by the file's bytes hash across any URL. A file whose snapshot is
  unknown (Storage off, a restart) is still transcribed; it is just not kept.
- **Rendering:** pypdfium2 in the PDF child, greyscale JPEG at 150 dpi, quality 85.
- **Model:** `OCR_MODEL`, default `RESEARCH_MODEL`; `off` or any `compat:` tier disables OCR. Up to 5 pages at
  once, ~90 s each, `max_tokens` ~6,000, one retry when the answer is empty or truncated.
- **Cap:** `OCR_MAX_PAGES` (default 30) newly transcribed pages per run; past it a page stays "scanned, not read" and
  the researcher records a `blocked` gap as today.
- **Reading:** `read_document_pages` transcribes the scanned pages in its range and returns each as
  `--- page N (transcribed by OCR) ---`; its docstring tells the researcher to say a figure was transcribed.
- **find:** a file whose scanned pages fit the cap is transcribed, then searched; a bigger one returns its bookmarks
  and asks for page numbers.
- Pitch's public researcher shares `read_document_pages`, so it gets OCR too.

## My calls (the builder's)

- Pillow is added for the JPEG encode (pypdfium2's `to_pil`).
- The bytes hash, not `text_hash`, decides reuse: a partly scanned file's text fingerprint ignores its scanned pages.
- The prompt asks for the page as Markdown, tables as Markdown tables, digits exactly as printed (Indian grouping kept).
