# Import: source classes enforced in code

Fixes #512 (M1: Indian CSR funders). Branch `feat/import-source-classes`, one PR.
Related: #492 (the three classes), #437, #443, #448, #480.

## 1. Goal

Every fact Scout saves gets a **source class**, decided by code from its URL, never by the model.

| Class | Meaning | Examples | Counts as found? |
|---|---|---|---|
| 1 | official filing | csr.gov.in, mca.gov.in, any `.gov.in` / `.nic.in`, NSE/BSE filings | yes |
| 2 | the organisation's own publication | the funder's site and PDFs, a grantee's report, a staff sheet | yes |
| 3 | third party | indiacsr.in, Give.do, zaubacorp, news, LinkedIn, Wikipedia | no: "claimed" |

A class 3 fact is kept but does not close its field: Scout must find a class 1 or 2 source, or record a gap saying
what it searched. Wikipedia never backs a money fact.

## 2. Where each step plugs in

```
Scout reads a page
  → record_findings → draft.record()            Step 3: stamp the class
  → save_research   → source_guards.problems()  Step 4: Wikipedia money refused
                    → contract.unanswered()     Step 4: claimed does not answer the field
                    → draft.answered()          Step 4: claimed does not close a gap
                    → brief.merge_findings()    Step 4: official copy beats claimed copy
  → review card     → review.tag()              Step 5: label from the class
  → coverage        → coverage.compute()        Step 4: "claimed" status
  → promote         → hold_at_promote()         Step 4: class 3 funder fact held back

Step 1 builds the classifier the others call. Step 2 builds the one deny list.
Step 6 updates Scout's instructions and docs. Step 7 measures the result.
```

## 3. Decisions

| Question | Decision |
|---|---|
| Value found only in class 3 | Saved as claimed; field stays open until class 1/2 or a gap (agreed, option A) |
| Staff sheet, grantee report | Class 2; a staff sheet is labelled self-reported (**confirm with siddhant3030**) |
| Claimed values in profiles / Funder Match | No, held at promotion (would need a migration; later) |
| Unknown website | Class 2. Class 3 needs a positive match (registry or deny list), so a grantee's page is not claimed |
| Old Wikipedia facts | Class computed when shown; no database write |

---

## Step 1: the classifier and the registry field

**New file** `backend/app/ingest/research/source_class.py`: a `SourceClass` enum (1, 2, 3) and a function
`classify(url, own_domain)` that returns the class. Rules, first match wins:

1. staff sheet URL (`staff-sources.sangam.invalid`) → 2
2. host on the shared deny list (Step 2) → 3
3. host has a registry entry with a class → that class
4. host ends `.gov.in` or `.nic.in` → 1
5. host is the organisation's own domain or a subdomain (ignoring case and `www.`) → 2
6. anything else → 2

**Registry** (`backend/app/ingest/data/sources/*.json`, loaded by `reading/registry.py`): every entry gets a
`source_class`.
- **1:** government hosts, NSE and BSE filings.
- **3:** aggregators, media, Give.do, GuideStar, Dataful, CSRBox, LinkedIn, X and Facebook.
- **None:** entries with no host.

The registry's startup self-check fails if an entry with a host has no class.

**Tests** (new `tests/test_source_class.py`):
- one case for each rule;
- a PSU on `.gov.in` stays class 1;
- `cdn.iocl.com` and `WWW.IOCL.com` count as the funder's own site;
- an unknown site is class 2;
- every registry entry with a host has a class.

## Step 2: one shared deny list

**Today** there are three separate rules:
- Pitch refuses Wikipedia (`proposals/facts.py`, `off_page`);
- gap search has its own `NEVER` list (`ingest/refresh/gap_search.py`);
- Scout has nothing.

**New file** `backend/app/core/untrusted.py` holds one list and two checks. The list: LinkedIn, Facebook, Instagram,
Twitter, X, YouTube, Wikipedia, and the aggregators #480 found outside the registry (zaubacorp, tofler,
sustainabilityreports). The checks are "is this URL untrusted" and "is this Wikipedia". It goes in `core/` because
both Pitch and Import use it.

**Changes:**
- Pitch's `off_page` refuses any untrusted host; Wikipedia keeps its own message.
- Gap search uses the shared check, and `NEVER` is deleted.
- The classifier's rule 2 uses it.

**Tests:**
- new `tests/test_untrusted.py`: subdomains match, look-alike names don't;
- one new case in `tests/test_proposal_facts.py`: a LinkedIn fact is refused;
- `tests/test_gap_search.py` passes unchanged.

## Step 3: stamp the class on every finding

- **`research/finding_types.py`:** findings get an optional `source_class` field, described as set by Sangam.
- **`research/draft.py`:**
  - The draft remembers the organisation's own domain.
  - When findings are recorded, every finding's class is set from its URL. Anything the model sent is overwritten.
  - The domain comes from the identity finding's website. Once it's known, earlier findings are re-stamped.
- **`tools/catalog_tools.py`** (`research_goals`): fills the domain from the catalog's saved website when there is one.
- **`refresh/delta.py`:** the refresh path saves findings too, so it stamps them as well.

**Tests** (new `tests/test_source_class_stamp.py`):
- a model-sent class is overwritten;
- the funder's own site gets class 2;
- earlier findings are re-stamped once the website arrives;
- a stamped row still passes save validation;
- refresh findings are stamped.

## Step 4: the class 3 rules

All in the existing save and merge path:

- **`research/source_guards.py`:**
  - adds a "claimed" check: class 3, or an NGO finding already tiered claimed;
  - refuses a Wikipedia finding for a money concept (CSR year, CSR spend, programme spend, partner, eligibility);
  - refuses a Wikipedia identity finding that sets anything beyond name, founded year, parent and aliases;
  - at promotion, holds back every class 3 funder finding (today only Give.do and GuideStar).
- **`research/contract.py`** (`unanswered`): ignores claimed findings, so the field stays open and the save is refused
  until there's an official finding or a gap.
- **`research/draft.py`** (`answered`): a claimed finding never closes a gap. Without this, recording the claimed fact
  would delete the honest gap beside it.
- **`brief.py`** (`merge_findings` strength): class ranks first, so an official copy replaces a claimed one across
  runs and days.
- **`research/coverage.py`** (`compute`): a year with only claimed findings shows "claimed", not "found".

**Tests** (new `tests/test_source_class_rules.py`):
- Wikipedia CSR spend is refused;
- Wikipedia founded year is allowed, and Wikipedia CIN is refused;
- an aggregator-only CSR spend year is still listed as unanswered;
- with a gap added, it's answered and both are kept;
- the official copy wins the merge, in either order;
- coverage shows "claimed";
- a class 3 funder finding is held at promotion;
- the existing NGO aggregator rule is unchanged.

## Step 5: the review card label

**Today**, in `catalog/review.py`, `tag()` marks a funder finding confirmed if it's a staff file, a `.gov.in` /
`.nic.in` site or any PDF, and self-reported otherwise.

**After:**
- The NGO path (from `evidence_tier`) and the registry path don't change.
- For everything else, the label comes from the class:
  - 1 → confirmed;
  - 2 → confirmed, but a staff sheet → self-reported;
  - 3 → **claimed**.
- Old rows without a stored class get it computed on the fly, so old Wikipedia facts show as claimed with no data
  change.

**Frontend:**
- `features/ingest/lib/types.ts` gains the "claimed" tag.
- `components/ReviewFields.tsx` shows it with an existing chip style.
- The design system's Import page gets the same change, in the same PR.

**Tests:** extend `tests/test_ingest.py::test_the_tag_follows_the_source`:
- the funder's own web page → confirmed;
- an aggregator PDF → claimed;
- an old Wikipedia row → claimed;
- a staff sheet → self-reported;
- an NGO evidenced finding → confirmed.

`ReviewCard.test.tsx` checks that the "Claimed" label shows.

## Step 6: tell Scout, update docs

- **`funder-intake-research/SKILL.md`:** "never cite aggregators" becomes: aggregators, news and Wikipedia are leads; a
  value from them is claimed and doesn't answer the field; find the filing or the funder's report, or record a gap
  naming what you read.
- **`prompts/entity_researcher.md`:** one line saying Sangam sets the class and Wikipedia never backs money.
- **`docs/ARCHITECTURE.md`:** one paragraph. **`docs/CHANGELOG.md`:** one line.

Before the PR:
- the backend tests, ruff, and the frontend lint, tests and build;
- `/code-review` and `/security-review`;
- `make wiki-update` only with approval (it costs money).

## Step 7: prove it works (after merge, needs approval)

1. **Baseline:** the 27 Nov batch (free, but mixed with PR #510) or a fresh run of the same 50 on `master` (~$60).
2. **The 50:** Indian CSR funders from that batch.
3. **After deploy:** run the same 50 again (~$60).
4. **Compare** in Langfuse:

| Measure | Before | Pass if |
|---|---|---|
| Runs leaning on a weak source | 37 / 163 | falls |
| CSR spend found from class 1/2 | 108 / 175 | rises |
| Completeness | 2.8 / 5 | rises |
| Money facts backed only by class 3 | ? | 0 |
| Wikipedia money facts | ? | 0 |
| Gaps per funder | ? | no big rise |
| Cost per funder / minutes | ~$1.19 / 7.5 | about the same |

5. Post the table on #512. Score with #448's answer sheet once it exists.

---

## Files touched

| File | Step | Change |
|---|---|---|
| `ingest/research/source_class.py` | 1 | **new**: the classifier |
| `ingest/data/sources/*.json`, `ingest/reading/registry.py` | 1 | class per entry |
| `core/untrusted.py` | 2 | **new**: the deny list |
| `proposals/facts.py`, `ingest/refresh/gap_search.py` | 2 | use the deny list |
| `ingest/research/finding_types.py` | 3 | `source_class` field |
| `ingest/research/draft.py` | 3, 4 | stamp the class; gaps not closed by claimed |
| `ingest/tools/catalog_tools.py`, `ingest/refresh/delta.py` | 3 | domain and stamping |
| `ingest/research/source_guards.py` | 4 | claimed check, Wikipedia rules, promotion hold |
| `ingest/research/contract.py`, `ingest/brief.py`, `ingest/research/coverage.py` | 4 | claimed doesn't count |
| `ingest/catalog/review.py` | 5 | label from the class |
| `frontend/features/ingest/` and the design system | 5 | "Claimed" label |
| `SKILL.md`, `entity_researcher.md`, `ARCHITECTURE.md`, `CHANGELOG.md` | 6 | text |

## Not in this PR

- M2: other funder types and #494's bulk tables.
- Claimed values in funder profiles and Funder Match (needs a migration).
- Rewriting `docs/entities/*.md`; #448's answer sheet.
