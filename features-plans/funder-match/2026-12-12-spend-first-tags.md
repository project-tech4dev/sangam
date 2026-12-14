# Spend-first funder tags

Status: draft, 2026-12-12, for sign-off. Branch `fix/clause-tags`, issue #590.

## Why

A funder's themes come from two kinds of evidence. Filings (MCA CSR, IATI, IRS 990-PF) record what was spent, line
by line. Research reads the funder's site and reports, which often copy the CSR policy's full Schedule VII list.
Today both write `funder_tags`, and Funder Match unions every tag with every line's theme, with no floor. A policy
list therefore reads as focus.

Measured on production (MCA clauses, research tag vs filed spend):

| | Pairs | Funders |
|---|---|---|
| Research and filings agree | 1,920 | 878 |
| Research tag, filed spend under 5% | 503 | 345 |
| Research only, no filed line on that clause | 224 | 186 |
| Filed, research missed it | 743 | 446 |

IATI: 155 agree, 39 contradicted, 158 research only. 990: 83 agree, 8 contradicted, 137 research only.
Research activity lines sit almost entirely on filed funders: 62,248 of ~66.5k lines. Every one has a fiscal year;
51,487 fall in a year the funder filed, 10,766 in a year it did not. 3,657 funders file MCA, 146 IATI, 331 990-PF;
only one files two of them.

## Rule

**Filings decide where they can see; research fills where they can't.** A research tag a filing contradicts is kept,
marked `stated`, so a profile can say "stated, not spent", but it earns no theme points.

## Approaches

1. **Spend share, in the retag (chosen).** `funder_data/themes.py` already rewrites a funder's inferred tags from its
   lines. It moves from line counts to amounts, drops research lines where a filing covers that year, and marks
   contradicted research tags `stated`. Match reads `stated` as absent. One place decides; Match stays a reader.
2. **Decide in Match at read time.** Compute the filed share in `repositories/matching.py` and ignore contradicted
   tags there. No migration, but every other reader of `funder_tags` (profiles, Ask, Registry) still shows the policy
   list as focus, and the rule lives in two places.
3. **Drop contradicted research tags.** Simplest, but loses what the funder says it cares about, which is real
   signal for a fundraiser and for a funder whose filing is partial. Rejected by the user.

## What changes

1. **Filed lines decide, by amount.** Lines from `mca_csr`, `iati_d_portal` and `irs990pf` are filed. A theme or
   clause is kept at 5% of the funder's themed spend. Per funder, the share is by amount when every themed line has
   one and by line count otherwise, so ₹ and counts never mix. A research line counts only for a fiscal year with no
   **complete** filing (MCA) from that funder: an MCA year is the funder's whole record, while an IATI or 990 year is
   not (below). Research lines in MCA years stop counting for tags; they are not deleted. Match's `RANK` puts every
   filed source ahead of research (990-PF used to tie with research), which also moves which lines geography reads
   (#612).
2. **Opaque lines count toward nothing.** They stay out of the share's base:
   - MCA lines with no clause (5,803 lines, ₹12,371 cr, 7%; ₹3,644 cr of it to government relief funds).
   - IATI "no fit" lines (4,347, mostly infrastructure loans), already excluded today.
   - 990 unrestricted grants. Where the grantee is a Sangam org with tags, the line takes the grantee's themes.
     Today that is 5 lines (₹3 cr), so this is plumbing for later, not a fix now.
3. **Re-classify the 990 "no fit" lines.** 755 India lines (₹431 cr) are marked no fit, and some are plainly
   themed ("Health, education, rural development"). A one-off pass with `UTILITY_MODEL` over the partner name and
   purpose text, same classifier as the rest. Cost is under a dollar; it runs in production only with a go.
4. **A `stated` role.** A migration widens `funder_tags.role`'s CHECK to `('primary','secondary','stated')`. The
   retag sets `stated` on a research-owned tag (`sangam-import` and the older backfill taggers) when the funder's
   filing is solid and the tag has under 5% of its filed India spend, 0% included. Any filed source judges: one list,
   `FILED_SOURCES` (`mca_csr`, `iati_d_portal`, `irs990pf` today), so a new filed source joins by being added there.
   A filed line backs a tag when they share a Schedule VII clause (the tag's through `tag_links`, the line's from its
   clause or its theme) or the line's theme is the tag, its ancestor or its descendant. It
   restores the tag's earlier role when spend later backs it; the earlier role is kept in `note`. Never touched:
   staff tags, the retag's own tags, and a tag with no clause path (a sub-theme with no `tag_links` row, a `domain`),
   which filings cannot judge.
   - A thin filing judges nothing: the funder needs 3 or more themed filed lines carrying at least half its filed
     India spend, or its research tags stand as they are. Today that judges 3,520 of 3,657 MCA funders, 64 of 146
     IATI funders and 46 of 318 990-PF funders with India lines; the 990 re-classification will move some more in.
   - **Complete and partial filings.** MCA is complete: an Indian company files every CSR project, so its lines alone
     judge. IATI and 990-PF are partial (IATI is what the funder chose to publish; a 990 grant is often unrestricted),
     so for them the evidence is a pool: the filed lines, plus research grant lines of any year, plus the themes of a
     linked partner org on a line that has no theme of its own. The thin-filing rule applies to that pool.
   - **Partner links.** `promote.link_partner_lines` also links named `kind='spend'` lines (all IATI spend lines
     carry a partner name and none link today). Batch linking before a large NGO import is #630; after one, the order
     is link, retag, `make match`.
5. **Funder Match.** `matching.py` drops `stated` tags from the theme set and from `sub_theme_count`, and its
   line union reads the same filed-first lines, so a `stated` tag cannot come back through a research line in a
   filed year. A funder's theme points then come from what it spent.
6. **Population and lens tags** stay research's; filings carry no population.
7. **Readers.** Every reader types `role` as a plain string, so nothing breaks on the new value. Per reader:
   - `repositories/funders.py` `focus_sectors`: excludes `stated` (it is the "focus" list).
   - Registry tag filter and profile tags (`public_sql.entity_tags`, `profile_facts`): pass through, sorted after
     `secondary`. The funder does say it works there. A "stated, not spent" label is a UI change and gets a mock
     first.
   - Ask's catalog: `role` values gain `stated`, with a note that it is a stated interest filings do not back.
   - `funder_data/sectors.py`, `expectations.py`, `undo.py`: no change (they key on `tagged_by`, not role).
8. **Already in the tree.** `writer.py` stops research from taking over a retag-owned clause row; research takes over
   only a `sectors.py` placeholder. That keeps spend's rows spend's; `stated` covers research's own rows.

## Calls for sign-off

- 5% of themed **spend** is the floor (today it is 5% of lines).
- Every filed source can mark a tag `stated`, under one thin-filing rule (decided 2026-12-12). MCA judges alone; IATI
  and 990-PF judge from a pool with research grant lines and partner themes.
- Research activity lines on a filed year are ignored for tags, not deleted.
- A thin filing (under 3 themed filed lines, or under half the spend themed) leaves research to decide.
- Where Sangam holds no filing, or a year with none, research counts in full, as today.

## Deploy

1. Migration (`role` CHECK).
2. Deploy.
3. Production dry run: `--steps retag` without `--apply`, which prints tags kept, added, made `stated`, restored.
4. The 990 re-classification, with a go (LLM spend).
5. `--steps retag --apply`, then `make match` so saved runs read the new tags.

Rollback: set each `stated` row back to the role kept in its `note`; the migration can stay.

## Tests

Unit: `tag_plan` by amount and by count, the research-year rule, `stated` set and restored, staff tags and tags with
no clause path untouched, an IATI line backing a tag by theme, a thin filing judging nothing, opaque lines out of the base. Match: a `stated` tag whose
theme also sits on a research line in a filed year does not reach the theme set. Integration: the migration, `LINE_THEMES` binds, Match ignores a `stated` tag. CHANGELOG line under
#590; ARCHITECTURE notes the rule in the funder-tags section.
