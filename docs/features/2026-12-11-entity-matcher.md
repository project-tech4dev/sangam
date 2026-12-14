# One entity matcher: the rare-word name score

Every place Sangam asks "is this name an organisation we already hold?" now goes through one scorer in
`backend/app/ingest/catalog/matcher.py`: `name_score`, `by_name` and `pick`, plus `cin_key`. `resolve_funder` and `resolve_org`
use it after their exact, identifier and website steps. The MCA filing loader (#590) and the funder pool (`job.named`)
build on it next, so they do not each grow their own normaliser.

## Why a rare-word score

A name is cleaned into words: accents dropped, a leading `M/s` removed (a lone M or S elsewhere is kept), `&` becomes "and", spaced initials joined ("A B C" → "ABC"),
common abbreviations expanded (ENGG, CORPN, INTL…), and legal words (Ltd, Pvt, Company…) removed. Each word weighs by how
rare it is across every funder and org name and alias (IDF, cached for 10 minutes). The score is the lower of the two
names' weighted coverage, so a shared common word ("International", "Foundation") barely counts and a shared rare word
counts a lot.

Two words match when they are equal, or when both are at least 5 letters long, start with the same letter, and are 88%
alike (`rapidfuzz.fuzz.ratio`). The first-letter rule came from the org spike: without it a missing first letter matched
two different NGOs.

The score is 0 when the names carry different numbers. For funders it is also 0 when one is a foundation or trust and
the other is not, or when both name a kind of body and share none ("X Trust" and "X Foundation"): Sangam never merges a
company with its foundation, or one foundation with another. For orgs such a pair ("X" and "X Society") is scored
without the foundation words but capped just under a link, so it is proposed to a person and never linked. A name with
letters outside the Latin script is scored on trigrams alone and only proposed: the words left after dropping them say
too little.

## The decision

| Best score | Lead over the next entity | Result |
|---|---|---|
| ≥ 0.85 | ≥ 0.08, and not blocked | linked (`boilerplate`) |
| ≥ 0.40 | — | proposed to a person, top three (`trigram`) |
| below | — | none |

- **A different company is blocked.** When the query carries a CIN, a held funder whose CIN has a different industry code or
  year (`cin_key`), or a different serial in the same state, can only be proposed (`other_company`). A company that moved
  state or listed keeps its industry code and year, so it may still link.
- **One shared word is not enough.** A fuzzy match whose names share only one word beyond the generic ones (India,
  Foundation, Trust, Society...) is capped just under a link and proposed, unless the words are the same ones in the same
  order ("Acme Fdn", "Acme Foundation"). "Zenith India Foundation" and "Zenith Foundation India" can be two NGOs, and
  order is not a difference the score can see. Funders and orgs alike.
- **A fuzzy link adds no alias.** Only an exact or alias match makes the research's spelling an alias of the org.
- **A shared acronym ties.** Two entities answering to the same alias tie, the lead is 0, and the name is only proposed.
- **The method names stay.** `ingest_run_items.match_method` has a CHECK constraint (migration 0015), so a link keeps the
  name `boilerplate` and a proposal `trigram`. No migration was needed.
- `resolve_org`'s exact-name step now resolves only a name exactly one org holds.

## The spikes

Settings were tuned on one half of the labelled names and scored on the other half. The labels came from production
(pool rows with a CIN, aliases, and the review queue's accepted and rejected names). Only counts are shown here.

**Funders**

| | Today | Rare-word | Splink, self-trained | Splink, from labels |
|---|---|---|---|---|
| Wrong links (certain) | 17 | **16** | 182 | 153 |
| Correct links | 2,676 | **3,126** | 3,373 | 3,469 |
| Held for a person, should not match | 1,144 | **752** | 636 | 444 |
| Missed | 1,161 | **664** | 422 | 530 |

Splink links more, but makes about ten times as many wrong links. With the name as the only field to compare, it trusts a
shared first word, so it links sister companies in the same group. A wrong link writes one funder's money onto another;
a missed one only waits for a person. So the rare-word scorer won.

**Orgs**

The labels are the CSR-1 numbers funders gave for their partners in `funder_activity`: two spellings under one number
should match, and a name should match no other number. Those numbers are as the funders typed them, so some are noise.
The held-out half had 2,722 names: 1,770 that should match no org and 952 that should, about 263 of them an org against
its own trust or society.

| When one side is a trust or society | Correct links | Right org proposed | Missed | Wrong links | …of which different words |
|---|---|---|---|---|---|
| Kept apart (score 0) | 273 | 409 | 142 | 138 | 15 |
| Allowed to link | 288 | 452 | 102 | 150 | 34 |
| **Only proposed (chosen)** | **273** | **463** | **102** | **138** | **15** |

Allowing a link gained 15 correct links but more than doubled the wrong links between different words: it linked a short
name to the same name plus "Trust", and a club to its charitable trust. Proposing keeps the wrong links where they were
and puts the right org in front of a person for 54 more names, at the cost of about 140 more proposals to review. Most
remaining wrong links are label noise: the same words after cleaning.

## Not done here

- Word weights for orgs come mostly from funder names, because Sangam holds few orgs. A public NGO list would give NGO
  names their own weights; that is a later spike, alongside an org pool.
- The MCA loader (`funder_data/mca.py`) still has its own `norm`/`match_funders`; #590 moves it onto `by_name`.
