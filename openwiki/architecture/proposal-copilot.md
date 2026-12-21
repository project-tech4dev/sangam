---
type: architecture subsystem
title: Proposal Copilot (Sangam Pitch)
description: The third Sangam agent, on /proposal. Code owns the five steps, exit checks, fact list, question rules, trace check, readiness, secondary research, polish check, and the .docx and funder-form versions, all stored server-side in proposals.work. The model only proposes; code checks every write.
tags: [proposals, proposal-copilot, sangam-pitch, agent, deepagents, work-jsonb, trace-check, human-in-the-loop, rls, public-research, form-fill]
sources:
  - id: openwiki-source-fe3601d35ecee292c4d2b24d
    resource: repo://backend/app/agentkit/middleware.py
  - id: openwiki-source-e0103e1ba2cbec5a0f421c56
    resource: repo://backend/app/api/routes/proposals.py
  - id: openwiki-source-e136029ec7d24feaceb8ce72
    resource: repo://backend/app/core/lifespan.py
  - id: openwiki-source-b52886aad1fc413e4e030f22
    resource: repo://backend/app/core/security.py
  - id: openwiki-source-d3051292b073d1143bbd0103
    resource: repo://backend/app/core/untrusted.py
  - id: openwiki-source-0c2810df96342c5efec98a57
    resource: repo://backend/app/proposals/agent.py
  - id: openwiki-source-628a2e38fb40efe8ac4140f8
    resource: repo://backend/app/proposals/assemble.py
  - id: openwiki-source-45de68599f194f0dd835b3ab
    resource: repo://backend/app/proposals/brief.py
  - id: openwiki-source-dbd39b3602ffcf90feb37f9d
    resource: repo://backend/app/proposals/context.py
  - id: openwiki-source-96d1f87f42b838602f9dd12d
    resource: repo://backend/app/proposals/facts.py
  - id: openwiki-source-7d845c7f701056b5afb53a95
    resource: repo://backend/app/proposals/fill.py
  - id: openwiki-source-11bac818fa18ba56da93299a
    resource: repo://backend/app/proposals/form.py
  - id: openwiki-source-36ac392450d467930fbb7994
    resource: repo://backend/app/proposals/gates.py
  - id: openwiki-source-62567457b7540571cd49a42f
    resource: repo://backend/app/proposals/grade.py
  - id: openwiki-source-1bfc4dbb4bab46b4db2bdc8a
    resource: repo://backend/app/proposals/middleware.py
  - id: openwiki-source-d45acb47773eb330770d1521
    resource: repo://backend/app/proposals/polish.py
  - id: openwiki-source-fb45fea185878079af17ae7b
    resource: repo://backend/app/proposals/prompts/public_researcher.md
  - id: openwiki-source-695c4cf7fed827bcaabbdf8b
    resource: repo://backend/app/proposals/questions.py
  - id: openwiki-source-9888738c380786cc871715d9
    resource: repo://backend/app/proposals/readers.py
  - id: openwiki-source-2f56fc1d441bd84111b3dd6d
    resource: repo://backend/app/proposals/readiness.py
  - id: openwiki-source-48bec26cac38a7fcc0e1a3c0
    resource: repo://backend/app/proposals/records.py
  - id: openwiki-source-a8dd7f0809ad7a47ee620457
    resource: repo://backend/app/proposals/reliability.py
  - id: openwiki-source-24ce930a55c54bd2a8400396
    resource: repo://backend/app/proposals/research.py
  - id: openwiki-source-77ef2f5e8f9473e8f11227ff
    resource: repo://backend/app/proposals/review.py
  - id: openwiki-source-b59d42c79745bd3af5662730
    resource: repo://backend/app/proposals/rubric.py
  - id: openwiki-source-30727b5305cff883c087a7d1
    resource: repo://backend/app/proposals/steps.py
  - id: openwiki-source-b341ce8f2e425ddaaa244d1d
    resource: repo://backend/app/proposals/tools/ledger_tools.py
  - id: openwiki-source-b53e96f0d702a7ca3bf4c37b
    resource: repo://backend/app/proposals/tools/proposal_tools.py
  - id: openwiki-source-3289bb67cefbbd1ccae7c0e3
    resource: repo://backend/app/proposals/tools/reading_tools.py
  - id: openwiki-source-893e682a909d626b3f82371e
    resource: repo://backend/app/proposals/tools/writing_tools.py
  - id: openwiki-source-afa9b3b2e0bdc25211aae02d
    resource: repo://backend/app/proposals/trace.py
  - id: openwiki-source-f3d6f52af409427e4d0e8a39
    resource: repo://backend/app/proposals/work.py
  - id: openwiki-source-1157f5d2ae5aa2bccc1057d0
    resource: repo://backend/app/repositories/proposals.py
  - id: openwiki-source-1a719932f8db409931d9e2ef
    resource: repo://backend/tests/test_proposal_agent.py
  - id: openwiki-source-5ff85a7bb8427d7a0a840b09
    resource: repo://backend/tests/test_proposal_delete.py
  - id: openwiki-source-3171911a670810234e4cc17c
    resource: repo://backend/tests/test_proposal_facts.py
  - id: openwiki-source-f3633e1748b944ae1929d8a8
    resource: repo://backend/tests/test_proposal_form.py
  - id: openwiki-source-899c8be49aae16febe309b1e
    resource: repo://backend/tests/test_proposal_readers.py
  - id: openwiki-source-deddc1ed8635a63cb09eb2a3
    resource: repo://backend/tests/test_proposal_research.py
  - id: openwiki-source-3d121c1ca466c424ca2b4936
    resource: repo://db/migrations/0048_proposal_work.sql
  - id: openwiki-source-2e81fea55b6132d8610d3e6a
    resource: repo://db/migrations/0050_proposal_stage_shift.sql
  - id: openwiki-source-81d52d179dc30e354d43cc8c
    resource: repo://db/migrations/0052_proposals_delete.sql
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-fc71801b8203116cb828d7e9
    resource: repo://docs/features/2026-10-14-proposal-copilot.md
  - id: openwiki-source-a6acd51674a7bb40ec0a9785
    resource: repo://frontend/features/ask/views/proposals/api.ts
  - id: openwiki-source-1f1f7b91c66f0df6fef8e2df
    resource: repo://frontend/features/ask/views/proposals/FactList.tsx
  - id: openwiki-source-d953d84f5b5f8a6eb807001c
    resource: repo://frontend/features/ask/views/proposals/steps.ts
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Proposal Copilot (Sangam Pitch)

Sangam Pitch helps an NGO's team write one grant proposal to one funder, starting from a saved [Funder Match](funder-match.md) result. It is the third deep agent in the backend, after [Ask Sangam](ask-sangam.md) and [Import/Scout](sangam-import-scout.md). On screen it is "Sangam Pitch". The route, thread ids and code keep the name "proposal", as Scout's keep "ingest".

**Proposals live on the server.** Everything the proposal screen and the agent edit is stored in `proposals.work` (jsonb) and recomputed into `proposals.summary`. The earlier `localStorage` store (key `sangam.proposals.v1`) is gone. The frontend keeps only `hadBrowserProposals()` in `frontend/features/ask/views/proposals/api.ts`, which detects drafts left in one browser by that older version. The `proposals` table from migration `0009` was extended by `0048` (`work`, `summary`), `0050` shifted stored step numbers when Make a case became step 3, and `0052` added delete. See [Data and migrations](data-and-migrations.md). Shipping order and dates are in the [changelog's Proposals section](../../docs/CHANGELOG.md).

The design rule is one sentence: **the agent proposes, code checks.** The model reads, drafts and asks. Code decides which step the proposal is in, what blocks leaving it, which facts are kept, when a question may be asked, whether a paragraph's numbers trace to a fact, whether smoothed or form-filled wording changed a claim, and what the Word file contains. The code lives in `backend/app/proposals/`. Most modules there are pure functions over the `work` dict.

For the user-facing sequence, see [Proposal lifecycle](../workflows/proposal-lifecycle.md).

## Moving parts

| Piece | Role |
|---|---|
| `backend/app/api/routes/proposals.py` | REST resource: list, create from a saved match, read, rename, delete, `PATCH /work`, `POST /advance`, `POST /polish`, `GET /research/angles`, `POST` and `DELETE /research`, `POST /versions`, `GET /messages`. |
| `backend/app/proposals/agent.py` | Builds the `/proposal` deep agent and, through `readers.build`, the reader agents. |
| `work.py` | The only way `proposals.work` changes (`apply`). |
| `steps.py`, `gates.py`, `readiness.py`, `rubric.py` | Steps and exit checks, step 1's requirements, "Before you send it" summary, the `proposal-v2` section rubric. |
| `facts.py`, `reliability.py`, `records.py`, `questions.py` | The fact list's rules, source colours, the registry re-check, the rules for asking. |
| `trace.py`, `grade.py`, `review.py`, `polish.py`, `assemble.py` | Trace check, 0 to 2 score, correction propagation, checked smoothing, Word file. |
| `form.py`, `fill.py` | Reading the funder's own form into headings, and filling them from the written parts. |
| `readers.py`, `research.py`, `brief.py`, `tools/*.py`, `prompts/*.md` | Readers (files, funder, secondary research), research asks and their reset, the research brief, the agent's tools and the readers' prompts. |
| `context.py`, `middleware.py` | The two context blocks told to the model on every call, the `nothing_to_answer` guard, and secondary research's `PublicGuard` and `ResearchProgress`. |
| `backend/app/repositories/proposals.py` | Row access, `save` (which locks the row) and `delete`. |

## Entry points and who may do what

`/proposal` is registered beside `/agent` and `/ingest` in `app/core/lifespan.py`, as `sangam_proposal`. `AGENT_ACCESS["/proposal"]` is `proposal_chat_access`, and a path missing from that table fails at boot. The route sets `emit_raw_events=False`. Agents are built on the first request that needs one (`get_graph`), which is why `POST /research` calls `get_graph(app, "proposal_graph")` first: after a restart no chat may have built the readers yet.

`proposal_chat_access` (in `app/core/security.py`) works on the thread id alone:

- Each person has their own private chat per proposal, with thread id `proposal-<proposal id>-<user id>`. A thread that is not the caller's own, or an org the caller cannot read, is a 404. Teammates never share a chat. A teammate's work reaches the agent only through `work.log`.
- A **member** gets 403: members read proposals and do not edit them or chat with the agent.
- It sets `chat_user_id`, `chat_scope` (a `CallerScope`) and `chat_proposal`.

**The model never names the proposal.** `chat_proposal` is a ContextVar set from the thread id. `context.current()` re-reads that proposal's row (`repo.load`) on every call and every tool call, so a save made on screen between two tool calls is seen. No tool takes a proposal id from the model. The REST routes that start background work (`start_research`) set the same ContextVars themselves so the readers' tools find the proposal.

**Caller-scope edit rule.** Staff, an org's admins and its stewards edit; members only read. The rule exists in three places that must agree:

- RLS in migration `0048_proposal_work.sql` (`proposals_insert` and `proposals_update` use `app.my_match_org_ids()` or `app.is_staff()`; `proposals_read` is unchanged), and `0052`'s `proposals_delete`.
- `CallerScope.can_edit_proposal(org_id)` in Python.
- The `can_edit` column in the repository's list and get queries.

Agent tools run on the owner pool, which skips RLS, so `require_edit(p)` is the check. Every tool that changes the proposal calls it first and returns `REFUSED: you can read this proposal…` otherwise. The screen's buttons are not the check. REST writes run on the caller's pool and are refused with 403 for a reader. See [Auth, roles and RLS](auth-roles-rls.md).

Migration 0048 also opens `documents_insert` to any role in the org (and staff) so a steward can upload files in step 2.

## Storage: `proposals.work`

`work` is jsonb, `NOT NULL DEFAULT '{}'`, beside a `summary` jsonb. `new_work` builds the first `work` from the saved Funder Match run: `rubric_version`, stage 1, requirements and their `requirement_cites`, `earlier_phase`, the match id, score and run time, the funder's newest `proposal_template` document if Sangam holds one, the default writing style, and empty `gates`, `sections`, `facts`, `questions`, `conflicts`, `log` and `versions`. A proposal needs a saved match run (this funder in the org's latest run): starting one without it is a 409. Starting is for the org's admins and stewards (403 otherwise). The list endpoint does not load `work`: it returns `summary` and takes only the match score out of `work` (as `fit_score`). `GET /{id}` recomputes `summary`, so a proposal saved before a summary field existed still shows it.

Main keys: `stage`, `requirements`, `gates`, `template` (with `outline` once the form is read), `skipped_template`, `sources` (ticked document ids), `style`, `sections.<code>` (`text`, `rev`, `done`, `score`, `missing`, `untraced`, `needs_rewrite`), `facts.<kN>`, `questions.<qN>`, `readers` (with `readers.public.brief` and its `slices`), `research_asks.<aN>`, `polished`, `versions`, `log`.

### One write path

`work.apply` is pure. `repositories.proposals.save` first queues on an in-process `asyncio.Lock` per proposal id (ten parallel researchers waiting on `FOR UPDATE` once held every pooled connection), then does `SELECT … FOR UPDATE` in one transaction, calls the supplied change function, and writes `work`, a recomputed `summary` and the title back. Every REST save and every agent write goes through it. `apply`:

1. Checks every change first and then applies them all, so nothing is half-applied. Allowed paths are a fixed set of regexes. Anything else is `BadChange` (400).
2. Requires a section change to carry the section's `rev`. A stale `rev` raises `StaleSection` (409), which names who changed the part last.
3. Increments each touched section's `rev`, and logs each change to `work.log` as `{at, by, via, run_id, path, from, to, facts, reason}`. `via` is `rest`, `agent`, `polish`, `version` or `reset`.
4. Recomputes the part's `untraced` list when its text changes.

`via` also gates who may set a path:

| Path | Who may set it |
|---|---|
| `stage` | Forward only through `POST /advance` or `advance_step`. `PATCH` only goes back. |
| `sections.X.score`, `needs_rewrite`, `facts.kN.used_in`, new `facts.kN`, `questions.*`, `readers.*`, `research_asks.*` | Only `via="agent"` (code running as the agent, including the readers). |
| `sections.X.missing` and `untraced` | Never from outside; derived by code. |
| `template` | A person, but never with an `outline` inside it. |
| `template.outline` | Only the version route, `via="version"`, once code has read the form. |
| `polished` | Only the polish route, `via="polish"`. |
| `versions` | Only the version route, and only if the list grows by exactly one entry numbered `len(list)`. |
| `facts.kN.status` | A person may set `proposed`, `confirmed` or `rejected`. `corrected` appears only with the fact that replaces it. |
| `facts.kN.correct` | A person's correction. `apply` expands it into a new `you_said` fact with `supersedes` and marks the old one `corrected`. |
| `facts.kN` set to null, `readers.public`, `research_asks` | Only `via="reset"`, which is the one change that removes keys, and only for public-research facts. |

REST typing is more lenient than the agent. A person's own edit to a part's text is not blocked by the trace check. Code stores any figure, place or name no cited fact holds in the part's `untraced` list, and the last step shows it under Fix first. A person's edit also recomputes which facts each part uses, clears `done`, and, when the text changed, clears `needs_rewrite`, `score` and `missing` (they described other text). The save route grades the text once when a part is marked Done (`_grade_done`), skipping a stale `rev` or a text already graded.

Before `apply`, the route's `_save` also checks the files a person ticks: a `sources` change may name only documents of the proposal's own organisation (or ones already ticked), otherwise it is a 422 ("Only this organisation's own files can be ticked"), and the saved list keeps only those. For a typed part or a correction it loads the district names, so `untraced` and the correction's rewrite check include places, and it passes the partner and person names from live `name` facts (the org and funder are free to name).

### Delete

`DELETE /proposals/{id}` (admins, stewards, staff) calls `repo.delete`, which in one transaction deletes the row, then deletes only the `proposal_draft` documents this proposal made: private, same org, listed in `work.versions` (or `draft_document_id`) and stored under `<org id>/proposals/<id>/`. A draft another row still references is kept. Storage objects are removed last; if storage refuses, `FileNotRemoved` rolls everything back and the route answers 502 so the proposal is kept. Files the proposal read from the vault stay. Migration `0052` grants `DELETE` on `proposals` and adds `documents_delete_draft` for those drafts; `0051`'s `documents_delete` stays staff-only for vault uploads.

## Steps and exit checks

The proposal has five stages in `work.stage`. The names are `steps.STAGES`, which mirror the frontend's `steps.ts`: 1 Can you apply?, 2 Your documents and style, 3 Make a case, 4 Make a plan, 5 Before you send it. The rubric's tabs map onto them: the `case` tab is step 3 and every other tab belongs to step 4 (`rubric.stage_of`).

```mermaid
flowchart TD
    S1["1 Can you apply?"] -->|"every requirement answered and no hard No"| S2["2 Your documents and style"]
    S2 -->|"form chosen or skipped, style set, files read"| S3["3 Make a case"]
    S3 -->|"Context and Problem written"| S4["4 Make a plan"]
    S4 -->|"always allowed"| S5["5 Before you send it"]
    S5 --> POLISH["Smooth the language"]
    S5 --> DOCX["Download as Word file, saves a version"]
    S5 --> FORM["Download in the funder's form"]
    S2 -.->|"PATCH stage goes back only"| S1
    S3 -.-> S2
    S4 -.-> S3
    S5 -.-> S4
```

Caption: the five stages, what code requires to leave each, and the finishing actions on the last stage; dotted arrows are the back moves `PATCH` allows.

`steps.exit_check(stage, work)` returns what is missing, in words; empty means the step can be left. REST `POST /advance` and the agent's `advance_step` both check inside the row lock. REST answers 409 `{message, missing}`. The tool returns `NOT YET: to leave this step, …`. `POST /advance?to=N` may jump forward: `steps.blocking` requires every step passed on the way to be leavable, and `work.apply` refuses any jump a step on the way would block. `summary.furthest` tells the step bar how far a click may go.

- **Step 1:** every requirement has an answer (`yes`, `will_have`, `no`), and no hard requirement is `no`.
- **Step 2:** a funder form chosen or "Sangam's usual order" chosen, a non-empty style, and "Write the first draft" pressed (`work.readers` has an entry other than `public`). No file or funder reader may still be running, unless it started more than 30 minutes ago, which counts as dead. A failed file does not hold up step 3. A public search alone does not satisfy this step.
- **Step 3:** Context and target area (A2) and Problem and baseline (A3) must have text. The Summary waits for the plan.
- **Step 4:** always leavable. The summary's Fix first list is where readiness is judged.
- **Step 5:** the last step.

Writing tools also refuse early: `steps.too_early` allows `add_facts` and `read_files` from step 2, and `ask_user`, `write_section` and `suggest_edit` from step 3. Sections are written in dependency order (`rubric.DEPENDS_ON`: A2 and A3 before A4, A4 before A5 and A6, A5 before A15, every other section before the Summary A1). `steps.may_write` waives this for the part the person has open on screen, except A1, which always waits for every other part.

## Step 1: requirements from the match

`gates.build` reads the saved Funder Match detail (pure; the caller loads it). It produces a requirement for 12A, 80G and audited accounts, plus CSR Form 1 when the funder is bound by Section 135 (`india_csr` true, or unknown for a funder type where CSR is possible) and FCRA registration when the match carries an `fcra` check (foreign or mixed money). Both are law for their money, so they are the hard requirements, but CSR Form 1 is hard only when `india_csr` is known to be true: with it unknown, Sangam asks and a No does not stop the proposal. It also adds one soft "funder's own requirement" per `not_judged` line starting "The funder's own bar". `earlier_phase` comes from the match's relationship points and adds section F4. The eligibility criterion's citations are kept as `requirement_cites`. The person answers on screen. The agent explains but never answers for them.

## Facts

Facts live in `work.facts` (ids `k1`, `k2`, …), cited in text as `⟦k7⟧`. There is no facts table. Each fact has an origin, and `reliability.tier` gives its colour from the origin alone: registry and vault are green, web and derived are amber, `you_said` has its own colour. Status is `proposed`, `confirmed`, `corrected` or `rejected`. Only the first two are "live" and can be cited or fill a gap.

`add_facts` is the agent's only way to add facts, and code checks the source first:

- **registry:** it needs an `[org:N]`, `[activity:N]` or `[score:N]` marker. `records.check` re-reads the registry rows with the same fixed text the read tools show and requires the value's numbers to appear in the marked row.
- **vault:** the document must be one of the files ticked in `work.sources`, and `vault.check_findings` must accept the quote. A reader may cite only the one file it was given.
- **web:** an http link and at least 20 characters quoted from the page.
- **derived:** it names the facts it is worked out from.
- **you_said:** never added here. Only `ask_user` stores what a person says.

A fact with the same origin, source, subject and value returns the existing id, so a retried turn adds nothing. New facts arrive `proposed`; the person confirms them on screen. Ids are allocated inside the row lock.

**Public research facts get a stricter check.** While a public-research run is active, `PUBLIC_RUN` is set and `add_facts` also calls `facts.off_page`. It accepts only `web` facts for sections A2, A3, A4, A14 and F1 (`PUBLIC_SECTIONS`), requires a `topic` (`problem`, `place`, `government`, `sdg` or `elsewhere`), requires an `as_of` year, refuses Wikipedia and every other host on `app/core/untrusted.py`'s deny list (social networks, YouTube, company-data aggregators; news sites are not on it) as a source, requires the cited link to be a page the run read, requires the quote to appear on that page (compared through `facts.norm`), and requires every number in the value to be in the quote. Accepted facts are stamped `found_by: "public"` (and the id of the research ask, when there is one), which the screen uses to label them "From secondary research, not checked" and to tell them from the funder reader's web facts. See [Secondary research](#secondary-research).

## Questions: one at a time, by rule

`ask_user` pauses the graph with a LangGraph `interrupt` of type `proposal_question`, and a card appears above the chat. `questions.may_ask` is the one gate:

- Not before step 3. On steps 3 and 4, the two writing steps, only about the part the person has open on screen.
- One open question per person. A gap already open with a teammate is refused.
- Its reason must be warranted by the fact list. **missing**: the section has that strong element and no live fact fills it. **disagree**: two live facts about the same kind, subject and period, from equally strong sources, with different values. **org_call**: only the organisation can decide it (programme, amount or gate).
- A question lives in `work.questions` with `asked_of`, because each chat is private and the answer belongs to the shared proposal.

The reply resumes the run as a card pick or typed text. `questions.classify` sorts typed text as answer, question back or skip with one utility-model call. A failed call counts as a question back, so nothing is written from a reply not understood. An answer becomes a confirmed `you_said` fact and the question `answered`. A skip parks the question, and it can be asked again of whoever opens that part next.

## Readers

`read_files` is the agent's only reading tool, and code does the rest (`readers.py`). There are three kinds of reader, all separate deep agents built once with the proposal agent by `readers.build`, none with a checkpointer. Their model is `research_model`, with `tool_errors`, `RunSources` and a `fallback` that prefers `research_model`.

| Reader | Tools | What it may open |
|---|---|---|
| File (evidence) | `read_org_file`, `read_brief`, `add_facts` | Only the one ticked file it was given, through `RunSources` and `run_sources.CURRENT`, set inside its own task. |
| Funder | `read_brief`, `list_funder_documents`, `read_funder_document`, `read_template`, `add_facts` | None of the org's files; the funder's archived public PDFs and the chosen form. |
| Secondary research (`public`) | A supervisor with no tools of its own that launches `public-researcher` subagents with `search_public_sources`, `read_page`, `fetch_document`, `read_document_pages`, `add_facts` | The web only (`Sources(web=True)`), never a file. |

**Files and funder.** "Write the first draft" runs the file and funder readers. Under the row lock, `_claim` finds what is pending: every ticked file and the funder's side, each unless already `done`. It marks them `running` in `work.readers` (keys are a document id or `funder`). If a non-stale file reader is still running, the call is refused with who started it and when ("Busy"). Then `asyncio.gather` runs one reader per key, bounded by `max_parallel_research`. The lock covers reading only, never chatting, and the file group and the public group lock independently: a running search does not hold up the files, nor the files a search.

- Only secondary research reads the web, and no reader can ask the person anything. The file and funder readers carry no web tool.
- Each reader clears the inherited run config, so its steps do not stream into the person's chat.
- Outcomes are written back per reader (`done` or `failed`, with a one-line reason). "Try again" re-reads only what failed. One reader's failure never stops the others. A saved link with no stored file is marked failed with a reason, without running a reader. A reader whose file is a blank funder form reports `looks_like_form`, which step 2 offers to move in as the form.

`read_brief` returns only public brief facts. A private source's words never leave the proposal they were read for.

### Secondary research

Secondary research (the old "public research", now its own card in step 3, Make a case) fills the gap that Context, Problem and Fit stayed `[Add: …]` without public evidence. Its design is in `docs/features/2026-10-20-pitch-public-research.md`; its guards are all in code.

- **Off without a search key.** `BUILT.public` is created only when `settings.tavily_api_key` is set. Without it `pending(public=True)` is never reached: `read_files(public=True)` answers that it is not available, `POST /research` answers 503, and nothing fails.
- **Started by a button, not a chat message.** `POST /proposals/{id}/research` (step 2 or later, 202) claims the run and `readers.search` runs it in a held background task, so neither the chat declining to retry nor its stream ending can stop it. The agent can also start it with `read_files(public=True, ask, focus, sites, deeper)`. A `Busy` is a 409.
- **Supervisor and researchers.** The supervisor only splits the work and launches one `public-researcher` per angle, all at once. The researcher subagent runs in `isolated` mode, so it carries `tool_errors`, `RunSources` and `PublicGuard` itself. `ResearchProgress` hands each researcher the whole run's task and writes each one's line (`running`, `done`, `failed`) to `readers.public.slices`, which the card shows. A failed progress write never fails the research.
- **A brief beside the facts.** In the same run, `brief.write` makes one model call with Anthropic's own server-side web search (15 uses) and fetch (5 uses, 15,000 tokens per page), kept on `readers.public.brief`. It runs outside the URL checks and `PublicGuard`, so its task never names the org (`brief_task` also drops any listed place, theme or programme that contains the org's name). A brief that overflows the context is rewritten with search alone, and a failed brief never fails the search.
- **Task from public data only.** `public_task` is built from the registry's public rows (places, themes, programmes, SDGs, capped at 8 each) and the sections public facts can serve. It never includes a file or the fact list, so private figures cannot reach a search. With no place on record it asks for state-level or India-wide searches.
- **Never search for the org.** `PublicGuard` refuses a `search_public_sources` call whose query names the org on a word boundary, so a longer word containing the name is allowed.
- **Quote must be on a page it read.** `PublicGuard` keeps the text of every `read_page` result (with link labels stripped, since a link's label is not a quote) and of PDFs from `fetch_document` plus `read_document_pages` in the run's `PublicRun.pages`, keyed by `page_key` (no scheme, `www.` or trailing slash). A `read_document_pages` call with `find` returns snippets and is not kept, so a quote from one cannot pass. It records the hosts it could not open (shown on screen), except when the failure was Sangam's own full disk. `add_facts` then applies `facts.off_page` against that text.
- **Steering.** A research ask is recorded in `work.research_asks` (`kind` of `deeper`, `chat` or `plan`, with `focus`, `sites`, `status`). Focus items that name the org, a partner or a person are dropped (`research.focus`); sites are reduced to hosts; the run gets a Focus block and a list of what is already found, never the person's own text or files. `GET /research/angles` is for "Research deeper": once A2 and A3 are marked done (409 otherwise) the utility model reads the case, citations taken out, into up to eight angles, every `[Add: …]` gap first; the person edits them before searching. A model failure is 502.
- **Start fresh or delete.** `DELETE /research` is refused with 409 while a search runs. `research.reset` removes the run, the asks and every public fact that no section text cites, no other fact derives from and no correction replaced, so a new search can find them again. It is applied with `via="reset"`.
- **Prompts.** `prompts/public_supervisor.md` and `prompts/public_researcher.md` ask for the problem measured at region, state, India and global level, why this place, government schemes, SDGs and impact evidence (studies of similar work that measured change), each fact given one of the five topics, and say to add a fact only when a page it read states it and never to draft proposal text.

The results are amber web facts; the person confirms or drops them like any other. The changelog marks several of these changes "unmerged", although the code is in the repository.

## Writing: trace check, then grade

`write_section(code, text, rev)` goes in this order:

1. `require_edit`, `too_early`, text length (at most 12,000 characters), the section exists, and `may_write` (dependency order).
2. **Trace check** (`trace.check`, pure, shared with polish, suggest and form fill). Per paragraph, every number, rupee amount (lakh and crore are compared as rupees), place (a state or known district, from `locations`) and partner or person name must appear in a live fact that the same paragraph cites as `⟦kN⟧`. Years, FY ranges and Schedule VII clauses need no fact. Figures are matched against both a fact's value and its quoted evidence, and a rupee amount matches within 0.5% of the printed figure. A gap written `[Add: what is missing]` is not a claim. Citing a fact that does not exist, or was corrected or set aside, is refused. A refusal names each untraced claim, and the model fixes it or makes it a gap.
3. **Grade** (`grade.grade`, one utility-model call): which of the section's strong elements are missing. None missing scores 2, one scores 1, more scores 0. A grader failure never blocks the save. The text is saved unscored.
4. **Save** through `work.apply` at the `rev` the model read, with each cited fact's `used_in` updated. A teammate's save in between is refused by name.

```mermaid
sequenceDiagram
    participant M as Model
    participant W as write_section
    participant C as Code checks
    participant R as repo.save and work.apply
    M->>W: code, text, rev
    W->>C: edit rights, step, order
    W->>C: trace.check per paragraph
    alt a claim traces to nothing
        W-->>M: REFUSED, names each claim
    else all claims trace
        W->>C: grade, utility model
        W->>R: text, score, used_in at rev
        alt rev is stale
            R-->>W: StaleSection
            W-->>M: REFUSED, a teammate changed it
        else saved
            R-->>W: new rev
            W-->>M: SAVED with score and gaps
        end
    end
```

Caption: the checks `write_section` runs before and during a save, and where each refusal is returned to the model.

Sections A6, A15 and F1 (`MUST_SCORE_2`) are told to be rewritten once if they score below 2. That is a nudge in the tool's reply, not a counter.

`suggest_edit(code, now, better, why)` is for improving one passage. `now` must appear exactly once. The wording is trace-checked before the person sees it, and only claims that are newly untraced block it, so a problem the part already had does not. It pauses with a `proposal_suggestion` interrupt. "Use this" saves through the same `_store` path at the part's rev at that moment. Keeping their own wording returns `KEPT`. Typed feedback returns `FEEDBACK`.

## Review, readiness and corrections

A correction or "Don't use it" goes through `review.follow` inside `apply`. A sentence citing the corrected fact gets the new value if the old value appears word for word and the fix adds no untraced claim. Otherwise the part is marked `needs_rewrite`, and only a later `write_section` that fully traces clears the flag. Facts derived from the changed fact go back to `proposed`, so the person checks them again.

`readiness.summary(work)` is recomputed on every save. It lists **Fix first**, which stops `ready`:

- an unanswered requirement, or a hard requirement answered No;
- unwritten parts;
- a part needing a rewrite;
- a part with untraced claims;
- A6, A15 or F1 below 2, or a core part scoring 0;
- a fact that a part uses and that is still `proposed`;
- an unsettled disagreement.

It also lists **Worth checking**, which never blocks: a score of 1, a requirement answered "will have it before sending", a gap still to fill, and a parked question. The summary also carries `to_continue` (the current step's missing list) and `furthest`. `work.conflicts` is initialised empty and counted by readiness, but no code in `backend/app` currently writes to it.

## Polish and versions

- `POST /polish` makes one model call (`settings.model`) that smooths all written parts in the proposal's style. `polish.differences` compares `trace.extract` before and after (figures in rupees, places, names, gaps). If any claim is lost, added or changed, nothing is stored and the route returns 409 with what changed. A model failure is 502. The result is saved only by this route (`via="polish"`), with each part's `rev`. `assemble.final` uses the smoothed text only for a part not changed since; a changed part goes into the output as written.
- `POST /versions` builds a `.docx` (Summary first, `⟦k⟧` marks removed, `[Add: …]` gaps highlighted), uploads it to the org vault at `<org id>/proposals/<id>/v<N>.docx`, and inserts a private `proposal_draft` document marked as AI-written. It appends `{n, title, document_id, at, by, facts_snapshot}` to `work.versions`. It needs storage enabled (503 otherwise), a failed upload is 502, and a clash on the version number is refused.

### Filling the funder's form

`POST /versions` with `{shape: "form"}` produces the same kind of version in the funder's own headings. It needs a form chosen in step 2 and not skipped (409 otherwise).

1. **Read the form once.** `form.read` downloads the chosen file (a PDF is sent to `research_model` as a document, capped at 100 pages and 32 MB; a Word file is sent as its paragraph text; anything else is refused, 422) and asks for a structured outline of headings, each `prose`, `field`, `table`, `attach` or `skip`, with its number, ask, limit and group. `form.check` codes them `T1…Tn`, caps their text, and replaces brackets so a form's words cannot close an `[Add: …]` mark. A form with no written questions is refused. The outline is stored at `work.template.outline` (only `via="version"`) and reused while the document is the same.
2. **Fill in one call.** `fill.fill` gives `settings.model` every written part (after any polish), the org's name and country, and the prose and field headings. Table, attach and skip headings are never asked, and a second-phase heading is dropped for a first-phase applicant.
3. **Code keeps only what it can check.** `fill.resolve` accepts an answer only if `fill.check` finds no figure, place or name that the source text lacks and no overrun of the form's limit (characters or words; page limits are shown, never checked). An answer that is only over the limit is cut at its last sentence end or `;` that fits, never at a comma. A refused or missing prose answer becomes `[Add: … (the form allows N characters)]`, anything else `[You fill: …]`. It never blocks.
4. **Report.** `fill.report` lists headings as answered, still to add, or left for the person; it is stored on the version entry (`shape: "form"`). A form that cannot be read is 422, a model failure 502.

## How the agent is assembled

`build_proposal_agent` calls `create_deep_agent` with the strong model (`settings.model`), a state backend and the checkpointer. Tools are the nine in `TOOLS` (`read_proposal`, `advance_step`, `read_match`, `read_org_record`, `add_facts`, `ask_user`, `read_files`, `write_section`, `suggest_edit`) plus `read_file` from the harness filesystem. A test pins that set. Middleware, in order:

1. harness `filesystem` (read-only floor);
2. `tool_errors` (backstop that answers the model when a tool raises);
3. `nothing_to_answer` (a `before_model` hook: when there is no new message, or the last message is an AI reply with no tool calls, the run jumps to the end instead of asking Claude to continue its own reply, which it refuses with a 400);
4. `clear_old_tool_results`;
5. `fallback(model, research_model)`;
6. `cheap_summarizer` (utility model);
7. `ProposalContext`.

`build_proposal_agent` also calls `readers.build(settings, EVIDENCE_TOOLS, FUNDER_TOOLS, PUBLIC_TOOLS)`, and the graph is traced as `sangam_proposal` with `settings.recursion_limit`.

The proposal agent has no deepagents `task` subagent. The readers are separate graphs, built by `readers.build` while the proposal agent is built, and launched by code (`readers.read` and `readers.search`). Only the secondary-research reader is itself a supervisor with one subagent, the `public-researcher`. Reader middleware is `filesystem` (no eviction), `tool_errors`, `clear_old_tool_results` for file and funder readers (a long file is read window by window), `RunSources`, the researcher's `PublicGuard`, and a `fallback` that prefers `research_model`. The system prompt is `instructions.md`; each reader has its own file under `prompts/`.

`ProposalContext` re-reads the proposal on each model call and puts two blocks into the system message:

- **Stable:** the proposal's names, step (of five), requirement answers, form and each section's state. It carries no record text and no section text. It ends with a cache breakpoint only for Anthropic models.
- **Live:** what blocks this step, whether the person can edit, what they have open on screen, parts marked for rewriting, "Changed outside this chat" (the last five `work.log` entries made by anyone but this chat's agent, including the person's own clicks), file readings, and waiting questions and unconfirmed facts. It is never saved.

The screen state arrives as client input through the AG-UI context ("What the person is looking at"). It sets focus only, and a part code the server does not know is dropped. The screen line is also appended to the latest human message in the request, because a long chat's older turns otherwise outweigh the system prompt.

### Failure semantics

Agent tools are written never to raise. Each catches its failures and returns an error string (`REFUSED:`, `NOT YET:`, `<tool> failed: <ExceptionName>`), so the model reads the refusal and adjusts. The `tool_errors` middleware (`app/agentkit/middleware.py`), present on the agent and on every reader, is the backstop: a tool that still raises answers the model with `<tool> failed: <ExceptionName>` (the type only, since a raw message can carry SQL, paths or keys) instead of ending the run. The only exception passed through is LangGraph's `GraphBubbleUp` in `ask_user` and `suggest_edit`, which is the pause itself. Nothing is half-saved: `apply` validates every change before making any. A stopped turn loses only the section in progress, because each section saves on its own. A reader stuck in `running` for over 30 minutes is treated as dead and no longer blocks reading or step 2.

## Plan versus code status

The plan is `docs/features/2026-10-14-proposal-copilot.md`. Its own status line ("Draft v3 … first version trimmed") is not a reliable guide, and it still describes three steps. The shipped milestones (M2 to M8, including `suggest_edit` and writing in place) are listed in the [changelog's Proposals section](../../docs/CHANGELOG.md), which is the place to check for what has landed. The same section marks as "(unmerged)" the later work this page describes: public and secondary research, Make a case and the five steps (with migration `0050`), forward step jumps, research asks, angles, the brief, start fresh and delete, and fill-the-form. All of it is present in the repository. Its "Not finished" table has no row for the copilot or secondary research, so none is declared partial. One row there, for `2026-10-10-list-pages-proposals-media.md`, still says "No proposals backend", which no longer matches the code (migrations `0048` to `0052` and `backend/app/proposals/`).

The plan's §11 "Later" list is what is left, and it is unbuilt except for items replaced by later work. It includes freshness in fact colours, more reasons to ask, `flag_conflict`, a changed-file check, a promise check in polish and staff numbers. The web-searching landscape reader was replaced by public research, now secondary research. Funder-form limits, also on that list, are partly done: the form-fill step reads and enforces them on the form download only, not on each section. Code differs from the plan in places. For example, there is no `StageGate`, `AskGate` or `ProposalSources` middleware: those checks live inside the tools, so the only proposal-specific middleware on the proposal agent are `ProposalContext` and the small `nothing_to_answer` hook (`PublicGuard` and `ResearchProgress` belong to the secondary-research reader). A `you_said` fact is stored only by `ask_user`.

## Tests

Backend tests cover the code-only safeguards and run without model calls:

- `tests/test_proposals_work.py`, `test_proposals_repo_save.py`: allowed paths, atomic apply, `rev` conflicts, logging, the save lock.
- `tests/test_proposal_agent.py`: the own-chat access rules (member 403, stranger 404), `advance_step`, context blocks, and the nine-tools-plus-`read_file` set.
- `tests/test_proposal_facts.py`: tiers, question rules, per-origin fact checks, and the public-research `off_page` rules (quote on the page read, year, topic, numbers in the quote, Wikipedia and other untrusted hosts refused, news allowed, `found_by` and ask stamping).
- `tests/test_proposal_readers.py`: file and funder readers carry no web or ask tool, per-file source isolation, pending and Busy logic, the two independent locks, and secondary research (supervisor with one researcher subagent, not built without a search key, task holds no file figures, `PublicGuard` org-name refusal, whole-word matching, page keeping under a normalised key, `find` snippets not kept, and unopened hosts).
- `tests/test_proposal_research.py`, `test_proposal_research_progress.py`, `test_proposal_brief.py`: five steps and the step gates, asks, angles, reset, researcher progress lines, the brief.
- `tests/test_proposal_form.py`: form outline, fill refusals, limits and report.
- `tests/test_proposal_delete.py`: a proposal takes only its own saved versions, nobody else deletes, a file storage keeps means the proposal stays.
- `tests/test_proposal_writing.py`, `test_proposal_review.py`, `test_proposal_suggest.py`, `test_proposal_finish.py`: trace, order, scoring, review, suggestions, polish check.
- `tests/test_cov_proposals_*.py`: route, tool and context coverage.

See [Testing overview](../testing/overview.md).

## Changing it safely

- Add a path or a rule in `work._check` and `apply`, never as a separate write. Anything that edits `proposals.work` must go through `repo.save` and `work.apply`.
- A new write tool must call `require_edit` first, return strings instead of raising, and check its step with `steps.too_early` (add it to `FIRST_STAGE`).
- A new step or a renumbering needs a migration for stored `work.stage` and `summary.stage` (as `0050` did), a matching change to `steps.STAGES` and the frontend's `steps.ts`, and a check of `rubric.stage_of`.
- A new rubric section belongs in `rubric.py` (`RUBRIC_VERSION = "proposal-v2"`), with its place in `DEPENDS_ON`.
- Anything the screen shows to a person is in words. Codes and markers stay in `work` and the agent's context.
- A new origin of facts needs an entry in `reliability.ORIGINS` and a check in `facts.problem`.
- Any change to the trace check also changes the polish check and the form-fill check, since all use `trace`.
- Anything given to a web search must come from public rows only. Never put a file, a fact or the org's name into `public_task` or `brief_task`.
