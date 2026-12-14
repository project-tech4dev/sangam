# A name-only identity check for close funder names — short design

**Why.** The funder-pool job sends a close name (a trigram hit) to the identity check (`catalog/identity.py`) only
when the pool row has a CIN or a website. With neither, `pool/job.py::same_or_not` returns UNSURE and the name waits
in `resolution_queue` for a person, and most of the queue is these. People reject most of them: names that share a
common word ("India", "Finance", "Steel").

**Spike (2026-12-12, throwaway, production data read-only).** A cheap model (`claude-haiku-5-5`, low effort, about
$0.0002 a name) judged 1,196 rejected queue items and 195 pool rows already linked to a funder under another name,
with that link's alias removed.
- With same / different / unsure, "different" at confidence 0.9 or above cleared 348 of 356 person-rejected names,
  but would also have rejected 13 of the 195 known links (7%): a company and the foundation that carries its name, and
  renames or acquisitions.
- With a fourth answer, **related**, no known link was rejected (187 of 195 named the right funder as same or related).
  Different ≥0.9 together with the CIN rule cleared 316 of 356 person-rejected names and 711 of 840 others.
- All 4 accepted names came back same, with the right funder.

**Approaches.**
1. *Picked:* a second, name-only path inside the existing check, for rows the current path sends to a person. It may
   only reject; it never links.
2. Loosen the current check's prompt ("never decide on the names alone"): one prompt for two cases, and it would
   start linking on names alone.
3. A model pass over the queue as a batch job: a second place that decides queue items, beside the pool job.

**Design.**
- `identity.name_only(name, candidates) -> NameVerdict`: one call over all the candidates at once, answering
  `same | related | different | unsure`, a `candidate_id`, a `confidence` and a one-line reason. The candidates show
  name, aliases, CIN, website and type. "Related" means a foundation or trust with the company's or its promoters' name,
  a group company, or a possible rename or acquisition. Model: `identity_model`; `off` keeps today's behaviour.
- `pool/job.py::same_or_not`, where it now returns UNSURE for a row with no CIN or website: after `separate_filers`,
  call `name_only`.
  - **different, confidence ≥ 0.9** → DIFFERENT, so the row is rejected and researched as its own funder, as today.
  - **same** → UNSURE. A name is not a fact; linking still needs a CIN, a domain or a registration number.
  - **related or unsure** → UNSURE, and the queue item's `notes` say which candidate and why, so the person reviewing
    it sees it.
- Every answer goes to `notes` (`identity check: (name only) …`) and to Langfuse as `identity_verdict`, as today.
- This path runs only for a row with no CIN or website, so the model never sees or overrules a CIN.

**Not doing.**
- Changing the CIN or website path or its prompt.
- Setting `funders.parent_id` from a "related" answer. Recording an own-arm foundation from its company's
  annual-report CSR section is a separate piece of work. The spike found no own-arm evidence held today for any of
  the 54 company → foundation links.
- Re-judging the queue's existing pending items. They are judged when the pool job next meets their row.

**Tests.** With a stubbed model:
- different at 0.95 rejects;
- different at 0.85 waits;
- same waits, and nothing links;
- related waits, with the candidate named in `notes`;
- `identity_model=off` waits, as today;
- a failed call waits;
- a row with a CIN or website still takes the current path.
