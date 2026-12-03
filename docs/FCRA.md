# FCRA and `money_origin`

**Status: provisional (2026-11-30).** This rule is what Scout follows until legal review signs it off; it errs
toward `unknown`, which Funder Match shows as "not judged", never as a pass.

## The rule

`funders.money_origin` says whether the money an NGO would receive from this funder counts as a foreign
contribution under the Foreign Contribution (Regulation) Act, 2010 (FCRA).

| value | when | example |
|---|---|---|
| `foreign` | a source says the money comes from outside India | Misereor's annual report lists church collections, donations and German federal grants |
| `domestic` | a source says the money is Indian | an Indian company's CSR report of its own Section 135 spend |
| `mixed` | a source says both | an Indian foundation that reports foreign and Indian grants |
| `unknown` | no source says (the default) | J.P. Morgan India's CSR page, which does not say where its money comes from |

- **Never inferred** from where the funder, its office or its parent is based.
- Scout records `money_origin` as a finding with its source, or as a gap. The source URL is kept in
  `funders.profile->>'money_origin_source'`.
- A later research run never turns a known value back into `unknown`: a gap writes nothing.

## What it drives

- **Funder Match** (`app/matching/rules.py::checks`): `foreign` or `mixed` adds an FCRA check; `unknown` adds the
  not-judged line "FCRA: whether this funder's money is foreign isn't recorded."; `domestic` adds nothing.
  FCRA is a check, never a score or a disqualifier.
- **Pitch step 1** (`app/proposals/gates.py`): FCRA is a hard requirement when the match checked it.

## Waiting for legal review

1. An Indian office or subsidiary of a foreign foundation: foreign source or not?
2. An Indian subsidiary of a multinational giving CSR: FCRA's "foreign source" can reach some foreign-controlled
   Indian companies. Until answered, both stay `unknown`.
3. The 2020 amendment's bar on passing foreign contributions on to another organisation, for intermediaries.
