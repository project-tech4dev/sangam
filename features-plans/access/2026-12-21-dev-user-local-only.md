# Plan: the dev user only where it was switched on (#693)

## Problem

When `SUPABASE_URL` is empty, `resolve_principal` (`backend/app/core/security.py:88`) skips sign-in and every
request runs as `DEV_USER`, who is staff. Nothing stops this on a deployed host: if the variable goes missing,
the backend starts normally and anyone who reaches it is staff, with no login.

`DEV_AUTH` has the same gap: with it on, `Authorization: Bearer dev` is the staff dev user even with sign-in on.
Only a comment in `config.py` says "Never set when deployed".

## Goal

The dev user exists only when someone deliberately switched it on for local development. Anywhere else, a
backend with sign-in off refuses to start and says why (fail closed).

## 1. A new switch in `backend/app/core/config.py`

Next to `dev_auth`:

```python
allow_dev_user: bool = False   # local only: sign-in may be off, and requests run as the dev user
```

- Off by default, so Vercel, AWS and any new host get `False` without anyone remembering to set it.
- `ALLOW_DEV_USER=1` turns it on.

## 2. The check at startup, in `backend/app/core/lifespan.py`

A small function next to `_warn_on_shared_storage`, called as the first line of `lifespan`, before the pool opens:

```python
def refuse_open_auth(settings: Settings) -> None:
    if settings.allow_dev_user:
        return
    if not settings.auth_enabled:
        raise RuntimeError(
            "SUPABASE_URL is empty, so sign-in is off. Set SUPABASE_URL on this host. ALLOW_DEV_USER is for "
            "local development only; setting it on a deployed host makes every request staff."
        )
    if settings.dev_auth:
        raise RuntimeError(
            "DEV_AUTH is on, so `Bearer dev` would sign in as staff. Unset DEV_AUTH on this host. ALLOW_DEV_USER "
            "is for local development only; setting it on a deployed host makes every request staff."
        )
```

It closes two holes:

- `SUPABASE_URL` empty: everyone is staff.
- `DEV_AUTH` on: anyone sending `Bearer dev` is staff.

## 3. A second check in `security.py`

`resolve_principal` returns `DEV_USER`, or a `@local.test` user, only when `allow_dev_user` is on. Without it,
sign-in off means anonymous, and `Bearer dev` is checked like any other token (401). The startup check is the
loud signal; this is the backstop for a server that starts without running `lifespan`.

| Place today | Today | After |
|---|---|---|
| Sign-in off (`SUPABASE_URL` empty) | `DEV_USER` | `DEV_USER` only with `allow_dev_user`, otherwise anonymous |
| Sign-in off + `Bearer dev:<email>` | `@local.test` user | only with `allow_dev_user`, otherwise anonymous |
| Sign-in on + `DEV_AUTH` + `Bearer dev` | `DEV_USER` | only with `allow_dev_user`, otherwise verified as a normal token (401) |

## 4. Turn the switch on for local development only

| Where | Change | Why |
|---|---|---|
| `docker-compose.yml` (backend `environment`, next to `DEV_AUTH`) | `ALLOW_DEV_USER: ${ALLOW_DEV_USER:-1}` | `make up` keeps working, with or without Supabase; also covers `make up ENV=staging`, which runs locally |
| `Makefile`, `dev-backend` | add `ALLOW_DEV_USER=1` | uvicorn run outside Docker |
| `.env.example` | `ALLOW_DEV_USER=` with a "local only, never on a deployed host" comment | so people know it exists |

Deployed hosts don't change: Vercel reads its own env settings and AWS (`deploy/aws/compose.yaml`) its own
`.env`, and neither will have `ALLOW_DEV_USER`.

## 5. Tests

New, in `backend/tests/test_cov_core_lifespan.py`:

1. `SUPABASE_URL` empty, switch off: startup raises.
2. `DEV_AUTH` on, switch off: startup raises.
3. `SUPABASE_URL` empty, switch on: starts normally (local dev still works).
4. `SUPABASE_URL` set, `DEV_AUTH` off, switch off: starts normally (production).

New, in `backend/tests/test_security.py`:

5. Sign-in off, switch off: a request is anonymous, not the dev user.
6. `DEV_AUTH` on, switch off: `Bearer dev` gets 401.

Existing tests to adjust, each turning the switch on:

- `test_the_lifespan_opens_everything_and_closes_it` and `test_no_flush_when_no_agent_was_built`
  (`test_cov_core_lifespan.py`) build `Settings(...)` with no `SUPABASE_URL`.
- `test_auth_off_means_the_dev_user` (`test_security.py`).
- The `Bearer dev:admin@local.test` test in `test_proposal_agent.py`.

Other unit tests don't start the app (`client_for` has no lifespan), and the evals pass `DEV_USER` directly, so
neither is affected.

## 6. Docs

- `CLAUDE.md`, "Auth verifies Supabase tokens": an empty `SUPABASE_URL` or `DEV_AUTH` refuses to boot without
  `ALLOW_DEV_USER`.
- `docs/ARCHITECTURE.md`, auth section: the rule and why (fail closed).
- `docs/CHANGELOG.md`: one line.

## 7. How to check it

- Start a backend with `SUPABASE_URL=` and no switch: it refuses to start with the message above.
- Add `ALLOW_DEV_USER=1`: it starts as the dev user, so local mode still works.
- `make up`: works as before.
- `pytest tests/test_cov_core_lifespan.py tests/test_security.py`: the six new cases pass.

## Before deploying

If production's backend were running without `SUPABASE_URL`, it would stop starting after this change. That is
the point, but first check that the `sangam-backend` Vercel env has `SUPABASE_URL` set and `DEV_AUTH` unset.
