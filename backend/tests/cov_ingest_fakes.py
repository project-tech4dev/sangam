"""A scripted pool for Import tool tests: each query is answered by the first rule whose text it contains."""

from __future__ import annotations

from contextlib import asynccontextmanager, contextmanager
from types import SimpleNamespace
from typing import Any

from app.core.security import CallerScope, chat_scope


@contextmanager
def running_as(scope: CallerScope | None):
    token = chat_scope.set(scope)
    try:
        yield
    finally:
        chat_scope.reset(token)


class ScriptConn:
    """Rules are (substring, answers); each match takes the next answer and the last one repeats."""

    def __init__(self, rules: list[tuple[str, Any]] | None = None):
        self.rules = [(needle, list(answers) if isinstance(answers, tuple) else [answers])
                      for needle, answers in (rules or [])]
        self.calls: list[tuple[str, Any]] = []

    def on(self, needle: str, *answers: Any) -> ScriptConn:
        self.rules.insert(0, (needle, list(answers)))
        return self

    def _answer(self, sql: str) -> Any:
        for needle, answers in self.rules:
            if needle in sql:
                if isinstance(answers[0], BaseException):
                    raise answers.pop(0) if len(answers) > 1 else answers[0]
                return answers.pop(0) if len(answers) > 1 else answers[0]
        return []

    async def execute(self, sql: str, params: Any = ()) -> SimpleNamespace:
        self.calls.append((sql, params))
        rows = self._answer(sql)
        if isinstance(rows, dict) or rows is None:
            rows = [] if rows is None else [rows]

        async def one():
            return rows[0] if rows else None

        async def all_():
            return list(rows)

        return SimpleNamespace(fetchone=one, fetchall=all_)

    @asynccontextmanager
    async def transaction(self):
        yield

    def sql(self, needle: str) -> list[tuple[str, Any]]:
        return [(s, p) for s, p in self.calls if needle in s]


class ScriptPool:
    def __init__(self, conn: ScriptConn | None = None):
        self.conn = conn or ScriptConn()

    @asynccontextmanager
    async def connection(self):
        yield self.conn


class BrokenPool:
    """A pool whose connection fails: the tool must return its failure, not raise."""

    @asynccontextmanager
    async def connection(self):
        raise RuntimeError("database down")
        yield  # pragma: no cover


def patch_catalog(monkeypatch, name, value):
    """A name the catalog tools import from catalog_save is looked up in both modules."""
    from app.ingest.catalog import save as catalog_save
    from app.ingest.tools import catalog_tools

    for module in (catalog_tools, catalog_save):
        if hasattr(module, name):
            monkeypatch.setattr(module, name, value)


async def save_in_run(payload: dict[str, Any], scope: CallerScope | None = None,
                      top_up: str | None = None, own_domains: tuple[str, ...] = ("example.org",)) -> tuple[str, Any]:
    """A researcher's run: its findings recorded into the draft, then save_research with the rest as arguments.
    `top_up` and `own_domains` are what research_goals set: the fixtures' funder publishes on example.org."""
    from app.ingest.reading import seen
    from app.ingest.research import draft
    from app.ingest.tools.research_tools import save_research

    head = {k: v for k, v in payload.items() if k not in ("findings", "gaps", "unplaced")}
    with running_as(scope), draft.drafting() as current:
        current.slug = top_up
        current.own_domains = list(own_domains)
        seen.note(*(f.get("source_url") for f in payload.get("findings") or [] if isinstance(f, dict)))  # its reads
        reply = draft.record(current, payload.get("findings"), payload.get("gaps"), payload.get("unplaced"))
        assert "Refused" not in reply, reply
        return await save_research.ainvoke(head), current


def prior_row(findings: list[dict] = (), **over: Any) -> dict[str, Any]:
    """Today's entity_research row as save_research reads it back."""
    return {"status": "partial", "entity_kind": "funder", "stopped_reason": "Stopped early.",
            "fact_count": len(findings), "researched_by": None, "findings": list(findings), "gaps": [],
            "sources_read": [], "snapshot_ids": [], "supersedes": [], **over}
