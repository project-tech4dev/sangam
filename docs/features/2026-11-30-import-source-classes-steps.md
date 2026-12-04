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
                    → contract.unanswered()     Step 4: claimed does not answer the field, so the save
                                                        writes it a gap (PR #531: saves no longer refuse)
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
| Value found only in class 3 | Saved as claimed and does not answer its field (agreed, option A). Since PR #531 the save never refuses: the field gets a `not_reached` gap, and a later run looks for the official source |
| Does a claimed-only field start a top-up by itself? | **Open.** Recommended yes: its gap says "only a third-party source states it", not `UNRECORDED`, so `saved.worth_a_run` counts it. A claimed CSR spend is worth a run; an untouched `lenses` field is not |
| Staff sheet, grantee report | Class 2; a staff sheet is labelled self-reported (**confirm with siddhant3030**) |
| Claimed values in profiles / Funder Match | No, held at promotion (would need a migration; later) |
| Unknown website | Class 3: trust is earned (official, the funder's or its parent's own site, or a registry entry). The registry lists no national news site, so "unknown = 2" would let Economic Times or a blog count as found. Exception: a `partner` finding from an unknown host is 2, a recipient's own report |
| Old Wikipedia facts | Class computed when shown; no database write |
| Which findings the class 3 rules apply to | Funder findings only (M1). Every finding is stamped, but an NGO's findings keep their `evidence_tier` path: for an NGO "a sentence on a web page is claimed" even on its own site, so treating tier `claimed` as not found would empty nearly every NGO field |
| News | National news hosts go in a `NEWS_HOSTS` list beside the deny list: always class 3, never the partner exception. Gap search skips them; Pitch keeps refusing only the deny list |

---

## Step 1: the classifier and the registry field

**New file** `backend/app/ingest/research/source_class.py`: a `SourceClass` enum (1, 2, 3) and a function
`classify(url, own_domains)` that returns the class. `own_domains` is the funder's website and its parent's.
Rules, first match wins:

1. a private Sangam URL (`sangam.invalid`: staff sheet, Doc Vault) → 2
2. host on the shared deny list or the news list (`core/untrusted.py`, built here; Step 2 wires it into Pitch and
   gap search) → 3. The news list: indiatimes.com, business-standard.com, livemint.com, thehindu.com,
   thehindubusinessline.com, hindustantimes.com, financialexpress.com, moneycontrol.com, ndtv.com,
   indianexpress.com, news18.com, deccanherald.com, yourstory.com
3. host has registry entries with a class → the weakest of them, so a trusted entry never vouches for an
   aggregator on the same host
4. host ends `.gov.in` or `.nic.in` → 1
5. host is one of `own_domains` or a subdomain (ignoring case and `www.`) → 2
6. anything else → 3

Rule 6 is strict on purpose: the registry lists no national news site, so a default of 2 would let a news article
or a blog answer a field. The parent's website is in rule 5 because a foundation's CSR spend is often only in its
parent company's annual report (Axis Bank Foundation's is on axisbank.com).

**Registry** (`backend/app/ingest/data/sources/*.json`, loaded by `reading/registry.py`): every entry gets a
`source_class`.
- **1:** government hosts, NSE and BSE filings.
- **3:** aggregators, media, Give.do, GuideStar, Dataful, CSRBox, LinkedIn, X and Facebook.
- **None:** entries with no host.

The registry's startup self-check fails if an entry with a host has no class.

**Tests** (new `tests/test_source_class.py`):
- one case for each rule;
- a PSU on `.gov.in` stays class 1;
- `cdn.iocl.com` and `WWW.IOCL.com` match the own domain `iocl.com`; the parent's domain matches too;
- an unknown site is class 3, and so is an Economic Times page;
- a staff sheet and a Doc Vault URL are class 2;
- the weakest class wins on a shared host;
- the deny list matches subdomains but not look-alikes;
- every registry entry with a host has a class;
- the self-check refuses a missing or invalid class.

## Step 2: one shared deny list

**Today** there are three separate rules:
- Pitch refuses Wikipedia (`proposals/facts.py`, `off_page`);
- gap search has its own `NEVER` list (`ingest/refresh/gap_search.py`);
- Scout has nothing.

`backend/app/core/untrusted.py` already exists from Step 1, with the list (LinkedIn, Facebook, Instagram, Twitter,
X, YouTube, Wikipedia, and the aggregators #480 found outside the registry: zaubacorp, tofler,
sustainabilityreports) and the check "is this URL untrusted". This step adds "is this Wikipedia", which was held back
in Step 1 because nothing called it yet (R6). It lives in `core/` because both Pitch and Import use it.

**Changes:**
- Pitch's `off_page` refuses any untrusted host; Wikipedia keeps its own message.
- Gap search uses the shared check plus the news list (its prompt already says "skip news coverage"), and `NEVER`
  is deleted.
- The classifier's rule 2 uses it.

**Tests:**
- new `tests/test_untrusted.py`: subdomains match, look-alike names don't;
- one new case in `tests/test_proposal_facts.py`: a LinkedIn fact is refused;
- `tests/test_gap_search.py` passes unchanged.

## Step 3: stamp the class on every finding

- **`research/finding_types.py`:** findings get an optional `source_class` field, described as set by Sangam.
- **`research/draft.py`:**
  - The draft holds `own_domains`.
  - When findings are recorded, every finding's class is set with `classify(url, own_domains)`, and anything the
    model sent is overwritten. A `partner` finding whose class came from rule 6 is set to 2 (news is caught by
    rule 2 before it).
  - When an identity finding brings a website not yet known, it joins `own_domains` and every finding in the
    draft is stamped again, so a funder page recorded before the website was known ends at 2.
- **One loader, `own_domains(conn, name)`**, beside `classify` in `source_class.py`: the funder's `website` and
  its parent's through `funders.parent_id`, plus the latest saved research's website. Both callers below use it,
  so a tool never imports a refresh module or the reverse (R1).
- **`tools/catalog_tools.py`** (`research_goals`): sets the draft's `own_domains` with it.
- **`refresh/delta.py`:** the refresh path saves findings too, so it stamps them with the same loader.

**Tests** (new `tests/test_source_class_stamp.py`):
- a model-sent class is overwritten;
- an aggregator finding gets 3, a `.gov.in` finding 1, a funder's own page 2, a news page 3;
- a page recorded before the identity website arrives is re-stamped to 2;
- a parent company's annual report is 2 when `research_goals` loaded the parent's website;
- a partner finding from an unknown NGO site is 2;
- a stamped row still passes save validation;
- refresh findings are stamped.

## Step 4: the class 3 rules

All in the existing save and merge path, and for **funder findings only** (§3):

- **`research/source_guards.py`:**
  - adds a "claimed" check: a funder finding with class 3. Not `evidence_tier == "claimed"`: that is every NGO
    web-page fact, and NGOs keep their own path;
  - refuses a Wikipedia finding for a money concept (CSR year, CSR spend, programme spend, partner, eligibility);
  - refuses a Wikipedia identity finding that sets anything beyond name, founded year, parent and aliases;
  - at promotion, holds back every class 3 funder finding (today only Give.do and GuideStar).
- **`research/contract.py`** (`unanswered`): ignores claimed findings, so the field counts as open. Since PR #531 the
  save does not refuse: it turns each open field into a `not_reached` gap (`Hole.gaps()`). A field whose only
  findings are claimed gets its own `detail` ("Only a third-party source states it: <host>") instead of `UNRECORDED`,
  so `written_by_save` is false for it and `saved.worth_a_run` sends a top-up for it (if the open question in §3 is
  answered yes).
- **`research/draft.py`** (`answered`): a claimed finding never closes a gap. Without this, recording the claimed fact
  would delete the honest gap beside it.
- **`brief.py`** (`merge_findings` strength): class ranks first, so an official copy replaces a claimed one across
  runs and days.
- **`research/coverage.py`** (`compute`): a year with only claimed findings shows "claimed", not "found".

**Tests** (new `tests/test_source_class_rules.py`):
- Wikipedia CSR spend is refused;
- Wikipedia founded year is allowed, and Wikipedia CIN is refused;
- an aggregator-only CSR spend year is listed by `unanswered`, and the save writes it a `not_reached` gap naming
  the third-party source, which `written_by_save` does not match;
- with a gap Scout recorded itself, it's answered and both are kept;
- the official copy wins the merge, in either order;
- coverage shows "claimed";
- a class 3 funder finding is held at promotion;
- an NGO finding from its own site with tier `claimed` still answers its field (NGO path unchanged);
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
- Old rows without a stored class get it computed on the fly, with the row's identity website as the own domain,
  so old Wikipedia facts show as claimed with no data change.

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
| CSR spend left claimed although an official copy was readable | measure | low; else add the host to the registry |
| Funders not created because their identity is claimed-only | measure | low; each one is a source to add or a funder to research again |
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
| `ingest/research/source_class.py` | 1, 3 | **new**: the classifier; Step 3 adds the `own_domains` loader |
| `ingest/data/sources/*.json`, `ingest/reading/registry.py` | 1 | class per entry |
| `core/untrusted.py` | 1, 2 | **new**: the deny list and news list; Step 2 adds `is_wikipedia` |
| `proposals/facts.py`, `ingest/refresh/gap_search.py` | 2 | use the deny list |
| `ingest/research/finding_types.py` | 3 | `source_class` field |
| `ingest/research/draft.py` | 3, 4 | own domains, stamp and re-stamp; gaps not closed by claimed |
| `ingest/tools/catalog_tools.py` | 3 | `research_goals` loads the funder's and parent's websites |
| `ingest/refresh/delta.py` | 3 | stamp refresh findings |
| `ingest/research/source_guards.py` | 4 | claimed check, Wikipedia rules, promotion hold |
| `ingest/research/contract.py`, `ingest/brief.py`, `ingest/research/coverage.py` | 4 | claimed doesn't count |
| `ingest/catalog/review.py` | 5 | label from the class |
| `frontend/features/ingest/` and the design system | 5 | "Claimed" label |
| `SKILL.md`, `entity_researcher.md`, `ARCHITECTURE.md`, `CHANGELOG.md` | 6 | text |

## Not in this PR

- M2: other funder types and #494's bulk tables.
- Claimed values in funder profiles and Funder Match (needs a migration): planned below as Step 8, a follow-up PR.
- Rewriting `docs/entities/*.md`; #448's answer sheet.

## Step 8 (follow-up PR): save class 3 facts, marked as weak

The design is §8 of `2026-11-30-import-source-classes.md`. Steps, each with its tests:

1. **Migration** (`db/migrations/00NN_source_class.sql`, additive): `source_class smallint CHECK (source_class IN (1, 2, 3))`,
   nullable, on `funder_csr_years`, `funder_activity`, `funder_locations`, `programs`, `metrics`, `contacts`,
   `documents`, `rfps`; `claimed_fields jsonb` on `funders`. RLS unchanged.
2. **Promotion** (`catalog/promote*.py`, `writer_funder.py`): stop holding class 3 funder facts in
   `source_guards.hold_at_promote` (keep the Wikipedia rules); write each fact's `source_class`; fill
   `claimed_fields` from identity fields only class 3 gave; always write the name.
   Tests: a third-party-only identity creates the funder; a class 3 CSR year is written with 3.
3. **Stronger wins** (the writers' update paths): class 1 or 2 replaces class 3 for the same fact; class 3 never replaces
   1 or 2. Tests for both directions.
4. **Funder Match** (`repositories/matching.py`, `matching/rules.py`): a class 3 value is read as unknown.
   Test: a funder whose only CSR figure is class 3 scores the same as one with no figure.
5. **Coverage** (`research/coverage.py`): a class 3 value in the tables counts as "third-party only".
6. **Profile** (`repositories/profile_facts.py` and the funder profile screen): a "Third party · unverified" label with
   the source. Design system updated in the same PR.
7. **Ask** (`ask/tools/sql/catalog.py`): add the new columns, with a caveat on class 3; `test_agent_rls.py` covers them.
8. **Docs:** ARCHITECTURE §4, CHANGELOG, `make wiki-update` (approved first).

