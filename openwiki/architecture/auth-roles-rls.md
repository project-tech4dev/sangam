---
type: architecture
title: Auth, Roles and RLS
description: How Sangam authenticates callers (Supabase JWT or the dev user), maps them to roles (staff, org admin, member, steward), and enforces access with Postgres roles and RLS. Explains the caller pool versus the owner pool, which code runs on which (including matching, Import and the funder pool worker), and who may write proposals.
tags: [auth, rls, roles, postgres, security, supabase, caller-pool, owner-pool, proposals, funder-pool, worker]
sources:
  - id: openwiki-source-ca736c25c2a1bb0e95531706
    resource: repo://backend/app/api/routes/documents.py
  - id: openwiki-source-3bce7721dfe72764acead2da
    resource: repo://backend/app/api/routes/funder_matches.py
  - id: openwiki-source-11c734346bddf773fd80ed0e
    resource: repo://backend/app/api/routes/ingest.py
  - id: openwiki-source-e0103e1ba2cbec5a0f421c56
    resource: repo://backend/app/api/routes/proposals.py
  - id: openwiki-source-424eb6e9128a678a28e6d5ca
    resource: repo://backend/app/api/routes/threads.py
  - id: openwiki-source-3192bec586b9c8cb72b78cff
    resource: repo://backend/app/ask/memory.py
  - id: openwiki-source-d55b72c3daac4208de6d9806
    resource: repo://backend/app/ask/tools/matching_tools.py
  - id: openwiki-source-5aebad2567a6a40d29dcd991
    resource: repo://backend/app/ask/tools/memory_tools.py
  - id: openwiki-source-f87376c232395da9df1de706
    resource: repo://backend/app/ask/tools/sql/catalog.py
  - id: openwiki-source-8022e4b3b752a8ae8a84ccf9
    resource: repo://backend/app/ask/tools/sql/executor.py
  - id: openwiki-source-6dcfc1451bcbf8009d0484a9
    resource: repo://backend/app/core/config.py
  - id: openwiki-source-e136029ec7d24feaceb8ce72
    resource: repo://backend/app/core/lifespan.py
  - id: openwiki-source-b52886aad1fc413e4e030f22
    resource: repo://backend/app/core/security.py
  - id: openwiki-source-10e08c1deca7d7728d8240c4
    resource: repo://backend/app/db/pool.py
  - id: openwiki-source-23397c01122692b0ff662a58
    resource: repo://backend/app/ingest/caller.py
  - id: openwiki-source-6d3f929e07c0db621e62c112
    resource: repo://backend/app/ingest/catalog/autosave.py
  - id: openwiki-source-fb3fa8fb8ac4a60ccbeed7a5
    resource: repo://backend/app/ingest/pool/job.py
  - id: openwiki-source-2254c70745b0740356800a41
    resource: repo://backend/app/ingest/pool/resave.py
  - id: openwiki-source-743bfe424fe58517ff750c74
    resource: repo://backend/app/ingest/pool/worker.py
  - id: openwiki-source-5ca431fb0f110b9a36d2d445
    resource: repo://backend/app/ingest/tools/catalog_tools.py
  - id: openwiki-source-2df755596e53353deddeb8d3
    resource: repo://backend/app/ingest/tools/pipeline_tools.py
  - id: openwiki-source-55002f5b1d39cf35fd6d60e2
    resource: repo://backend/app/main.py
  - id: openwiki-source-0fc683b5c9f0801e9edbf645
    resource: repo://backend/app/matching/run.py
  - id: openwiki-source-db330c163e3ee3c3a53be7d2
    resource: repo://backend/app/matching/service.py
  - id: openwiki-source-dbd39b3602ffcf90feb37f9d
    resource: repo://backend/app/proposals/context.py
  - id: openwiki-source-b53e96f0d702a7ca3bf4c37b
    resource: repo://backend/app/proposals/tools/proposal_tools.py
  - id: openwiki-source-58a44bb1d7a58b4822339853
    resource: repo://backend/app/repositories/ask_memory.py
  - id: openwiki-source-697868bd3a418ce8115944eb
    resource: repo://backend/app/repositories/documents.py
  - id: openwiki-source-92830c579a4b35108978ae40
    resource: repo://backend/app/repositories/funder_matches.py
  - id: openwiki-source-3abf34cc8ec9bdd9fd5c27d3
    resource: repo://backend/app/repositories/matching.py
  - id: openwiki-source-1157f5d2ae5aa2bccc1057d0
    resource: repo://backend/app/repositories/proposals.py
  - id: openwiki-source-72e1eb609e10b8cb867999de
    resource: repo://backend/app/repositories/threads.py
  - id: openwiki-source-f827a64a0b0a3fab7de981eb
    resource: repo://backend/app/repositories/users.py
  - id: openwiki-source-f6a714acb13b13de2a75257a
    resource: repo://backend/tests/test_access.py
  - id: openwiki-source-bc3c2ebc658cef90ceb7a159
    resource: repo://backend/tests/test_agent_rls.py
  - id: openwiki-source-d60b08cb80d147b2160a5bfd
    resource: repo://backend/tests/test_ask_memory_rls.py
  - id: openwiki-source-0808792899dda5ae43456460
    resource: repo://backend/tests/test_caller_pool.py
  - id: openwiki-source-3fc2c8bed6b7ee0888a6c3eb
    resource: repo://backend/tests/test_deleted_documents.py
  - id: openwiki-source-6cd6a3e15677a10b977b60b9
    resource: repo://backend/tests/test_funder_pool_flow.py
  - id: openwiki-source-dce9d73152cc1ea85026ea1e
    resource: repo://backend/tests/test_import_roles.py
  - id: openwiki-source-3b72455cc5448f365dd202c9
    resource: repo://backend/tests/test_permission_table.py
  - id: openwiki-source-1a719932f8db409931d9e2ef
    resource: repo://backend/tests/test_proposal_agent.py
  - id: openwiki-source-e3d5b96924a7ab50f4e2652f
    resource: repo://backend/tests/test_rls.py
  - id: openwiki-source-be845a590212a839780e762d
    resource: repo://backend/tests/test_security.py
  - id: openwiki-source-04468ea62ce47d92271b65e4
    resource: repo://db/migrations/0022_signup_trigger.sql
  - id: openwiki-source-626f20b2d67e70e74a696d33
    resource: repo://db/migrations/0023_db_roles.sql
  - id: openwiki-source-b9139188394a63ccc046ae4a
    resource: repo://db/migrations/0024_access_functions.sql
  - id: openwiki-source-a63cf999b1937db913f804d5
    resource: repo://db/migrations/0025_table_grants.sql
  - id: openwiki-source-64f59bc56339552d71435851
    resource: repo://db/migrations/0026_dev_user_auth_id.sql
  - id: openwiki-source-a51b4e8aa8968bfd9e155474
    resource: repo://db/migrations/0027_rls.sql
  - id: openwiki-source-6c0b6beabddad707d1844334
    resource: repo://db/migrations/0028_org_member_management.sql
  - id: openwiki-source-9ef296cb6370b36cd91ded87
    resource: repo://db/migrations/0029_one_org_per_member.sql
  - id: openwiki-source-2939d404ec1a27d9be23ffd5
    resource: repo://db/migrations/0042_funder_matches.sql
  - id: openwiki-source-3d121c1ca466c424ca2b4936
    resource: repo://db/migrations/0048_proposal_work.sql
  - id: openwiki-source-1b63786a729c5707f451c676
    resource: repo://db/migrations/0051_documents_delete.sql
  - id: openwiki-source-81d52d179dc30e354d43cc8c
    resource: repo://db/migrations/0052_proposals_delete.sql
  - id: openwiki-source-c1c958c5ad68d020fdee6247
    resource: repo://db/migrations/0053_deleted_documents.sql
  - id: openwiki-source-f7343e7810aa811970783067
    resource: repo://db/migrations/0056_documents_path_in_org.sql
  - id: openwiki-source-f8a51de8528fc37cd40c5315
    resource: repo://db/migrations/0069_funder_pool_worker_user.sql
  - id: openwiki-source-093cd3e20819d97ab4faddda
    resource: repo://db/scripts/truncate_all.sql
  - id: openwiki-source-e8e61d605125cac4d909755e
    resource: repo://docs/ARCHITECTURE.md
  - id: openwiki-source-2835a53622addef44a80818d
    resource: repo://features-plans/access/auth-plan.md
  - id: openwiki-source-060d794a25568b4384788e86
    resource: repo://frontend/lib/api/auth-headers.server.ts
  - id: openwiki-source-5aab7733935be9ebdc565c78
    resource: repo://frontend/lib/api/auth-headers.ts
  - id: openwiki-source-7eb95d6c297eb5602d7d1c77
    resource: repo://frontend/lib/devAuth.ts
  - id: openwiki-source-f92593a15af29a6fd1dcc83a
    resource: repo://frontend/lib/supabase/middleware.ts
  - id: openwiki-source-06ab5e05c59e3ddb17628f5f
    resource: repo://frontend/proxy.ts
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Auth, Roles and RLS

Access in Sangam is enforced in two layers. **Python** decides who the caller is and exposes gates such as `require_staff`. **Postgres** then enforces what that caller may see, through the `anon` and `authenticated` roles, table grants, and row-level security (RLS) rules. Which layer does the work depends on which connection pool a piece of code uses. That is the most important thing to understand before changing anything here.

> Where the code lives: authentication is in `backend/app/core/security.py`, not in `backend/app/api/deps.py`. `deps.py` only holds pagination parameter models (`PageParams`, `LegacyPageParams`). The pools are in `backend/app/db/pool.py`. The SQL is in migrations `0023`–`0029`, `0042`, `0044`, `0048` and `0051`–`0053` and `0056` under `db/migrations/`, plus `0069` for the funder pool worker's user. The route-by-role summary is the "Who may do what" table in `docs/ARCHITECTURE.md` §8, which a test keeps in step with the code (see [Tests](#tests)).

## Roles

There are two separate vocabularies.

| Layer | Values | Source of truth |
|---|---|---|
| Postgres role | `anon` (signed out), `authenticated` (signed in) | Set per request by `CallerPool` |
| Sangam role | anonymous, signed-in (no org), `member`, `admin`, `steward`, staff | `users.is_staff` and `org_members.role` |

- **Staff** is `users.is_staff = true`. It is global and needs no `org_members` row.
- **member** and **admin** belong to one org. A unique index (`org_members_one_org_per_person`, migration 0029) allows only one admin-or-member row per user. Both can read that org's private data and upload to its Doc Vault. Only an admin can manage the org's members. Since migration 0048, only the admin (not the member) can start or edit a proposal; see [Who can write proposals](#who-can-write-proposals).
- **steward** (called Group Admin in the plan docs) can read each org it supports and, since 0048, also edit that org's proposals and upload files to its vault. A steward can support any number of orgs, so the index leaves steward rows out of the one-org rule.
- A signed-in user with no `org_members` row sees exactly what an anonymous user sees. The access functions simply return no orgs for them.

## Request authentication

`AuthMiddleware` is a plain ASGI middleware, deliberately not `BaseHTTPMiddleware`, because that buffers responses and would break chat streaming. `create_app` adds it before `CORSMiddleware`, so CORS wraps it. Preflights are answered before it runs, and its own 401 responses carry CORS headers.

It skips non-HTTP scopes and the open paths `/health`, `/docs`, `/docs/oauth2-redirect`, `/redoc` and `/openapi.json` (nothing there reads data, and `/docs` must load before anyone can press Authorize). For every other request it calls `resolve_principal` once and stores three things in `scope["state"]`: `principal`, `db_role` and `db_claims`. A bad token raises `HTTPException` inside the middleware, so the middleware answers with its own JSON response. FastAPI exception handlers never see errors raised at that level.

### Auth modes

`resolve_principal` is driven by `SUPABASE_URL`, `DEV_AUTH` and `ALLOW_DEV_USER` (`Settings.auth_enabled` is simply `bool(supabase_url)`). `ALLOW_DEV_USER` (`Settings.allow_dev_user`, default off) is the switch that lets the staff dev user exist at all. Docker compose and `make dev-backend` set it for local work, and it must never be set on a deployed host.

| Configuration | Result |
|---|---|
| `SUPABASE_URL` unset, `ALLOW_DEV_USER` off | `ANONYMOUS`. The staff dev user is never reachable without the switch. |
| `SUPABASE_URL` unset, `ALLOW_DEV_USER` on | Every request is the seeded `DEV_USER` (staff). This is the local default. The one exception is a local test sign-in, below. |
| `SUPABASE_URL` unset, `ALLOW_DEV_USER` and `DEV_AUTH` on, header `Bearer dev:<email>` | A seeded `@local.test` user looked up by email (it must already have an `auth_user_id`), so each role can be tried without Supabase. Any other email domain, or an unknown email, is 401. |
| Set, no `Authorization` header | `ANONYMOUS` (`id=None`) |
| Set, `Bearer dev`, with `DEV_AUTH` and `ALLOW_DEV_USER` on | `DEV_USER`. Local only: the setting comment says never to set it when deployed. `.env.example` ships `DEV_AUTH=false`. Without `ALLOW_DEV_USER` the token is verified like any other and fails with 401. |
| Set, any other bearer token | Verified as a Supabase access token. A malformed header or invalid token is 401 (with `WWW-Authenticate: Bearer`). |

The lifespan fails closed: `refuse_open_auth` refuses to boot when `ALLOW_DEV_USER` is off and either `SUPABASE_URL` is empty or `DEV_AUTH` is on. A missing variable on a deployed host is therefore an outage someone sees, not a site where every request is staff.

Token verification (`verify_token`) fetches the project's JWKS from `<SUPABASE_URL>/auth/v1/.well-known/jwks.json` through a cached `PyJWKClient`, run in a thread. It accepts `ES256` and `RS256`, requires audience `authenticated` and issuer `<SUPABASE_URL>/auth/v1`, and requires the `exp`, `sub`, `aud` and `iss` claims. Beyond that, `sub` must be a UUID and the token must carry an email. If not, the result is 401.

A verified token is then mapped to a `users` row by `users.resolve_auth_user`, which runs on the **owner pool** because it writes `users` rows no caller may write. The lookup order is:

1. Find the row by `auth_user_id`, and sync its email if it changed.
2. Link a staff-pre-created row with the same email and a null `auth_user_id`.
3. Insert a new row.

If the email is already linked to a different Supabase account, the result is `EmailTakenError` and a 409. The sign-up trigger from migration 0022 normally creates this row first. `resolve_auth_user` is the fallback for anyone the trigger missed. The trigger downgrades its own errors to warnings so a failure cannot block a Supabase sign-up.

The dev user has no Supabase account. Migration 0026 sets its `users.auth_user_id` to its own id, and the backend sends that as the `sub` claim, so the SQL access functions recognise it. In auth-off mode the dev user therefore still runs as the `authenticated` Postgres role under RLS, as a staff user. It does not bypass RLS.

### Gates

Routes read the principal the middleware left, never re-checking the token.

| Dependency | Behaviour |
|---|---|
| `get_principal` | The resolved `CurrentUser`, or `ANONYMOUS` if the middleware did not run |
| `get_current_user` | `users.id` or `None` |
| `require_user` / `require_principal` | 401 `Sign in required` when anonymous |
| `require_staff` | `require_principal`, then 403 `Staff only` when not staff |
| `require_scout` | Built on `request_scope`: 403 unless the caller is staff or a steward of at least one org. It guards the whole `/ingest` REST router and the `/ingest` chat route. |
| `chat_access` | Signed in, and the chat thread is new or yours. Someone else's thread is 404, staff included (see below). |
| `ask_access` | `chat_access` with metering on (see below), and additionally sets `agent_caller` so Ask Sangam's SQL runs as this caller, and starts a fresh `caveats_given` set for the turn (which SQL tools use to give table caveats once per turn) |
| `proposal_chat_access` | Your own chat about a proposal you may edit; see [Who can write proposals](#who-can-write-proposals) |

`chat_access` runs `_own_thread`, which claims the thread through `threads.claim_thread` on the owner pool. If the thread belongs to someone else the answer is 404, **staff included**: a turn checkpoints rows read as that caller, which the owner's next turn would replay. It then sets two context variables for the run: `chat_user_id` and `chat_scope`. The tracing hook reads the first. Agent tools read the second.

**Free-question metering (Ask only).** `ask_access` passes `metered=True`. `free_question_limit(scope)` returns `Settings.free_questions` (default 10) only for a signed-in caller who is not staff and has no org membership, and `None` when the setting is 0. With a limit, `claim_thread` locks the user row, counts `threads.questions` across all the caller's chats, and returns `None` at the limit, which `_own_thread` turns into a 429 before the agent runs. Import chats (`chat_access`) are never metered, and `GET /me` reports the used count and limit only to people outside every org.

A metered request is not counted when it only answers the Save card of Ask's `remember` tool (see [Ask memory](./ask-memory.md)). `_answers_interrupt` accepts the request only if `_card_resume` finds a body whose resume is nothing but `approve`, a bare `reject`, or an `edit` of `remember`'s own `kind`/`text`/`org_id` (text up to 500 characters, one of the `REMEMBER_KINDS`), in either AG-UI's `resume` form or the legacy `forwardedProps.command.resume` form, *and* the thread's checkpoint has a pending write on the `__interrupt__` channel. Anything else is counted, including a resume with no pause to answer, no checkpointer, or a checkpoint that cannot be read (logged as a warning, then metered).

The agent routes are wired in `app/core/lifespan.py` by the `AGENT_ACCESS` table: `/agent` gets `ask_access`, `/ingest` gets `require_scout` then `chat_access`, and `/proposal` gets `proposal_chat_access`. A path missing from the table fails at boot rather than falling back to another agent's check.

## The two pools

```mermaid
flowchart TD
    MW["AuthMiddleware: principal, db_role, db_claims"] --> PD["PoolDep: CallerPool"]
    MW --> OD["OwnerPoolDep or get_pool"]
    MW --> AC["ask_access: agent_caller"]
    PD -->|"SET LOCAL role + request.jwt.claims"| RLS["Postgres: grants + RLS apply"]
    AC -->|"set_caller in the executor"| RLS
    OD --> OWN["Owner connection: RLS bypassed"]
    OWN --> CK["Checkpointer, Import and proposal tools, matching, seeds"]
    OWN --> ID["Identity code: users, threads claims"]
```

Caption: REST queries and Ask Sangam's SQL run as the caller and are filtered by Postgres. Everything else on the owner side must check scope itself.

There is one underlying `AsyncConnectionPool`, opened in the app lifespan and also assigned to `db_pool.pool`. It connects with whatever role `DATABASE_URL` names; the code and its comments call that role the owner and rely on it ignoring grants and RLS (the local compose database uses a superuser). The pool runs with `autocommit=True` and is shared by REST, the LangGraph checkpointer and the agent tools. The access paths over it are:

**`CallerPool` (via `PoolDep`).** This is what every router takes. Each `connection()` opens a transaction and first runs one statement that sets `role`, `request.jwt.claims` and `statement_timeout` with `set_config(…, true)`. These are transaction-local (`SET LOCAL` semantics), so they end with the transaction even on error. The connection returns to the pool as the owner, so the checkpointer and tools sharing the pool never inherit a caller. The REST statement timeout is `Settings.db_statement_timeout_ms` (15 000 ms by default). It lives in that REST-only statement rather than in `set_caller`, because Ask's executor calls `set_caller` after setting its own, lower timeout and `set_caller` would raise it. `db_role` and `db_claims` come from `_db_identity`:

- anonymous gives role `anon` and empty claims
- signed in gives role `authenticated` and claims `{"sub": <auth_user_id>, "role": "authenticated", "email": …}`

`get_caller_pool` falls back to `anon` if the middleware left nothing on the request. A new route that takes `pool: PoolDep` runs as its caller without asking.

**Ask Sangam's SQL executor.** Agent tools run outside any request, so they cannot take `PoolDep`. Instead `ask_access` stores the caller's `(role, claims)` pair in the `agent_caller` ContextVar, and `PsycopgExecutor.run` reads it. Inside one transaction (`conn.transaction()`, since the pool is autocommit) it first applies the hardening settings (`SET TRANSACTION READ ONLY`, statement, lock and idle timeouts) and then calls `set_caller`. The read-only setting has to be the first statement of the transaction. If `agent_caller` is unset the query runs as `anon`, so the failure mode is seeing less, not more. The executor takes its connection from `get_pool()`, but the query itself is filtered by RLS like a REST route's. Import deliberately keeps the owner because it writes the catalog.

Other Ask code reads `agent_caller` the same way, so it also runs as the caller:

- **Matching in profile mode.** `compare_fit` with `places`/`themes` instead of `org_id`, and `quick_scan_funder` described the same way, call `matching.load_described(get_pool(), caller, …)`. In a read-only transaction it runs `set_caller` and reads funders under RLS, "never as the owner", because there is no org to check a steward against. If `agent_caller` is unset or `anon`, `compare_fit` refuses (`matching an organisation described in chat needs a signed-in user`); `quick_scan_funder` refuses with the scans-are-for message.
- **Ask memory.** `app/repositories/ask_memory.py` (`for_turn`, `save`, `is_shared`) calls `set_caller` too, so `ask_memory`'s RLS decides who reads or writes a row; the `remember` tool refuses an anonymous caller. The memory middleware injects rows only for a non-`anon` caller.
- **Native web tools.** The `NativeWeb` middleware keeps Anthropic's web tools only when `agent_caller` says `authenticated`.

**Owner pool (`OwnerPoolDep` and `get_pool()`).** The owner ignores grants and RLS. It is used by:

- **Identity code:** `resolve_principal`, `_own_thread`, `request_scope`, the chat-access dependencies, and `threads.can_open`. `saved_messages` calls it because checkpoints are closed to callers, so access is decided before anything is read.
- **Agent tools that are not Ask Sangam's SQL:** all Import tools in `app/ingest/tools/*`, the proposal agent's tools, readers and context (`app/proposals/*`), and the organisation-record side of `app/ask/tools/matching_tools.py`. They run outside any request and call `get_pool()`. In `matching_tools.py`:
  - `compare_fit(org_id=…)` first asks `matching.may_run(get_pool(), chat_user_id.get(), org_id)` (staff, or an admin or steward of that org; a missing user is refused). Only a caller who passes reads on the owner pool: the org's latest saved Funder Match run is used if there is one (`matching.saved_run`, which itself runs `set_caller`), otherwise `matching.load` judges live as the owner. A signed-in caller who fails `may_run` is not refused. `matching.load(…, caller=agent_caller)` reads the org and funders under RLS as them, marks the org `restricted` unless they are staff or in the org, and skips the saved run, since it was judged on every record. A caller with no identity or `anon` is refused.
  - `quick_scan_funder(org_id=…)` is stricter: it requires `matching.may_run` and then `matching.load`s the org and funders as the owner. `quick_scan_org` checks `matching.may_scan` (staff, or an admin or steward of any org), and the quick-scan caches and taxonomy reads also use the owner pool.
  - The profile-mode reads are the exception, and run as the caller (see above).
- **Import and its REST surface:** the router's staff-only list routes (runs, queue, source proposals) take `PoolDep`, because the Import tables are staff-only under RLS. `routes/ingest.py` uses `OwnerPoolDep` for research listing, undo and delete, for thread messages and `ask-live`, and for the Import overview's research list. It pairs it with `request_scope` to filter in Python. Import writes the catalog as the owner.
- **Matching:** `matching.may_run` and the owner-side reads of a stored organisation. `service.run_and_save(reader, writer, org_id, run_by)` reads the org, its funders and its hidden funder ids on `reader` as the owner, so every runner judges the same inputs, and inserts the run on `writer` under that writer's RLS. It then prunes older runs on `reader`, as the owner, because no role may delete a run under RLS; a failed prune is logged and the saved run stands. The route `POST /funder-matches/runs` takes both `PoolDep` and `OwnerPoolDep`, finds the org on the caller pool and answers 403 unless `found["may_run"]` (the SQL `app.my_match_org_ids()` or staff), then passes the owner as reader and the caller pool as writer with `run_by = principal.id`, so the `0042` insert policy still applies. The `make match` CLI (`app/matching/run.py`) opens its own `make_pool` (from `app/db/checkpointer.py`, max 2 connections), passes that owner pool as both reader and writer, and saves runs with `run_by = NULL`. It retries an org once on `psycopg.OperationalError` and continues past a failing org.
- **The funder pool worker**: a separate process, covered in [Funder pool worker user](#funder-pool-worker-user). The one-off `python -m app.ingest.pool.resave` script does the same (own pool, assigned to `db_pool.pool`, saves as the worker).
- **Other owner reads or writes:** the news routes that read `ingest_runs` or hide stories, the proposal chat's saved-messages route, `POST /proposals/{id}/research` (which checks edit rights on the caller pool, then builds `chat_scope` from the owner pool so the background readers see the same caller a chat turn would), and the seeds.

**Because RLS does not apply on the owner pool, each of these paths has to check scope itself.** The mechanism is `CallerScope`.

### CallerScope: Python-side scope for owner-pool code

`caller_scope(pool, principal)` builds a frozen `CallerScope` of `user_id`, `is_staff`, `org_roles` (org id to `admin`, `member` or `steward`), `org_names` and `email`. Staff and anonymous callers skip the membership query, because staff pass every check. Its predicates:

- `can_read_org(org_id)`: staff, or any role in that org.
- `can_research_org(org_id)`: staff, or a steward of that org. Members and admins research funders only.
- `can_save_funder()`: staff, or any signed-in user.
- `can_edit_proposal(org_id)`: staff, or an `admin` or `steward` of that org. This is the Python mirror of the 0048 proposal write policy.
- `steward_of`: the org ids where the caller is a steward.

Three entry points feed it:

- **Import chat runs** get it through `chat_access` into the `chat_scope` ContextVar. `app/ingest/caller.py` wraps it as `scope()`. Outside a chat request `scope()` is an empty, non-staff scope, so every gated tool refuses.
- **Proposal chat runs** get it through `proposal_chat_access`, which also sets `chat_proposal`, the proposal the run works on. The model never names a proposal; it comes from the thread id.
- **REST routes that read data Import keeps off RLS** use the `request_scope` dependency.

Import tools use it as follows:

- `staff_only(tool)` returns a `REFUSED: …` string for non-staff. It guards `plan_import`, `run_import_now`, `import_run_summary`, `pending_resolutions`, `read_source_rows`, `read_workbook`, `check_changes`, `publish_brief` and `record_registry_check`.
- `can_read_org` guards vault documents.
- `can_research_org` guards saving NGO research.
- `without_private` strips staff-spreadsheet and vault findings from a row for non-staff callers.
- `caller_note` writes the supervisor's per-run line about who it works for.

See [Sangam Import and Scout](./sangam-import-scout.md) and [Ask Sangam](./ask-sangam.md) for those flows, and [Proposal Copilot](./proposal-copilot.md) for the proposal agent.

## Funder pool worker user

The funder pool worker (`python -m app.ingest.pool.worker`, started by `make pool-worker` or the `pool-worker` compose service) is a background process with no HTTP request, no `AuthMiddleware` and no Supabase token. It still has to run Scout, whose tools expect a caller. The worker supplies one in two parts: a database user and a Python scope. See [Funder pool](./funder-pool.md) for the queue itself.

**The user row (migration 0069).** `0069_funder_pool_worker_user.sql` inserts one `users` row with id `00000000-0000-0000-0000-000000000002`, email `funder-pool-worker@sangam.invalid` and display name `Funder pool worker`. It is `ON CONFLICT (id) DO NOTHING`, so re-running it is harmless. `is_staff` is not set, so the row is **not staff in RLS**. Its `auth_user_id` is its own id (the same trick as the dev user's in 0026), which no Supabase sign-up can be given, and `.invalid` mail cannot be verified, so nobody can sign in as it. `job.WORKER` (in `app/ingest/pool/job.py`) repeats the id in Python, and `db/scripts/truncate_all.sql` re-inserts the same row after a reset. The migration's stated purpose is that the worker's automatic saves record who made them.

**How the worker obtains a connection.** It does not use `PoolDep`, `CallerPool` or `agent_caller`. `main()` builds its own pool with `make_pool(settings.database_url)`, opens it, and assigns it to `db_pool.pool`, so Scout's tools reach it through `get_pool()` exactly as they do in the API process. That is the owner pool: it connects with whatever role `DATABASE_URL` names, the same setting the backend image uses, and RLS does not apply to it. The worker clears `db_pool.pool` on shutdown. Queue operations (`queue.claim`, `queue.finish`, `job.process`) take connections straight from the same pool.

**How the worker is "the caller".** `job.WORKER` is `CallerScope(user_id=<the 0069 id>, is_staff=True)`, and `Scout.research` sets `chat_scope` to it before each row. Inside Scout the worker is therefore **staff**, so every `staff_only` and `can_research_org` check passes, while the saved rows carry the worker's user id, for example `entity_research.researched_by` taken from `caller.user_id`. The pool job itself also calls `autosave(slug, WORKER, …)` to fill a placeholder funder, and `resave` reuses `WORKER` the same way. A non-null `user_id` matters because `autosave` returns without doing anything when `caller.user_id is None` or `scout_auto_save` is off. The two views differ on purpose: Python grants staff powers to Scout's tools (because the tools run on the owner pool and trust `CallerScope`), while Postgres sees an ordinary non-staff user row that nobody can authenticate as. Nothing in the worker's code path switches to the `authenticated` role.

`main()` is parameterised by a `PoolSpec` (the funder pool by default), but the identity setup above is the same for any pool built on it. The worker also fixes what Scout may read. Its `SOURCES` answer to the `choose_sources` pause is web plus the library, with no vault org, vault documents or staff paths, so a pooled funder's research never draws on private org documents or staff spreadsheets. Any other pause raises an error rather than being answered.

## Who can write proposals

Migration 0048 (proposal work) changed the proposals policies. `proposals_insert` and `proposals_update` now require `org_id IN (SELECT app.my_match_org_ids()) OR app.is_staff()`. `my_match_org_ids()` is the function from 0042 that returns orgs where the caller is an admin or steward. So:

| Caller | Read a proposal | Insert or update |
|---|---|---|
| Staff | yes | yes |
| Admin of the org | yes | yes |
| Steward of the org | yes | yes |
| Member of the org | yes (`proposals_read` is unchanged) | no (insert raises `InsufficientPrivilege`; an update changes no row) |
| Member or steward of another org, anonymous | no | no |

The project records one known inconsistency in `docs/ARCHITECTURE.md`: writes on `app.my_writable_org_ids()` (contacts, RFP saves, score adjustments: member and admin) exclude stewards, while writes on `app.my_match_org_ids()` (match runs, proposals: admin and steward) exclude members. Changing it is a migration and a product decision.

Before 0048 only members and admins of a writable org could write proposals, stewards could not, and staff had no proposal write rule. The same migration widens `documents_insert` to `app.my_org_ids()`, so every role in the org (members, stewards, admins) and staff can add files to its Doc Vault, because a steward adds the files a proposal draws on (migration 0056 later added a storage-path check to that policy, see [Database side](#database-side)). It repeats 0027's guard that fails the migration if a readable table has no read rule. It also adds the `work` and `summary` JSON columns the proposal screen edits.

Deleting a proposal follows the same rule (admin, steward or staff) since 0052, enforced by `proposals_delete` and by `_editable` in the route.

The rule is enforced in three places that must agree:

1. **Postgres RLS** on the caller pool. The proposals REST router takes `PoolDep`, and `repo.get` computes `can_edit` in SQL from `app.my_match_org_ids()` and `app.is_staff()`. `_editable` answers 403 (`You can read this proposal. Ask your organisation's admin to make changes.`) when it is false. Creating a proposal first needs an org the caller can read (else 404) and then `may_run` on it (admin, steward or staff), else 403; the funder must also be on the org's latest Funder Match run (else 409).
2. **`proposal_chat_access`** for the `/proposal` AG-UI route. The only valid thread id is `proposal-<proposal id>-<your user id>`, so each person has a private chat per proposal. It answers 404 when the thread id does not parse, names another user, or the proposal's org is unreadable to the caller (a stranger never learns it exists), and 403 when the caller can read but not edit (a member). Only then does it claim the thread (recording `use_case="proposal"` and the org) and set `chat_user_id`, `chat_scope` and `chat_proposal`.
3. **`require_edit`** in the proposal tools. The tools run on the owner pool and read the proposal fresh each call (`context.current`), with `can_edit` from `scope.can_edit_proposal`. Every tool that changes the proposal asks `require_edit` first and returns a `REFUSED` message for a reader. The comments in the proposals repository state it plainly: chat access and `require_edit` decide who gets there, not RLS. Tools that read documents also filter by the org id themselves.

The proposal chat's saved messages are read through `GET /proposals/{id}/messages`, which first reads the proposal on the caller pool (so RLS must allow the read) and then opens the thread on the owner pool only for the caller's own thread id.

## Database side

```mermaid
flowchart TD
    A["0023: roles anon, authenticated"] --> B["0024: app.* access functions"]
    B --> C["0025: revoke all, grant per table"]
    C --> D["0026: dev user auth_user_id"]
    D --> E["0027: RLS on, one policy per table kind"]
    E --> F["0028-0029, 0042, 0044, 0048, 0051-0053, 0056: member management, match saves, merged policies, proposal writes, deletes, delete log, vault path check"]
```

Caption: the order in which the Postgres access layer was built.

- **0023** creates `anon` and `authenticated` when missing (`NOLOGIN NOINHERIT`). The backend never connects as them. It switches into them with `set_config('role', …)`. The migration also grants them to the connecting role if it is not already a member.
- **0024** adds `auth.uid()` where Supabase does not provide it, reading the `sub` claim. It also adds the `SECURITY DEFINER` functions, each with a pinned `search_path`:
  - `app.user_id()` and `app.is_staff()`
  - `app.my_org_ids()`: any role, so stewards read.
  - `app.my_writable_org_ids()`: `member` and `admin` only.
  - `app.can_open_thread(thread, user)`: the owner, staff, or org roles by thread `visibility` (`team` for member and admin, `team_and_stewards` for all roles).

  The first four are executable by `anon` and `authenticated`. `can_open_thread` is deliberately granted to neither, because it takes the user as an argument for the owner-connected backend and answering about arbitrary users is a backend question.
- **0025** revokes everything on `public` tables and sequences from both roles (and the defaults for future tables). This stops Supabase's `/rest/v1` from exposing tables to every browser. It then grants back per table kind and writes. It raises an error if any table has no access decision, so new tables must be classified. Writes granted to `authenticated` only are contacts (insert and update), documents (insert), score adjustments (insert), `rfp_matches` (update), proposals (insert and update) and threads (insert). 0025 grants no DELETE; the later deletes are granted one table at a time by 0051 and 0052 (below).
- **0027** enables RLS on every `public` table, closed ones included, so an accidental grant still reads nothing. Rules by kind:
  - **Public:** 23 tables with `USING (true)`.
  - **Follows its parent:** `org_*` and `funder_*` children follow the org or funder, and `chunks` follows its document.
  - **Public unless hidden:** `orgs` and `funders`. An org's own people still see their hidden org, and staff see all.
  - **Public by flag:** `contacts`, `documents` and `org_identifiers` expose `is_public` rows to everyone, and the rest to that org's people and staff.
  - **Org-private:** `proposals` and `rfp_matches`.
  - **Own rows:** `users`, `org_members` and `threads`.
  - **Staff only:** the Import tables.
  - **Closed:** checkpoint and migration tables get no policy and no grant.

  Its write policies let a member or admin of the row's org (never a steward) write contacts, score adjustments and `rfp_matches` updates, with staff also allowed. The proposal and document-upload rules were later replaced by 0048 (above). Policies wrap `app.*` calls in `(SELECT …)` so Postgres evaluates them once per query. A final check fails the migration if a table readable by either role has no read policy, to avoid silent empty pages.
- **0028** and **0029** add org member management. Writes go through `SECURITY DEFINER` functions rather than table grants: `add_org_member`, `set_org_member_role` and `remove_org_member`. Each calls `app.can_manage_org` (staff or an admin of that org) first. They also enforce that an org always keeps an admin, that only someone who has signed in can be added, and that an admin or member belongs to one org. The `org_members_one_org_per_person` unique index backs the last rule even for the owner.
- **0042** adds `app.my_match_org_ids()` (admin and steward) and the `funder_matches` tables. Insert policies require `run_by = app.user_id()`, and there is no update grant. This is why only staff, stewards and admins can save a match run, and `matching.may_run` mirrors that rule on the owner pool. 0048 reuses the same function for proposals.
- **0044** folds the admin-visibility policies into single `users_read` and `org_members_read` policies, to avoid two permissive policies evaluated per row.
- **0048** changes proposal writes and vault uploads as described in [Who can write proposals](#who-can-write-proposals).
- **0051** and **0052** add the only `DELETE` grants to `authenticated`, each with a policy that holds the same line as the route:
  - `documents_delete` (0051): staff only, and only a private, org-owned `vault_upload`. `DELETE /documents/{id}` sits behind `require_staff` and runs on `PoolDep`.
  - `proposals_delete` (0052): the org's admins and stewards (`app.my_match_org_ids()`) and staff, the same people who may edit. `DELETE /proposals/{id}` calls `_editable` first, then deletes the row and its own saved Word versions in one transaction, keeping any draft another row still references.
  - `documents_delete_draft` (0052): lets those same people delete a private `proposal_draft` document of their org, while vault uploads stay staff-only.

  RLS refuses a delete by removing zero rows, not by raising an error, so the repository functions report "not deleted" and the route answers 404.

  `delete_vault_upload` (`app/repositories/documents.py`) runs on the caller pool in one transaction. It selects the private, org-owned `vault_upload` row, refuses with `DocumentInUse` (409) if chunks, extraction-log rows, document links or a proposal draft still reference it, deletes the row first so every foreign key is checked, and only then asks storage to move the file. If the file move fails the transaction rolls back (`FileNotRemoved`, 502). If the file is gone but the commit fails it raises `RowNotRemoved` (500) so a second delete finishes the job. `_remove_vault_file` in the route also refuses a path that is not in `org-vault/<org_id>/`.
- **0053** adds the `deleted_documents` log. An `AFTER DELETE ... FOR EACH ROW` trigger on `documents` (`app.log_document_delete`) copies the whole old row as `old_row` jsonb, with the `org_id`, `deleted_by = app.user_id()` and nullable `restored_by`/`restored_at` columns for a staff restore. The function is `SECURITY DEFINER` because the delete runs as the caller, who has no grant on the log, and it is revoked from `PUBLIC`. Because it is a trigger, it covers every delete path (vault delete, proposal delete, owner-pool code) and is rolled back with a refused delete, so a refused delete logs nothing. The table has RLS on and one `deleted_documents_staff` SELECT policy for staff, but no grant to `authenticated`: it is read through the owner pool. Ask Sangam's SQL catalog lists it in `KNOWN_EXCLUDED`, because private uploads would otherwise be queryable. The route and proposal delete move files to `trash/` in the bucket (`storage.trash`) rather than removing them, so a restore has something to restore.
- **0056** tightens `documents_insert` (a `WITH CHECK` alteration, not a new policy). On top of 0048's "org in `my_org_ids()` or staff", a non-null `storage_path` must start with `org-vault/<org_id>/`. A caller therefore cannot create a row for their own org that names another org's file, `staff-sources/` or `source-archive/` objects, because the service key that signs URLs can reach any object. The check is insert-only: `authenticated` has no UPDATE on `documents`. Rows written on the owner pool (library, staff datasets, seeds) are not reached by RLS, so signers and readers re-check with `storage.owned_split` (used by `GET /documents/{id}/file`, the vault reader and the proposal form code).

`InsufficientPrivilege` from a table a role has no grant on is mapped to a 403 `{"detail": "Not allowed"}` by an exception handler in `create_app`. Without that handler it would be a 500.

## Frontend edge

`frontend/proxy.ts` runs Supabase's `updateSession` (`lib/supabase/middleware.ts`) on every non-asset path. If `NEXT_PUBLIC_SUPABASE_URL` or `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` is missing (a bare local run), `updateSession` returns `NextResponse.next` at once. The proxy passes every request through, redirects nothing and never fails by itself, but nobody can sign in. The failure shows up downstream as "signed out": `/ask` renders its preview, `/import` (no longer guarded by the proxy in this case) fails its `/api/me` call and redirects to `/ask`, and the sign-in dialog says the Supabase keys are not set. See [Frontend](./frontend.md) for the details. With both keys present it refreshes the session cookie with `getClaims()` and redirects signed-out visitors on `/import` and its subpaths to `/auth/login?next=…`. `/ask` stays public: it shows a preview signed out and the workspace signed in.

The browser then sends credentials to the backend, which is where real enforcement happens. Two helpers build the header:

- `authHeaders()` (`lib/api/auth-headers.ts`, client side) returns `Authorization: Bearer <access token>` from the Supabase browser session, or no header when signed out.
- `serverAuthHeaders()` (`lib/api/auth-headers.server.ts`, server components) does the same from the server-side Supabase client's session.

Both switch to the local test login when `DEV_LOGIN` is true. `DEV_LOGIN` (`lib/devAuth.ts`) requires `NEXT_PUBLIC_SUPABASE_URL` to be unset and `NEXT_PUBLIC_DEV_AUTH=1`. In that mode they send `Bearer dev:<email>` from the `sangam-dev-as` cookie (one of the `admin`, `steward`, `member`, `stranger` `@local.test` users), or nothing if the cookie is not set. That header is only honoured by a backend that also has `SUPABASE_URL` unset and `DEV_AUTH` on. See [Frontend](./frontend.md).

## Not yet built

Treat these as unfinished, not as current behaviour:

- **Phase 2 items** (the plan's Part 2): a full per-route and per-table test matrix, grant and revoke functions with an audit log, screens for My organizations / org members / staff users, re-linking a recreated account with the same email, and email-domain matching or join requests. The `app.add_org_member`-style functions in 0028 exist and are tested, but the plan still lists the management screens as later work.
- Rollout (plan step 9) means running migrations first, then deploying the backend with `SUPABASE_URL` set and `DEV_AUTH` unset, then the frontend, then marking staff accounts. The plan is still marked draft.

Ask Sangam running as the caller (plan step 8) is now built via `ask_access`, `agent_caller` and the executor, and Ask memory and profile-mode matching follow it. Two caveats remain. The SQL catalog still tells the model that row security filters what it sees, so an empty result means "none you can see", never "none exist". And the other agents (Import, the proposal agent, and matching tools working on a stored organisation for a caller who passes `may_run`) still use the owner pool and rely on `CallerScope` and `may_run` checks.

## Tests

- `backend/tests/test_security.py` runs `AuthMiddleware` in a small app with a locally generated ES256 key and a patched JWKS. It covers a valid token resolving the user row and role `authenticated`, an expired or malformed token returning 401, no header giving `anon`, auth off giving the dev user only with `allow_dev_user` (otherwise `anon`), `Bearer dev` working only with both `dev_auth` and `allow_dev_user`, and open paths skipping verification.
- `backend/tests/test_access.py` covers the route and chat gates with the principal and thread claims faked: signed-out saving is 401, Import routes need staff or steward (`require_scout`), a new thread is claimed and the run knows who asked, `chat_scope` carries the caller's org roles, `ask_access` sets `agent_caller` to `authenticated` while `chat_access` leaves it unset, someone else's thread is 404 even for staff, free-question metering (only a caller outside every org is counted, the question past the limit is 429, Import chats are never metered, a limit of 0 lifts it, and a Save-card answer to a paused `remember` is free while a look-alike body, a resume with no interrupt, or no checkpointer is counted), and `CallerScope` predicates for member, steward, staff and nobody.
- `backend/tests/test_proposal_agent.py` covers `proposal_chat_access`: admin and steward may run their own chat (the run learns the proposal id), a member gets 403, a stranger 404, malformed or other-proposal thread ids 404, and two editors get separate chats that neither can open from the other. It also checks that proposal tools refuse a reader before touching the database.
- `backend/tests/test_permission_table.py` builds the real app and fails when a route uses a gate (`get_current_user`, `require_user`, `require_principal`, `require_staff`, `require_scout`, `chat_access`, `ask_access`, `proposal_chat_access`, including those wired through `AGENT_ACCESS`) that the "Who may do what" table in `docs/ARCHITECTURE.md` does not name. It also fails when a route has no gate and is not in the explicit open list (`/health`, `/me`, and the org and funder news routes), and when the table's columns are not `anon`, `member`, `admin`, `steward`, `staff`, `gate`. A new route therefore cannot ship ungated by accident.
- `backend/tests/test_agent_rls.py` is an integration suite for Ask Sangam's executor against the compose Postgres. With `agent_caller` set to a member of org A, `PsycopgExecutor` returns org A's private document and not org B's, nor a staff-only funder line. A user with no org, or no caller at all (anon), reads no private row. The connection returns to the pool as the owner with no claims. And every column in the SQL `CATALOG` is `SELECT`-able by `authenticated`, because the chat runs as the caller and a blocked column would break `SELECT *`.
- `backend/tests/test_caller_pool.py` covers `_db_identity` and `get_caller_pool` (unit). The `InsufficientPrivilege` to 403 mapping is also unit-tested. The integration tests prove a `CallerPool` connection runs as `anon` and cannot read `proposals`, that the connection returns as the owner with no claims, and that the access functions recognise the dev user.
- `backend/tests/test_deleted_documents.py` (integration) proves every delete of a `documents` row is logged with the whole row in `deleted_documents`, and that a vault delete whose file removal is refused (`FileNotRemoved`) logs nothing.
- `backend/tests/test_import_roles.py` covers Import by role on `CallerScope` with no database: the staff-only tools (`plan_import`, `run_import_now`, `import_run_summary`, `pending_resolutions`, `read_source_rows`, `read_workbook`, `record_registry_check`, `publish_brief`) return `REFUSED` for a member, a steward and a run with no caller before reaching the database, and a member cannot save NGO research or add to someone else's research (a member may replace another user's quick-scan draft from Ask). It also covers saving and promoting research by role: anyone signed in may save a funder, an NGO needs its steward (a new NGO is the team's to add), a member promotes one slug at a time, and `without_private` removes staff-spreadsheet and vault findings for non-staff.
- `backend/tests/test_ask_memory_rls.py` (integration) builds callers with `_db_identity` and checks `ask_memory` under RLS: org memory is read by its members but written only by its stewards and admins, a member's personal note is theirs alone, staff and strangers see none of it, a shared (team) chat is shown only its own org's rows, the per-person cap holds, and an edit cannot move a row to another author.
- `backend/tests/test_funder_pool_flow.py` includes a check that `Scout.research` runs with `chat_scope` set to `job.WORKER`, a staff scope for the worker's user id, and that a filled placeholder is saved as `job.WORKER`.
- `backend/tests/test_rls.py` is an integration suite against the compose Postgres on `localhost:5433`, in one rolled-back transaction. It builds orgs A and B, a hidden org, one person per role and private rows. It then asserts per-role visibility for contacts, documents, chunks, proposals, hidden orgs, threads and Import tables. For proposals it checks that members of other orgs and signed-out callers see nothing, that only admins, stewards and staff can insert or update (members are refused), and that every role in the org uploads to its Doc Vault. For uploads it also checks that a member or staff user can name a file only under `org-vault/<own org id>/` (other orgs' folders, a prefix lookalike such as `<id>0`, `source-archive/` and `staff-sources/` raise `InsufficientPrivilege`). For deletes it checks that only staff remove a vault upload, that even staff remove nothing but a private org-owned `vault_upload` (zero rows otherwise), and that a signed-out delete raises. It also tests steward read-only behaviour elsewhere, member-write isolation, the org-member management functions, the last-admin rule, and match-run saving.

For running these suites, see [Testing overview](../testing/overview.md). For how migrations are applied, see [Data and Migrations](./data-and-migrations.md).

## Safe-change checklist

- A new REST route should take `PoolDep` and a gate such as `require_principal` or `require_staff`. Use `OwnerPoolDep` only for identity work, and when you do, filter with `CallerScope`.
- A new table needs a decision in `0025`'s lists, which fails the migration otherwise, and a read policy, which `0027`'s check requires for any table either role can read. Migrations such as 0041, 0042 and 0048 enable RLS and add or alter policies for their own tables.
- Changing who may edit a proposal means changing these together: the RLS policies (`proposals_insert`, `proposals_update`, and `proposals_delete` and `documents_delete_draft` from 0052), `CallerScope.can_edit_proposal`, and the SQL `can_edit` expression in the proposals repository. `proposal_chat_access` and `require_edit` follow from them.
- A new route needs a row in the "Who may do what" table in `docs/ARCHITECTURE.md`, or `test_permission_table.py` fails.
- A new path that deletes `documents` rows is already logged by the 0053 trigger, but it must also hold its own RLS line: `documents_delete` and `documents_delete_draft` are the only DELETE policies. A new table that stores deleted or private data should stay out of Ask's catalog (`KNOWN_EXCLUDED`) unless it is safe for every caller to query.
- A new place that writes a `documents.storage_path` on the owner pool must keep the path inside the row's own folder, since RLS (0056) only checks caller inserts; signers use `storage.owned_split`.
- A new Ask catalog column or table must be `SELECT`-able by `authenticated`, which `test_agent_rls.py` checks.
- A new agent or Import tool that touches private data on the owner pool must check `scope()` (or `chat_scope`) itself. A new agent route needs an entry in `AGENT_ACCESS`.
- A new background process that runs agent tools (like the pool worker) has no middleware: it must open its own pool, assign `db_pool.pool`, and set `chat_scope` itself. Give it its own `users` row (as 0069 does) rather than reusing the dev user or leaving `user_id` empty, and keep that row out of `is_staff` unless Postgres policies must treat it as staff.
- A new test or fixture that wipes `users` must keep the worker row, as `db/scripts/truncate_all.sql` does.
- Never set `DEV_AUTH` or `ALLOW_DEV_USER` in a deployed environment.
