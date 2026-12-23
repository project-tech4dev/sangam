---
name: feature-planning
description: "INVOKE THIS SKILL when asked to plan a feature, write an implementation plan, or turn a spec into a buildable document. Produces a Draft v1 plan with blast-radius analysis, HLD, LLD, a security review and shippable milestones, saved to docs/features/. Not for one-file fixes."
---

<oneliner>
Turn a feature request into a reviewable plan: work out what it touches before designing it, design it against real files, then cut it into milestones that each ship on their own.
</oneliner>

This produces a **Draft v1**. It is meant to be argued with, not executed on sight.

## Writing style — apply from the first word

Everything this skill produces follows these rules: the plan, the research notes, replies in
chat, and the questions asked along the way.

| rule | example |
|---|---|
| Short sentences, active voice, plain words | "The view does the arithmetic." not "Arithmetic is performed by the view." |
| Every rule gets a named example | "Priya opens the funder list" — never "User A performs an action" |
| Define an acronym the first time | "high-level design (HLD)", "row-level security (RLS)" |
| Gloss every reference | "see `catalog.py:1070` — where drift-checking reads `information_schema`" |

Use this block for any rule, decision or behaviour:

> **The rule:** one short sentence.
> **Example:** one or two sentences, named people, a concrete outcome.
> **Why it matters:** one short sentence.

Prefer a three-row table or a six-line ASCII flow to a paragraph. Questions to the user get a
one-line plain-words example per option.

## Before any research

### 1. Read the platform context

Read these first. They are how this repo actually works.

- `CLAUDE.md` — commands, layout and the rules that always hold — and the nested `CLAUDE.md` of each
  folder the feature touches (`backend/app/ask/`, `ingest/`, `matching/`, `core/`, `db/`, `frontend/`).
- `docs/ARCHITECTURE.md` — the section for that area: its invariants and known regressions.
- `docs/` — `DATA_PLATFORM.md` (the v3 data model and what each migration added),
  `SQL_AGENT.md` (the four layers under `db_query`), `SKILLS.md` (how Import's skills load),
  `DESIGN_SYSTEM.md` (where colours and components come from).
- `.memory/STATE.md` if present — what is deployed right now and what is half-finished.

**The rule:** read `CLAUDE.md` before planning anything.
**Example:** a plan that adds a table to `db/init/02_schema.sql` is wrong; schema changes go
in `db/migrations/*.sql`, and `CLAUDE.md` says so in one line.
**Why it matters:** most planning mistakes here are convention mistakes, not design mistakes.

### 2. Load the spec

If given a path, read it. Otherwise look in `docs/features/` for a dated document on the same
subject — the convention is `YYYY-MM-DD-<feature-name>.md`, committed on the feature branch
before any code. Read any earlier document on the same feature and say plainly which one is
live; three documents that disagree are worse than none.

### 3. Blast radius

There is **no `domain-map.md` in this repo.** Build the impact set by hand from three places,
and say in the plan that you did:

- `backend/app/ask/tools/sql/catalog.py` — every table Ask can read, with their foreign keys. This is the
  closest thing to an entity map, and it is accurate because boot fails when it drifts.
- `docs/ARCHITECTURE.md` — the agents, the REST path, and who may do what (§8).
- `db/migrations/README.md` and `docs/DATA_PLATFORM.md` — what each table was added for.

Then walk outward from the entity being changed:

```
entity changed
  ├─ 1 hop: tables with a foreign key to it        → catalog.py
  ├─ 1 hop: repositories/<r>.py reading it         → grep the table name
  ├─ 1 hop: is it in the SQL catalog?              → if yes, Ask can see the change
  ├─ 2 hop: routes/<r>.py and schemas/<r>.py       → the three-file set
  ├─ 2 hop: frontend features/ reading that route  → lib/api/types.ts
  └─ 2 hop: ingest writers that populate it        → app/ingest/catalog/writer*.py
```

**Every surface gets a confirmed status. Ask the user about any the spec did not mention.**

| surface | hop | why affected | status | notes |
|---|---|---|---|---|
| `funder_tags` | 1 | new tags written by the backfill | in scope | — |
| Ask Sangam prompt | 1 | table is in the catalog, so the agent sees it | in scope | — |
| registry profile page | 2 | renders `FunderDetail.tags` | deferred | confirmed in conversation, 2026-10-05 |

Nothing is left as TBD. If a surface is unaffected, say why in half a line.

**The rule:** never silently include or exclude a surface.
**Example:** a tags change that forgets `ProfileTabs.tsx` ships a funder page that renders
twelve new chips nobody designed for.
**Why it matters:** the surfaces that get dropped are the ones nobody thought to name.

### 4. Reuse prior research

Read other documents in `docs/features/` before exploring. A recent one on an adjacent
surface often answers half the questions. Only spawn an Explore agent for what is genuinely
unknown, and keep each question narrow — "where is X", not "tell me about the backend".

## The plan document

Save to `docs/features/YYYY-MM-DD-<feature-name>.md`. Sections, in order:

**1. Goal.** One bold sentence a non-engineer can act on, then what success actually means.
Not a restatement of the title.

**2. Blast radius.** The table above.

**3. High-level design (HLD).** How the pieces interact. An ASCII diagram. New or changed
endpoints. Which of Postgres, Neo4j, Supabase Storage and the model are touched. The key
trade-off and why it went that way.

**4. Low-level design (LLD).** Concrete, against real files:

- migration file name and the columns, with the `db/migrations/` numbering
- the catalog entry, if the table should be visible to the agent — **this is a security
  decision, not bookkeeping**
- the three-file REST set, if there is an endpoint: `routes/`, `repositories/`, `schemas/`,
  plus one line in `api/router.py`
- the agent side: which prompt, which tool list, and the four places a new tool must appear
- frontend components and which of the two styling systems they use

**5. Security review.** Auth on every new endpoint (`require_user`, `require_principal`, `require_scout`
or `require_staff`, and its row in ARCHITECTURE.md §8) and RLS policies on every new table. Input validated at the boundary by Pydantic. Any new
table in the SQL catalog is now reachable by model-written SELECT, so say why that is safe.
Whether the feature touches personally identifiable information (PII), credentials or tokens.
Secrets from the environment, never read from `.env` directly.

**6. Testing.** Unit tests never touch a database — `client_for(*routers)` and a monkeypatched
repository function. Mark anything needing the compose Postgres `integration`. Evals cost
money and carry the `eval` mark. Name the edge cases, especially the ones where a zero means
*unrecorded* rather than *none*.

**7. Milestones.** Each one independently shippable, reviewable as a single PR, and testable.

```
#### Milestone 1: {title}
- **Deliverable**: what works at the end
- **Touches**: backend / frontend / db / prompt
- **Key tasks**: [ ] ... [ ] ...
- **Acceptance criteria**: how to verify it, as a command
```

**8. Open questions and risks.** Unresolved decisions, dependencies, performance, migration
risk. An empty section means you checked and found none.

## Checklist before saving

- [ ] `CLAUDE.md` and the relevant `docs/` pages read before any research
- [ ] prior `docs/features/` documents scanned, and superseded ones named
- [ ] blast radius lists every 1-hop and 2-hop consumer, each with a confirmed status
- [ ] the user was asked about every surface the spec did not mention
- [ ] LLD names real files, not categories
- [ ] security review covers auth, validation and catalog exposure
- [ ] milestones are ordered and each ships on its own
- [ ] zero-means-unrecorded considered wherever the feature counts rows

## After saving

Print:

> Draft v1 saved to `docs/features/<file>.md`. Review it and tell me what to revise —
> architecture, scope, milestones, anything.
