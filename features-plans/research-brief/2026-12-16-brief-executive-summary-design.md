# Research brief: an executive summary and a data summary, built from the facts

Design for #669. Status: built on `docs/brief-executive-summary`; section 5's private rule and section 8's notes are as built.

## Why

The brief opens with `entity_research.summary`, which the researcher writes in its `save_research` call
(`research/findings.py:99`), and `entity_markdown` takes it from the newest row only (`brief.py`, `row["summary"]`).
So the opening paragraph:

- has no links, though every finding carries a source;
- describes the last run, not what Sangam holds, so a top-up's brief opens with the top-up;
- leads with process (how the entity was confirmed, which pages failed, counts) rather than what the
  organisation does, where, at what scale and with whose money;
- repeats gaps and "documents to request", which have their own sections.

A reader should be able to read the top of a brief, trust every sentence, and click through to where it came from.

## Goals

- An **executive summary** at the top: a few short paragraphs on everything Sangam holds, every sentence cited.
- A **data summary** at the end: the same facts laid out in full, in a fixed shape.
- Both built from the **merged findings** at every brief write, so they cover every run.
- Model spend bounded per brief and zero when nothing changed.
- A **refresh** path that rebuilds both for briefs already published, from their own facts.

## Non-goals

- The findings sections, gaps and "documents to request" stay as they are.
- No change to what research finds or saves.
- No summary on Registry profiles or in Ask; the brief only.

## Anti-goals (a failure even if it works)

- The model adds a fact, a number or a judgement that is not on the fact sheet.
- A gap, process note or request line appears in the executive summary.
- A private finding reaches either summary.
- Cost grows with brief size: the largest brief (about 155k tokens) must cost what a small one does.

## Approaches considered

1. **Code only.** Template sentences per topic from the findings. Cheapest, always correct, reads stiff
   ("CSR obligation FY2023-24: ₹4.2 crore [s3]."). Kept as the fallback and the `off` setting.
2. **A model over the whole brief.** Best prose, but cost follows brief size (p50 about 10k tokens, p99 about
   72k), the model sees gaps and process notes it must then leave out, and checking it adds nothing is hard.
3. **Chosen: a fact sheet built in code, then a capped model pass over the sheet only.** Code decides what
   is said and where it came from; the model only words it. Input is capped at about 2.2k tokens whatever the
   brief's size, output at 800, and code checks the result before it is used.

## Design

### 1. The fact sheet (code)

A new module, `app/ingest/brief_summary.py` (`brief.py` is at 609 lines, R4), with one entry point:

```
fact_sheet(findings: list[dict], kind: str) -> FactSheet
```

`findings` is what `entity_markdown` already has after `merge_findings` and the private-source filter. The sheet
is a fixed list of topics per kind; each topic holds at most a few lines, and each line one value from its
strongest source (`_strongest_source`) with a source id.

| Kind | Topics, in order |
|---|---|
| Funder | what it is (identity, parent, CSR law and where its money comes from, how it takes partners, grant size and length); what it looks for, as its own site or official records state it (`eligibility_guideline`); an open call (`rfp`) if one is current, with its size, place and who may apply; CSR obligation and spend for the last 3 fiscal years, with money moved to the unspent account and local-area spend; its newest year's recorded total, then the top 3 themes and top 3 states; top 5 partners by amount, with their projects; programmes, with spend and reach |
| NGO | what it is and does (identity, legal form, description, staff); registrations and certifications, with status and validity (FCRA, 12A, 80G, CSR-1, Darpan, and any third-party accreditation); where it works (up to 5 places); money by year (income, spend, foreign contribution, last 3 years); who funds it (top 5, with amount and project); programmes and reach (top 5 by their largest metric) |

Rules:

- **Source ids.** Every distinct `source_url` on the sheet gets `[s1]`, `[s2]`…, numbered in order of first use.
  The same ids label the brief's "Sources read" list, so a citation is an anchor in the same page. A source
  that is an archived document links to its archive copy, as `_source_line` already does.
- **Money** prints once, the way a reader says it (₹4.20 cr, ₹80 lakh), with its fiscal year; a foreign amount keeps
  `foreign_text`. **Recorded totals** are added up in code, and only within one source and one fiscal year, so two
  sources never count the same project twice: the newest year's project total and its theme and state splits come
  from the source with the largest total, and a partner's (or an NGO's funder's) grants add up within its largest
  source-and-year group, listing its projects. Each total is cited to that source and says "recorded". A filed
  aggregate (a `project_count` and no project) is reported as filed and never added to project lines; a grant filed
  both as a spend line and as a partner fact counts once. The check matches each number with its unit (lakh, cr, %).
- **What a funder looks for** comes only from the funder's own site or documents (`eligibility_guideline`
  findings), quoted closely and cited. A directory's or the press's account of its mandate is left out, and a
  funder that states none simply has no such line.
- **An NGO's registrations come second**, because they are what a funder checks first: CSR money needs CSR-1, tax
  benefit needs 12A and 80G, and foreign money needs FCRA. Each carries its status and valid-till date where held;
  FCRA says plainly whether it can receive foreign contribution (as of the valid-till date it carries). An expired, cancelled or lapsed registration
  is stated as such, not left out. One held only from a third-party site says so.
- **Only facts.** No gap, no `not_reached`, no process note, no count of findings. A topic with nothing held is
  left out of the sheet (the data summary says "not held" for it; the executive summary says nothing).
- **Cap.** Topics and lines are cut in the order above until the sheet fits about 2.2k tokens (measured by
  characters, 9k). Cutting is deterministic, so the same facts give the same sheet.

### 2. The executive summary

`executive_summary(sheet) -> str`

- With `BRIEF_SUMMARY_MODEL` set (default `UTILITY_MODEL`, Haiku at low effort), one model call with the
  sheet as the only input. Prompt: three to six paragraphs in the sheet's order, plain words, keeping every line's
  facts, every sentence ends in one or more `[sN]` from the sheet, nothing that is not on the sheet, no judgement.
  `max_tokens` 800.
- **Check in code**, before use:
  - every sentence carries at least one `[sN]`;
  - every `[sN]` exists on the sheet;
  - every number in the text (amounts, years, counts, registration numbers) appears on the sheet.
- If any check fails, or the call errors or times out, the summary is the **code sentences**: one template
  sentence per sheet line, cited. No retry. The fallback is logged with the reason, and a Langfuse score records
  pass or fallback, so the fallback rate is visible.
- `BRIEF_SUMMARY_MODEL=off` uses code sentences everywhere, with no model call.

### 3. The data summary

`data_summary(findings, kind) -> str`, code only, no model. Closes the brief, after "Sources read". The
fixed layout from #669:

- **Identity and registrations:** legal form; every registration with number, status, date and where it was read
  (registry, own document, third party only).
- **Money by year:** a row per fiscal year held: income, spend, foreign contribution, CSR obligation and spend for
  funders, each with its source and whether audited.
- **Coverage:** counts per concept and the fiscal years they cover.
- **Caveats:** a value found only on a third-party site, an OCR-transcribed figure, two sources that disagree,
  each with its link.
- Pointers to the gaps and "documents to request" sections rather than repeating them.

Every line carries its `[sN]`.

### 4. Cache: run the model only when the facts change

The sheet is hashed (sha256 of its canonical JSON). The published brief carries the hash and the summary in a
hidden block, the way it already carries its facts for `record()`:

```
<!-- sangam:summary {"sheet": "<hash>", "text": "...", "model": "...", "checked": true} -->
```

At the next write, `build` reads the prior brief (it already does) and reuses the stored text when the hash
matches. A brief written with no prior summary, or with a changed sheet, makes one call. A changed prompt or
model bumps a version in the hash input, so a deliberate change regenerates.

### 5. On every brief write

`entity_markdown` builds the sheet and both summaries, and replaces the opening `row["summary"]`. It becomes
async only at `build`, which makes the model call (or reuses the cache) and passes the text in; `entity_markdown`
stays pure so its tests need no model. Every caller already goes through `build`/`publish`:

- `catalog/save.py` (`brief.publish(rows, states=states)`, after a save);
- `tools/research_tools.py`, `save_research` (publishes as it saves) and the staff `publish_brief` tool;
- `render_docs.py` (`make client-docs`).

So nothing else changes on the write path. The private rule: findings from a private source are dropped
before the sheet is built, so the executive summary still opens a brief whose newest row is private, built from its
public findings only, and today's `PRIVATE_NOTE` follows it.

The researcher's free-text summary moves to a collapsed **Research notes** section, shown to everyone like the rest
of the brief, and left out when the newest row is private, since that summary may quote the private source. It is
dropped once the new summary has run for a while (open question 3).

### 6. Refresh: reparse and resummarise a published brief

A brief already published holds its facts in its hidden blocks, which `record(markdown)` reads back. Refresh is
the write path run again with no new research:

1. `rows_for(conn, slug)` for the entity's research rows, and the published brief for its held facts.
2. `merge_findings(rows, held)`, then the sheet, its hash and the summaries as above.
3. Publish only when the rendered brief differs from the one in Storage.

Two ways to run it, both existing:

- **`publish_brief`**, the staff tool that re-renders one or every brief "after the renderer changed". For one
  slug it may call the model; for every brief (`slug=""`) it never does, reusing a cached summary or writing code
  sentences with no cache block, so model spend across all briefs goes through the dry run below.
- **`make brief-refresh [SLUG=…] [APPLY=1]`**, a new target beside `client-docs` on the host venv, honouring
  `ENV`. Dry run by default: it prints how many briefs would change, how many sheets changed (so how many model
  calls), and the estimated token cost, and publishes nothing. `APPLY=1` publishes.

Because of the hash, a refresh after a renderer change costs nothing for the model where the facts did not
change, and a refresh after a top-up costs one call for that entity.

### 7. Backfill of the published briefs

About 4,900 briefs are in `source-archive` under `entities/` (4,213 funder, 158 NGO, 568 matching neither).
Nobody waits for these, so the backfill sends its calls through the **Message Batches API** (half price), in one
batch, then publishes from the results with the same check and fallback.

- At most about 2.2k input and 800 output tokens per brief: at most about 10.8M input and 3.9M output tokens for all
  of them (most sheets are well under the cap).
  The dry run prices this from the current rate card before anything is sent, and the run needs a yes.
- Partial results are saved as they arrive; a failed or refused item falls back to code sentences.
- Production writes (`ENV=staging`) are run by a person, after the dry run's numbers are agreed.

### 8. Frontend

`features/registry/brief/parseBrief.ts` and `BriefArticle.tsx`:

- The executive summary leads, with each `[sN]` rendered as a superscript link to its entry in "Sources read"
  (which carries the URL), and the data summary closes the article.
- Research notes render collapsed (the brief page has no staff-only view).
- No new class or token: the notes reuse `brief-goals`, the sources list `brief-sources`, so `globals.css` and the
  design system are unchanged.

## Acceptance (from #669)

- Every sentence in the executive summary has at least one link, and each resolves to the finding's source.
  Pinned by the code check, and by a test that the fallback also cites every sentence.
- A top-up's brief still describes facts from earlier runs: a test with two rows, the newest a top-up, finds the
  older row's facts in the summary.
- No gap, process note or request line in the summary: the sheet never contains them (test), and the model
  sees only the sheet.
- The data summary lists every registration, every year of money held and every source read, each linked, and
  agrees with the findings it was built from (test over a fixture with each).
- Extra: a brief whose facts did not change makes no model call on rewrite (test with the cache block).
- Extra: a private finding appears in neither summary (test).

## Cost controls, together

- Input capped by the sheet, not the brief; output capped by `max_tokens`.
- Haiku tier, low effort; `off` for none.
- Hash cache: a model call only when facts change.
- Backfill through the Batch API, priced in a dry run, run on a yes.
- No retry on a failed check; code sentences instead.

## Open questions

1. **The 568 briefs that match neither a funder nor an NGO slug.** Refresh them like the rest, leave them, or
   list them for a person to clean up first? Proposed: leave them out of the backfill and list them in the
   dry run.
2. **Funder topics.** Settled: the table above, after review asked for more substance.
3. **Research notes.** Keep the researcher's summary collapsed for staff, and for how long, or drop it at once?
4. **Should `research/findings.py` stop asking the researcher for a summary** once nothing shows it? It saves a
   little output per run, and is a separate change.

## Left to the builder

- The exact template sentence for each sheet line, and the prompt wording, within the rules above.
- Which helpers move out of `brief.py` into `brief_summary.py` (none need to; import them).
- How the hidden summary block is parsed, as long as `record()` keeps ignoring it.
- The Langfuse score's name, following the `research_*` scores' pattern.
