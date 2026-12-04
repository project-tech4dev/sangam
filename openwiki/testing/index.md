# Files

- [Testing](overview.md) - How the backend test suite is split into unit tests (no database), integration tests (compose Postgres on :5433) and evals (real model calls that cost money), how the frontend Vitest suite and the per-component Codecov thresholds work, how CI and dependency review check every PR (CI never deploys), which fakes the unit tests use, and which tests pin the system's architecture, security, tool-surface, proposal-copilot, source-check refresh, funder-pool and foreign-funder-data invariants.
