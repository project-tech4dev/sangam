# Import: source classes enforced in code

Design for #512 (M1: Indian CSR funders). Builds on #492 (the three classes), PR #493 (funder types) and PR #496
(record as it goes). Unblocks #437 (source floor per field) and #443 (every dossier value shows its source).

## 1. Problem

Scout's source order and "never cite an aggregator" live only in `funder-intake-research/SKILL.md`. No code checks
them, so a fact from Wikipedia or an aggregator closes a field exactly as an official filing does, and the researcher
stops at the easy source.

The 27–28 Nov funder-pool batch (Langfuse, production):
- 37 of 163 judged runs leaned on a weak source;
- CSR obligation and spend per year was found in 108 of 175 runs;
- completeness averaged 2.8 / 5;
- one funder's CIN came from an aggregator.

`docs/entities/` holds Wikipedia facts at medium or high confidence for Coal India, Tata Trusts, ONGC and Infosys
Foundation.

## 2. The idea

Every finding carries a **source class**, decided by code from its URL, never by the model.

| Class | Meaning | Examples | Answers a field? |
|---|---|---|---|
| 1 | filed or officially published | csr.gov.in, mca.gov.in, any `.gov.in` / `.nic.in`, NSE/BSE filings | yes |
| 2 | the organisation's own publication | the funder's site and PDFs, a grantee's report, a staff sheet | yes |
| 3 | third party | indiacsr.in, Give.do, GuideStar, zaubacorp, news, LinkedIn, Wikipedia | **no: claimed** |

A class 3 value is **kept**, with its source named, but it does not answer its field. The researcher must find the
value in class 1 or 2, or record a gap naming what it read. An official copy found later replaces the claimed one.

**Wikipedia** is class 3 with one extra rule:
- it never supports a money field (CSR obligation and spend, programme spend, partners, eligibility);
- it may stand, as claimed, only for name, founded year, parent and aliases;
- the researcher may still read it to find the report it cites.

## 3. Flow: today and after

```
                       TODAY                                AFTER
read a page            registry: may Sangam read it?        unchanged (access is not trust)

record_findings        shape checked only                   + code stamps source_class on every finding;
                                                              a class the model sends is overwritten

save_research          any finding answers its field         claimed findings do not answer their field:
                       (Wikipedia's too); an open field       the save gives it a not_reached gap naming the
                       becomes a not_reached gap (#531)       third-party source; a later run looks again
                       a finding deletes its gap             a claimed finding never deletes its gap
                       aggregator → claimed, NGOs only       + Wikipedia money refused, funders too

merge across runs      stronger tier / confidence wins       source class ranks first: official beats claimed

coverage view          found / not stated / blocked          + "claimed"

review card            staff file, .gov.in or any PDF        from the class: 1 and 2 confirmed (staff sheet
                       = confirmed; else self_reported        self_reported), 3 claimed

promote to tables      holds Give.do / GuideStar only        holds every class 3 funder fact
```

### How a URL gets its class (first match wins)

1. a private Sangam URL (staff sheet, Doc Vault) → 2
2. host on the shared deny list, or on its news list (national news sites) → 3
3. host has registry entries with `source_class` → the weakest of them (a trusted entry never vouches for an
   aggregator sharing its host)
4. host ends `.gov.in` or `.nic.in` → 1 (so a PSU's own `.gov.in` site stays 1)
5. host is the funder's own domain or its parent company's, or a subdomain → 2
6. anything else → 3; but a `partner` finding from an unknown host is 2 (the recipient's own report)

Trust is earned. The registry lists no national news site, so a looser default would let a news article or a blog
answer a field. The parent's domain is there because a foundation's CSR spend is often only in its parent
company's annual report. The own domains come from the catalog (`funders.website`, and the parent's through
`parent_id`), or from the identity finding's `website` during the run; findings recorded before it was known are
re-stamped.

### One deny list

Today the rules are split:
- Pitch refuses Wikipedia (`proposals/facts.py`, `off_page`);
- gap search has its own `NEVER` list (`ingest/refresh/gap_search.py`);
- Import has nothing.

They become one list in `app/core/untrusted.py`: LinkedIn, Facebook, Instagram, Twitter, X, YouTube, Wikipedia,
and the aggregators #480 found outside the registry (zaubacorp, tofler, sustainabilityreports).

Each agent reads the list in its own way:
- Pitch refuses a fact from any listed host;
- gap search never picks one;
- Import classes it 3.

### Example

```
Run 1   indiacsr.in: "Coal India CSR spend FY24 ₹500 cr"  → class 3, saved as claimed
        save_research                                     → field still open, so the save writes a not_reached
                                                            gap: "only a third-party source states it (indiacsr.in)"
        (or) Scout read the annual report and csr.gov.in  → its own gap "read; not stated"; claimed ₹500 cr kept
Run 2   top-up reads the annual report, CSR annexure: "₹517 cr"
                                                          → class 2, replaces the claimed copy, field answered
```

## 4. Decisions

| Question | Decision | Why |
|---|---|---|
| A value found only in class 3 | claimed, field stays open (follows #492, not the skill's "never cite") | keeps the lead for staff and sends a later run to the filing; refusing loses the lead, labelling only changes nothing |
| How a claimed-only field is followed up | the save writes it a `not_reached` gap (PR #531 removed save refusals: 58 of 60 sampled refusals only bought an unchecked gap) | the push to the filing comes from the next run, not a refusal in this one |
| An unknown host | class 3, except for a `partner` finding (2) | news and blogs cannot be listed in advance; a grantee's own report naming its funder is evidence of the grant |
| Claimed values in the funder profile and Funder Match | held at promotion | the funder tables have no claimed marker; adding one is a migration (later) |
| Old Wikipedia findings | class computed when shown | retags them with no data write |
| The NGO path that tags from `evidence_tier` | unchanged; the class 3 rules apply to funder findings only (M1) | for an NGO, a sentence on its own web page is tier `claimed`, so reusing that tier as "not found" would empty nearly every NGO field |
| The source order itself | stays data: the skill and registry | other funder types arrive as #492's registry entries (M2) |

**Open, for review:**
1. Recipient reports and staff sheets are class 2, with the staff sheet labelled self-reported, below public
   sources (the issue's proposal).
2. The pilot baseline: the 27 Nov batch (free, but it predates PR #510's link fix) or a fresh run of the same 50
   on `master` (~$60).
3. Does a claimed-only field start a top-up by itself? Since #531, a gap the save wrote (`not_reached`,
   "Not recorded by the researcher.") waits for a run started for something else (`saved.worth_a_run`).
   Recommended: yes for claimed-only fields. Their gap names the third-party source, so `worth_a_run` counts it:
   a claimed CSR spend is worth a run, an untouched `lenses` field is not. The cost is more top-ups.

## 5. What changes, by area

| Area | Files |
|---|---|
| Classes | new `ingest/research/source_class.py`; `source_class` on every entry in `ingest/data/sources/*.json`, checked at load by `ingest/reading/registry.py` |
| Deny list | new `core/untrusted.py`; `proposals/facts.py` and `ingest/refresh/gap_search.py` read it |
| Stamping | `ingest/research/finding_types.py`, `ingest/research/draft.py`, `ingest/tools/catalog_tools.py`, `ingest/refresh/delta.py` |
| Rules | `ingest/research/source_guards.py`, `contract.py`, `coverage.py`, `ingest/brief.py` |
| Review card | `ingest/catalog/review.py`; `frontend/features/ingest/` ("Claimed" label); Sangam Design System v2, Import page |
| Researcher | `funder-intake-research/SKILL.md`, `prompts/entity_researcher.md` |

No migration and no new dependency.

## 6. How we will know it works

Unit tests prove the rules. Whether Scout researches better needs a real run (each one is approved first, since it
costs money):

- **The run:** 50 Indian CSR funders from the 27 Nov batch, before and after.
- **Where the numbers come from:** Langfuse production, filtered by environment (pool rows have no trace name).

| Measure | Before | Pass if |
|---|---|---|
| Judged runs leaning on a weak source | 37 / 163 | falls |
| CSR obligation and spend per year found from class 1 or 2 | 108 / 175 | rises |
| Completeness | 2.8 / 5 | rises |
| Money fields backed only by class 3 | not measured | 0 |
| Wikipedia money facts | not measured | 0 |
| Gaps per funder | measure | no large rise (giving up instead of searching) |
| CSR spend left claimed although an official copy was readable | measure | low; else add the host to the registry |
| Funders not created because their identity is claimed-only | measure | low |
| Cost per funder / minutes per researcher | ~$1.19 / 7.5 | about the same |

Once #448's answer sheet exists, the same runs are scored right / wrong / missed / made up, so that more facts found
is not bought with wrong ones.

## 7. Not in scope

- M2: per-type source orders for other funder types, and #494's bulk tables as class 1.
- Saving class 3 facts to the funder tables, marked as weak: planned in §8, for a follow-up PR.
- Rewriting `docs/entities/*.md`; #448's answer sheet; failed page reads (#480, PR #510).

## 8. Next: save third-party facts to the funder tables, marked as weak

This PR holds every class 3 funder fact back at Save. Testing showed the cost: a funder whose identity came only from
third parties is not created at all (Bharat Electronics Limited), and details only a register or news site gives, such as
a founded year or a CIN, never reach the profile. The next step keeps those facts, but marks them so that nothing treats
them as confirmed.

**How a fact is marked.**
- Every funder table that promotion writes a fact into gets one nullable column, `source_class` (1, 2 or 3), the same
  value the finding already carries: `funder_csr_years`, `funder_activity`, `funder_locations`, `programs`, `metrics`,
  `contacts`, `documents`, `rfps`. One column with one meaning, so the profile, Funder Match, Ask and the coming checks
  (#437, #443) all read the same thing. `NULL` means written before this change.
- `funders` is one row built from many identity facts, so a single class does not fit it. It gets `claimed_fields`
  (jsonb): each identity field that only a class 3 source gave, with that source's host, for example
  `{"founded_year": "finanvo.in"}`.
- The funder's name is always written, whatever its class, so a funder is never lost because only third parties name
  it. This resolves the review point that such funders could not be promoted at all.

**What promotion does.**
- A class 3 funder fact is written with `source_class = 3`, no longer held back.
- The Wikipedia rules stay: never a money field; for identity only name, founded year, parent and aliases.
- **The stronger value wins.** A class 1 or 2 value replaces a class 3 one for the same fact; a class 3 value never
  replaces a class 1 or 2 one. Between values of the same class, today's rules apply.

**What readers do with class 3.**

| Reader | Treatment |
|---|---|
| Funder profile | Shows the value with a "Third party · unverified" label and its source |
| Funder Match | Counts a class 3 value as unknown, so it never raises or lowers a score |
| Coverage, completeness | Counts it as "third-party only", not found, so a weak source never closes a gap |
| Ask Sangam | `source_class` is added to the SQL catalog with a caveat: 3 means a third party states it |

So #512's acceptance rule becomes: no money field is **scored or counted as found** on a class 3 source alone (it may be
stored, marked).

**Not in this step:** marking values already in the funder tables (a one-off backfill from their `source_url`, later);
NGO tables, which already rank by `evidence_tier`.

**How we will know it works:** the same 50-funder run. Funders created rises (none lost for a third-party identity);
profile fields filled rises; scored completeness and Funder Match scores do not change from class 3 values alone.

## 9. Fixes from testing, before §8

Testing on 2–3 Dec (EdelGive, Mariwala, BEL) found one wrong class and no way to measure a change. Kept to the smallest
steps that fix them; §8 waits for the eval below.

**1. A funder's file host is its own source (this PR).**
- *Problem:* EdelGive links its annual reports from `edelgive.org/media-2`, but the PDFs sit on Webflow's file host,
  `cdn.prod.website-files.com`. `classify()` sees an unknown host, so 49 facts from EdelGive's own reports are class 3
  and held (only partner lines, class 2 by their own rule, got through). Azim Premji's CSR policy on its own S3 bucket
  would be held the same way.
- *Fix:* a short list of file hosts (`cdn.prod.website-files.com`, `*.s3.amazonaws.com`, `static.wixstatic.com`,
  `drive.google.com`) is read as the funder's own source, class 2, as a partner line's unknown host already is.
- *Why now:* a bug in this PR's own rule, a few lines and a test.
- *Not now:* classing a file by the page that linked it is more exact but needs links tracked between pages; only if
  the eval shows the host list lets weak sources through.

**2. A small source-class eval (this PR or right after).**
- *Problem:* each version was judged on one run (rows 1809, 1810, 1811), and runs vary more than the change.
- *What:* three funders (EdelGive, Mariwala, BEL) in `make evals TAG=import`, each checking that its own reports are
  not Claimed, that no field is answered by a third party alone, and its cost. Each version runs three times.
- *Why now:* every later choice, including the note below and §8, needs it.

**3. The note as a step, not information (small).**
- *Problem:* in row 1811 the `record_findings` note fired ("Only a third party states these… founded_year from
  bridgespan.org") and the researcher read nothing more.
- *What:* reword it as a task to do before saving: look the field up on the funder's own site or a filing, or record a
  gap naming what was read.
- *Not now:* a save that sends the researcher back in code, which #531's no-refusal rule rules out.

**Order:** 1, then 2, then 3; then §8, if the eval shows it is worth it.

**Left out on purpose:** checking that a quote contains its value (a separate issue).
