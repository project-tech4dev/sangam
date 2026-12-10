import io
from contextlib import asynccontextmanager
from types import SimpleNamespace

import openpyxl
import pytest

from app.ingest.funder_data import csr, mca, themes

TAXONOMY = [
    {"id": 1, "kind": "domain", "code": "health", "label": "Health", "parent": None, "domain": "health"},
    {"id": 2, "kind": "theme", "code": "eye-care", "label": "Eye care", "parent": "health", "domain": "health"},
    {"id": 4, "kind": "population", "code": "elderly", "label": "Elderly", "parent": None, "domain": None},
]


class Conn:
    def __init__(self, pool):
        self.pool = pool

    async def execute(self, sql, params=None):
        if sql in self.pool.fail:
            raise RuntimeError("refused")
        self.pool.writes.append((sql, params))
        rows = self.pool.reads.get(sql, [])
        return SimpleNamespace(fetchall=lambda: _value(rows))

    async def executemany(self, sql, rows):
        self.pool.writes += [(sql, r) for r in rows]

    @asynccontextmanager
    async def transaction(self):
        yield

    @asynccontextmanager
    async def cursor(self):
        yield self


async def _value(v):
    return v


class Pool:
    def __init__(self, reads, fail=()):
        self.reads, self.fail, self.writes = reads, set(fail), []

    @asynccontextmanager
    async def connection(self):
        yield Conn(self)

    def sent(self, sql):
        return [p for s, p in self.writes if s == sql]


class Model:
    def __init__(self, answer):
        self.answer = answer

    def with_structured_output(self, *_, **__):
        return self

    async def ainvoke(self, _messages):
        if isinstance(self.answer, Exception):
            raise self.answer
        return themes.Lines(results=self.answer)


def lines(*ids):
    return [{"id": i, "funder_id": 7, "kind": "project", "domain": "health", "project": f"line {i}", "partner": None}
            for i in ids]


@pytest.fixture(autouse=True)
def promotions(monkeypatch):
    """Each applied write opens a promotion so staff can undo it; recorded here, since the fake pool has no table."""
    opened = []

    async def start(_conn, research_id, slug, user_id):
        opened.append(slug)
        return len(opened)

    async def finish(_conn, _promotion_id):
        return True

    monkeypatch.setattr(themes.undo, "start", start)
    monkeypatch.setattr(themes.undo, "finish", finish)
    return opened


@pytest.fixture
def model(monkeypatch):
    def use(answer):
        monkeypatch.setattr(themes, "resolve_model", lambda _name: Model(answer))
        monkeypatch.setattr(themes, "get_settings", lambda: SimpleNamespace(research_model="m"))
    return use


async def test_themes_saves_a_fit_notes_a_misfit_and_leaves_an_unanswered_line(model):
    # Once saved, the funder's one themed line carries eye care, so its tags are the theme and the line's population.
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: lines(10, 11, 12),
                 themes.LINE_THEMES: [{"funder_id": 7, "tag": 2, "n": 1}]})
    model([themes.Line(id=10, code="eye-care", populations=["elderly", "nobody"]), themes.Line(id=11, code="unclear")])
    stats = await themes.run(pool, funder=None, apply=True, today="2026-12-02")
    assert stats == {"lines": 3, "themed": 1, "no fit": 1, "not answered": 1, "tags held": 2, "tags dropped": 0}
    assert pool.sent(themes.SET_THEME) == [{"id": 10, "theme": 2, "domain": 1, "note": "activity classifier 2026-12-02"}]
    assert pool.sent(themes.SET_NO_FIT) == [{"id": 11, "note": themes.NO_FIT}]
    assert [p[:2] for p in pool.sent(themes.TAG)] == [(7, 2), (7, 4)]


async def test_a_theme_from_another_domain_stays_open_and_each_save_is_a_promotion(model, promotions):
    pool = Pool({themes.TAXONOMY: TAXONOMY + [
        {"id": 5, "kind": "domain", "code": "education", "label": "Education", "parent": None, "domain": "education"},
        {"id": 6, "kind": "theme", "code": "school", "label": "School", "parent": "education", "domain": "education"},
    ], themes.LINES: lines(10, 11)})
    model([themes.Line(id=10, code="school"), themes.Line(id=11, code="eye-care")])
    stats = await themes.run(pool, funder=None, apply=True, today="2026-12-02")
    assert stats == {"lines": 2, "themed": 1, "domain mismatch": 1, "tags held": 0, "tags dropped": 0}
    assert [p["id"] for p in pool.sent(themes.SET_NO_FIT)] == []
    assert promotions == ["csr-funder-data themes"] * 2  # the lines' save, then the funder's tags


async def test_themes_dry_run_asks_no_model_for_the_whole_catalog():
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: lines(10, 11)})
    assert (await themes.run(pool, funder=None, apply=False, today="d"))["lines"] == 2


async def test_themes_dry_run_for_one_funder_asks_but_writes_nothing(model):
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: lines(10)})
    model([themes.Line(id=10, code="eye-care")])
    assert (await themes.run(pool, funder=7, apply=False, today="d"))["themed"] == 1
    assert pool.sent(themes.SET_THEME) == []


async def test_a_failed_model_call_or_save_leaves_its_lines_for_the_next_run(model):
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: lines(10)})
    model(RuntimeError("overloaded"))
    assert (await themes.run(pool, funder=None, apply=True, today="d"))["not answered"] == 1
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: lines(10)}, fail=[themes.SET_THEME])
    model([themes.Line(id=10, code="eye-care")])
    assert (await themes.run(pool, funder=None, apply=True, today="d"))["chunk failed"] == 1


def workbook(*rows):
    book = openpyxl.Workbook()
    for r in [("FY", "Company"), *rows]:
        book.active.append(r)
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


async def test_mca_run_writes_a_matched_funders_years_only_when_applied(monkeypatch, promotions):
    async def read(_bucket, _key):
        return workbook(("2022-23", "Acme Ltd", *[None] * 6, 100, 2, 2, 1))
    monkeypatch.setattr(mca.storage, "read", read)
    reads = {mca.FUNDER_NAMES: [{"id": 1, "names": ["Acme Ltd"]}], mca.HAVE: []}

    dry = Pool(reads)
    result = await mca.run(dry, apply=False, today="2026-12-02")
    assert (result["funders matched"], result["rows"]) == (1, 1)
    assert dry.sent(mca.UPSERT) == []

    wet = Pool(reads)
    await mca.run(wet, apply=True, today="2026-12-02")
    assert [r[:2] for r in wet.sent(mca.UPSERT)] == [(1, "FY2022-23")]
    assert promotions == ["csr-funder-data mca"]

    other = Pool(reads)
    assert (await mca.run(other, funder=2, apply=False, today="2026-12-02"))["rows"] == 0


async def test_mca_run_stops_when_the_workbook_is_missing(monkeypatch):
    async def read(_bucket, _key):
        return None
    monkeypatch.setattr(mca.storage, "read", read)
    with pytest.raises(SystemExit):
        await mca.run(Pool({}), apply=True, today="d")


@pytest.fixture
def steps(monkeypatch):
    calls = []

    class FakePool:
        async def open(self):
            pass

        async def close(self):
            calls.append("closed")

    async def mca_run(_pool, **kw):
        calls.append(("mca", kw["apply"]))
        return {"rows": 1, "held": [(1, "FY2022-23", "prescribed_csr", 5, 20, "differs more than 2x")],
                "skipped": [("company matched by several funders", 2, ["ACME LTD"])]}

    async def themes_run(_pool, **kw):
        calls.append(("themes", kw["funder"]))
        return {"lines": 0}

    async def sectors_run(_pool, **kw):
        calls.append(("sectors", kw["apply"]))
        return {"tags added": 0}

    async def match_main(org):
        calls.append(("match", org))

    monkeypatch.setattr(csr, "make_pool", lambda *_a, **_k: FakePool())
    monkeypatch.setattr(csr, "get_settings", lambda: SimpleNamespace(database_url="x"))
    monkeypatch.setattr(csr.mca, "run", mca_run)
    monkeypatch.setattr(csr.themes, "run", themes_run)
    monkeypatch.setattr(csr.sectors, "run", sectors_run)
    monkeypatch.setattr(csr.match, "main", match_main)
    return calls


async def test_a_dry_run_skips_match_and_writes_held_figures_for_a_person(steps, tmp_path, capsys):
    await csr.main(list(csr.STEPS), funder=7, org=None, apply=False, out=str(tmp_path))
    assert steps == [("mca", False), ("themes", 7), ("sectors", False), "closed"]
    assert "Dry run" in capsys.readouterr().out
    assert "differs more than 2x" in (tmp_path / "mca_held.csv").read_text()
    assert "several funders" in (tmp_path / "mca_skipped.csv").read_text()


async def test_an_applied_run_does_only_the_steps_asked_and_matches_last(steps):
    await csr.main(["themes", "match"], funder=None, org="acme", apply=True, out=None)
    assert steps == [("themes", None), "closed", ("match", "acme")]
