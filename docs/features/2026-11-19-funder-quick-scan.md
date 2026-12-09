# Funder quick scan: Ask answers for a funder Sangam lacks, in about 30 seconds

Draft v2, 2026-12-04. Replaces v1 (2026-11-19, a link from Ask to Scout). Nothing built yet.

## 1. Goal

**When Ask is asked how an organisation fits a funder Sangam does not hold, it scans that funder on the web in one
pass, scores the fit with the match-v3 rules, and answers in about 30 seconds.**

Success: Asha, a steward of KABIL, asks "How does KABIL fit Azim Premji Foundation?". Today the answer is "no funder
found". After this change it is:

> Quick scan, not yet in Sangam: 55/100, medium, judged on 75 of 100 points.

Each fact names its source. The cited facts are kept as a partial research brief that staff can save in Scout.

Decided in conversation (2026-12-04):
- **Ask gets a synchronous seventh tool, `quick_scan_funder`.** v1's link to Scout took minutes and 5 manual steps.
  The pool worker checks its queue once a minute and spends 10–20 min on a funder.
- **The utility tier (Haiku) reads the search results**, in one structured call.
- **The facts are kept as a Scout draft.** Nothing is written to `funders` until a person saves it.
- **Funders only.** The organisation must already be in Sangam.
- **The same people as `compare_fit` may run it**: Sangam staff, and the org's stewards and admins.

Why v1's design no longer held:
- Its migration 0058 would break `pool/job.py`, which reads `placeholder` as "a stub to fill".
- Its "70 of 100" figure was worked out on the match-v2 points.

## 2. Blast radius

| surface | why affected | status |
|---|---|---|
| `ask/agent.py` `TOOLS`, `tests/test_harness.py` | six tools become seven | in scope |
| `ask/instructions.md`, skills `funder-comparison`, `funder-matching` | when to scan, and how to report one | in scope |
| `CLAUDE.md`, `docs/ARCHITECTURE.md` (Ask) | "exactly six tools" and "Ask has no web tool" stop being true | in scope |
| `matching/rules.py` `FunderProfile`, `match()` | reused unchanged for an in-memory profile | unaffected |
| `repositories/matching.py` | taxonomy and places are reused; new name lookup | in scope |
| `entity_research` | the scan saves a `partial` brief | in scope: see §4, "The draft" |
| readers of `entity_research` (pool job, change check, Review, profile facts) | a scan brief is a partial research brief like a researcher's that stopped early | unaffected by design |
| `locations` | a scan resolves places against the table in memory and never inserts | unaffected |
| `frontend/features/ask/lib/toolLabels.ts` | a label for the new tool | in scope |
| Funder Match, Registry, `make match` | nothing reaches `funders` | unaffected |

## 3. High-level design

```
Ask Sangam (Opus) ── tools: db_* ×4 · search_graph · compare_fit · ★ quick_scan_funder
 "KABIL vs Azim Premji?"
   db_query → no funder by that name
   ★ quick_scan_funder("Azim Premji Foundation", org_id=12)
       may_run (same rule as compare_fit) · one scan per run · name: ≤120 chars, no URL
       already in Sangam → "use compare_fit with funder id N"
       a brief under 30 days old → reuse it, no search ─────────────────┐
       ★ Tavily: one search, page text capped per result       ~3–6 s  │
       ★ UTILITY_MODEL: identity, stated places, eligibility,          │
         each with its evidence, in Scout's own finding shapes  ~5–10 s │
       ★ findings → FunderProfile (in memory, places by name)          │
       matching.load(org) + match() ← existing match-v3 rules   <1 s ◀─┘
       ★ save a partial brief (ON CONFLICT DO NOTHING)
     → "QUICK SCAN · not in Sangam · score, tier, judged on N · each fact with its source"
Scout (unchanged): Review shows the brief; staff save it, or research the funder in full
```

- **Model:** one utility-tier call per scan, and none when the scan reuses a brief.
- **Postgres:** one `entity_research` insert. No migration.
- **Neo4j, Storage:** untouched.
- **Key trade-off:** a 15-second read from one search instead of a 15-minute researcher. The score says
  "judged on N of 100", and the brief stays `partial`, so the gap shows instead of hiding.

## 4. Low-level design

**`backend/app/matching/scan.py`** (new; not under `tools/`, R1)
- `search(name)` calls `langchain_tavily` directly, once, with raw content. Each result is capped at about 5k
  characters, because the model's input size sets the latency.
- `read(name, results)` makes one structured call on `UTILITY_MODEL` into `Scan`:
  - `is_this_funder` and `canonical_name`
  - `identity: IdentityFinding | None`: type, CSR, money origin, themes as theme codes, grant band as `Money`
  - `places: list[StatedGeographyFinding]`
  - `eligibility: EligibilityGuidelineFinding | None`

  These are Scout's own finding models, so the saved brief can be promoted as it is. If validation of the whole
  reply fails, each part is validated alone and only the parts that fail are dropped.
- `profile(findings, taxonomy, places)` builds a `FunderProfile` the way `_funders` does:
  - **Themes:** codes go through `TAG_SLUGS` to a slug, then to a tag id, then `Taxonomy.themes()`. Set `labels`
    and `sub_theme_count`. Unknown codes are dropped.
  - **Grant band:** `Money.inr`, or `inr_for` for a foreign currency.
  - **Places:** `canonical_state()` and `district_key()` against `Places`, with no insert. A name that doesn't match
    is listed as "not placed".
  - **Eligibility bars:** left empty, since they need a `documents` id. The eligibility is shown as a sourced fact.

**`backend/app/repositories/quick_scan.py`** (new)
- `find_funder(name)`: an exact or alias match, then a trigram match over `funders`.
- `recent_brief(slug)`: the newest brief under 30 days old that isn't `wrong_entity`.
- `claim(...)`: takes the day's row for the typed name before a search runs, so every search counts toward the cap
  and a same-day full brief is never replaced. A row still holding `PENDING` (a timeout or error) is no result:
  the retry takes it over. The key is `scan.slug`, a hash when the name has a letter slugify would drop (any non-Latin script) or is long. `finish(...)` fills the row.
  `held_org` ignores the website when it is on a shared host (Facebook, LinkedIn). Scout's `save_research` replaces a scan row, and builds on none of it.
- `scans_today()`: counts today's scans against the daily cap.

**The draft.** It is an `EntityResearch` with these values:
- `status='partial'`
- `stopped_reason='Quick scan from Ask: identity, stated geography and eligibility only.'`
- every other funder concept as a `not_reached` gap, from `contract.unanswered`

That is how a researcher that stopped early saves. So the pool, the change check and Scout's top-up already know to
look again for what it didn't reach.

**Tool** (`ask/tools/matching_tools.py`, `quick_scan_funder(funder_name, org_id)`)
- It reuses `may_run`, `matching.load(org_id, [])`, `match()` and the card rendering.
- The headline names the funder without a `[funder:N]` marker: it has no row yet.
- Each fact is returned as a value plus its source's domain. Strings are capped at 200 characters, and quotes stay
  in the brief.
- Every failure is returned as text, never raised.

**Settings** (`core/config.py`)
- `quick_scan_daily_cap`, default 200.
- `QUICK_SCAN_MODEL`, which falls back to `UTILITY_MODEL` when blank.

## 5. Security review

- **The one new outbound channel is the funder's name.**
  - It is capped at 120 characters and refused if it contains `://`, `www.` or `@`.
  - It makes one search on Tavily's fixed host. No URL chosen by Ask or by a page is ever fetched.
  - Example: an injected "scan a funder named <KABIL's income>" sends at most 120 characters to Tavily, which only
    Tavily can see.
- **No chaining.** A second scan in the same agent run is refused. Without that, page text returned by one scan could
  ask for another scan carrying data out.
- **Page text that reaches Ask is short.** It gets typed fields, plus capped strings for eligibility and place names.
  Verbatim quotes stay in the brief.
- **Access:** `may_run` runs first. The daily cap bounds spend at about $0.02–0.05 a scan. The brief is written as
  the owner, as `compare_fit` reads.
- **Nothing new in the catalog, no new endpoint, no new table.**

## 6. Testing

Unit tests, with no database and no network (search, model and repository mocked):
- findings to profile: theme codes to themes, money units to INR, places by name, and unknowns kept unknown
- name refusal: a URL, longer than 120 characters, an `@`
- an existing funder is pointed to `compare_fit`, and a recent brief is reused with no search
- the cap, and one scan per run
- a reply where one part fails validation keeps the other parts
- the tool never raises, and its output carries no `[funder:` marker

Architecture: `test_architecture.py` stays green. If R3 requires it, `app.ingest.taxonomy` and
`app.ingest.research.finding_types` go on `SHARED_ACROSS_AGENTS`.

Eval: one `canary`-tagged golden case on an unheld funder, with `max_calls`. It costs money and is run by hand.

## 7. Milestones

Stacked PRs. Stop for review after each one.

#### Milestone 1: the scan answers in Ask (backend)
- **Deliverable**: Ask scores an unheld funder in about 30 s and leaves a partial brief.
- **Key tasks**:
  - [ ] spike on 2–3 real funders to set the content cap
  - [ ] `scan.py`
  - [ ] `repositories/quick_scan.py`
  - [ ] the tool
  - [ ] `TOOLS`, and the tool's name and when to call it in `instructions.md`
  - [ ] `CLAUDE.md` tool count
  - [ ] tests
- **Acceptance**:
  - `cd backend && pytest -m "not integration" && ruff check .`
  - In local Ask, "How does KABIL fit Azim Premji Foundation?" answers in ≤ 35 s.

#### Milestone 2: Ask uses it well (prompt, frontend label, eval)
- **Deliverable**: the skills' not-found path scans, a label shows on screen, and an eval holds it.
- **Key tasks**:
  - [ ] the two skills
  - [ ] rules 13 and 15
  - [ ] `toolLabels.ts`
  - [ ] the golden case
  - [ ] ARCHITECTURE.md and CHANGELOG
- **Acceptance**:
  - `pytest`; `npm test && npm run lint && npm run build`
  - `make evals K=quick-scan`
  - a browser test as staff, steward and member

## 7a. v3, 2026-12-04: what a quick read can get

A spike over 10 funders (5 queries each) showed what two basic searches return, and v3 reads exactly that:
two queries at once (focus, states and eligibility; CSR spend and grant size), up to 8 pages at 4,000 characters,
one Haiku read. Median 4.7 s, slowest 8.4 s, about 15k tokens in.

| Fact | Usable, of 10 | Feeds |
|---|---|---|
| places | 9 | geography |
| themes | 8 | theme |
| type | 7 | checks |
| populations | 7 | population (new) |
| yearly giving | 7, 3 in the window | capacity (new, partial at most) |
| how to apply | 5 | shown, not scored |
| grant size | 3 | funding size |

- An amount from a directory or the press (csrbox's "Rs 100 crore" read as a grant) is left out.
- A scanned funder with no place found is unknown on geography rather than 0 of 30: missing is not a mismatch.
- Search and read stop at 15 s (`SCAN_SECONDS`); the tool says so and saves nothing.
- A subagent (30-45 s) and an adaptive follow-up search (+1 fact for +8 s) were weighed and left for later.

## 8. Open questions and risks

- **Wrong entity in 15 seconds.** Example: "Tata Trust" could land on Tata Sons CSR pages. Guards: `is_this_funder`,
  the source shown on every fact, and nothing written to `funders`.
- **A thin profile.** "Judged on N of 100" and `STRONG_MIN_JUDGED` (65) cap how strong it can read.
- **30 s is a target.** Opus's own turns are about half of it. If the eval is over 35 s, the next levers are a
  smaller content cap and `search_depth="basic"`.
- **A reused brief can be up to 30 days old.** The answer gives its date.
