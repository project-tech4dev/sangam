# Tests

Run from `backend/`: `pytest`, `pytest tests/test_orgs.py`, `pytest -k "score"`, `pytest -m "not integration"`; then `ruff check .`.

`asyncio_mode = "auto"` — async tests need no `@pytest.mark.asyncio`. **Unit tests never
touch a database**: `client_for(*routers)` builds a router-only FastAPI app with no lifespan
(no pool, no agent, no model) and overrides three dependencies — `get_current_user`, `get_principal`
(the dev user), and `get_pool` with a `_SentinelPool` that raises on any attribute access. Routers take the pool
as `PoolDep`, so that one override covers every router; monkeypatch the `repositories/`
function rather than the pool. `tests/test_migration_integrity.py` and
`tests/test_sql_integration.py` carry the `integration` mark.

## Evals

```bash
make evals                          # golden questions through the real agent (COSTS MONEY)
make evals TAG=canary               # the cheap subset
make evals TAG=import               # Import canaries, only by tag: one funder, one NGO, ~15 min (needs TAVILY_API_KEY)
make evals TAG=cost                 # cases with call budgets (Better Life Foundation, ~$0.90 a run)
make evals K=org-count              # one case, by pytest -k
make evals TAG=analyst ARM=web,ask-web,ask-v2  # analyst eval: arms, each claim checked against its evidence (ANALYST_CASES)
make improve-ask-gate BRANCH=<ref> LEVEL=l1|l2|l3 TARGETS=<id>  # an Ask fix vs master: L1 targets ~$2, L2 regression ~$6–10, L3 full ~$18;
                                    # Opus unless EVAL_MODEL=anthropic:claude-sonnet-5-5 (production's tier)
                                    # ENV=staging reads production's data, read-only: staff cases only, nothing reused
```

`tests/evals/` is a third tier: golden questions run through the **real agent**, so they cost
money. They carry the `eval` mark and are skipped unless `--run-evals` is passed. That is a
conftest flag rather than an `addopts` filter on purpose — a command-line `-m` *replaces*
addopts' `-m`, so `pytest -m integration` would otherwise start billing model calls. `make
evals` runs them on the host venv, because the image installs runtime dependencies only and
has no pytest. A case with `expected_failure` is `xfail(strict=True)`: when the underlying
data bug is fixed the case passes, pytest reports XPASS as a failure, and the marker gets
deleted.

With Langfuse keys set, the selected cases run **once**, as a dataset experiment on `ask-golden`
(`tests/evals/experiment.py`), under environment `eval` and named `branch-sha`, so two runs compare
side by side in Langfuse with their cost. `golden.jsonl` stays the source of truth; the dataset is a copy.
A case's `max_calls` / `max_large_result_reads` fail it; its token counts are only reported.

## CI

**CI** (`.github/workflows/ci.yml`) runs all of the above on every PR, plus the integration tier against a
fresh pgvector Postgres and the frontend's Vitest suite, and uploads all three coverage reports to Codecov.
`codecov.yml` gates `backend` and `frontend` separately: a PR fails if it lowers either one's coverage by more
than 1%, falls under 75% overall, or covers under 75% of the lines it changes, on either side.
