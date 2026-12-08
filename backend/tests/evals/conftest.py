"""Gating for the agent evals: real model calls, so never by accident."""

from __future__ import annotations

import json
import os
import pathlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import psycopg
import psycopg_pool
import pytest
from psycopg.rows import dict_row

import app.db.pool as db_pool
from app.core.config import Settings
from app.integrations.tracing import configure_langfuse
from tests.evals.report import ANALYST_KEY, SUMMARY_KEY

CASES_DIR = pathlib.Path(__file__).parent / "cases"
DSN = os.environ.get("TEST_DATABASE_URL", "postgresql://sangam:sangam@localhost:5433/sangam")
# Evals may run against staging, so nothing they open can write.
READ_ONLY = "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"
# Where the agent evals leave {case id: output} and the Langfuse run URL for the summary.
# The analyst eval's {arm: figures} and its Langfuse run URLs.
# Private questions (the Shared Drive copy) when set; the public synthetic examples otherwise.
ANALYST_CASES = os.environ.get("ANALYST_CASES") or str(CASES_DIR / "analyst" / "example.jsonl")

# Which env var must hold a key for a given model provider.
PROVIDER_KEYS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "google_genai": "GOOGLE_API_KEY",
}


def pytest_addoption(parser):
    parser.addoption(
        "--run-evals",
        action="store_true",
        default=False,
        help="run the agent evals (real model calls — these cost money)",
    )
    parser.addoption(
        "--eval-tag",
        action="store",
        default="",
        help="only run eval cases carrying this tag (e.g. canary)",
    )
    parser.addoption(
        "--arm",
        action="store",
        default="ask-web",
        help="analyst eval arms, comma-separated: ask-v2, ask-v2-quick, ask-web, web",
    )
    parser.addoption(
        "--split",
        action="store",
        default="",
        choices=("", "dev", "held_out"),
        help="analyst eval: only the dev or held_out cases (tests/evals/compare.py::split)",
    )


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-evals"):
        return
    skip = pytest.mark.skip(reason="agent eval; pass --run-evals to run (costs money)")
    for item in items:
        if "eval" in item.keywords:
            item.add_marker(skip)


def load_analyst_cases(tag: str) -> list[dict]:
    """Only on --eval-tag analyst, so a plain `make evals` never bills the web arm."""
    if tag != "analyst":
        return []
    lines = pathlib.Path(ANALYST_CASES).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def load_cases(tag: str = "") -> list[dict]:
    cases = [
        json.loads(line)
        for path in sorted(CASES_DIR.glob("*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [c for c in cases if not tag or tag in c.get("tags", [])]


@pytest.fixture(scope="session")
def eval_settings() -> Settings:
    settings = Settings()
    provider = settings.model.split(":", 1)[0]
    key = PROVIDER_KEYS.get(provider)
    if key and not os.environ.get(key):
        pytest.skip(f"{key} is not set, so {settings.model} cannot be called")
    # Before any agent is built: the first Langfuse client wins, and one built later has no masking.
    if settings.langfuse_enabled and not configure_langfuse(settings):
        settings = settings.model_copy(update={"langfuse_public_key": "", "langfuse_secret_key": ""})
    return settings


def pytest_terminal_summary(terminalreporter, config):
    from tests.evals.report import lines

    analyst = config.stash.get(ANALYST_KEY, None)
    if analyst:
        figures, urls = analyst
        terminalreporter.write_line("")
        for line in lines(figures):
            terminalreporter.write_line(line)
        for url in urls:
            terminalreporter.write_line(f"Langfuse run: {url}")
    summary = config.stash.get(SUMMARY_KEY, None)
    if not summary:
        return
    results, url = summary
    write = terminalreporter.write_line
    write("")
    write(f"{'case':<34} {'pass':>4} {'tools':>5} {'model':>5} {'in tok':>8} {'cache rd':>8} {'out tok':>7} {'secs':>6}  calls")
    for case_id, out in results.items():
        s = out.get("stats", {})
        calls = " ".join(f"{t}×{n}" for t, n in sorted(s.get("tool_calls", {}).items()))
        write(
            f"{case_id[:34]:<34} {'ok' if not out.get('failures') else 'FAIL':>4} {s.get('total_tool_calls', 0):>5} "
            f"{s.get('model_calls', 0):>5} {s.get('input_tokens', 0):>8} {s.get('cache_read_tokens', 0):>8} "
            f"{s.get('output_tokens', 0):>7} {s.get('seconds', 0):>6}  {calls}"
        )
        for warning in out.get("warnings", []):
            write(f"{'':<34} note: {warning}")
    write(f"Langfuse run (cost per case, compare runs): {url}" if url else "Langfuse off: no run recorded")


async def read_only(conn) -> None:
    await conn.execute(READ_ONLY)


@asynccontextmanager
async def agent_pool() -> AsyncIterator[None]:
    """A read-only pool as the agent's own, for one case; opened in the loop that runs it."""
    pool = psycopg_pool.AsyncConnectionPool(
        DSN, min_size=1, max_size=3, open=False, configure=read_only,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
    )
    await pool.open()
    db_pool.pool = pool
    try:
        yield
    finally:
        await pool.close()
        db_pool.pool = None


@pytest.fixture(scope="session")
def slug_ids() -> dict[str, str]:
    """slug -> id, for every citable entity."""
    try:
        with psycopg.connect(DSN, connect_timeout=3, row_factory=dict_row) as conn:
            mapping = {}
            for kind, table in (("org", "orgs"), ("funder", "funders")):
                for row in conn.execute(f"SELECT id, slug FROM {table}").fetchall():
                    mapping[f"{kind}:{row['slug']}"] = f"{kind}:{row['id']}"
            return mapping
    except psycopg.OperationalError:
        pytest.skip("eval database not reachable (TEST_DATABASE_URL)")


@pytest.fixture(scope="session")
def db():
    try:
        with psycopg.connect(DSN, connect_timeout=3, row_factory=dict_row, autocommit=True) as conn:
            conn.execute(READ_ONLY)
            yield conn
    except psycopg.OperationalError:
        pytest.skip("eval database not reachable (TEST_DATABASE_URL)")
