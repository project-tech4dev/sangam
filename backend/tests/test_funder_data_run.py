import json
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from app.ingest.catalog import matcher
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
        rows = self.last = self.pool.reads.get(sql, [])
        return SimpleNamespace(fetchall=lambda: _value(rows), fetchone=lambda: _value(rows[0] if rows else None))

    async def fetchall(self):
        return self.last

    async def executemany(self, sql, rows):
        self.pool.writes += [(sql, r) for r in rows]

    rowcount = 0
    last: list = []

    @asynccontextmanager
    async def transaction(self, force_rollback=False):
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
def no_taxonomy(monkeypatch):
    async def taxonomy(_pool):
        return themes.matching.Taxonomy([], [])
    monkeypatch.setattr(themes.matching, "taxonomy", taxonomy)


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
                 themes.LINE_THEMES: [{"funder_id": 7, "tag": 2, "via": "theme", "filed": False, "complete": False,
                                       "lines": 1, "amount": None, "unpriced": 1}]})
    model([themes.Line(id=10, code="eye-care", populations=["elderly", "nobody"]), themes.Line(id=11, code="unclear")])
    stats = await themes.run(pool, funder=None, apply=True, today="2026-12-02")
    assert stats == {"lines": 3, "asked": 3, "themed": 1, "no fit": 1, "not answered": 1, "tags held": 2, "tags dropped": 0,
                     "made stated": 0, "restored": 0}
    assert pool.sent(themes.SET_THEME) == [{"id": 10, "theme": 2, "domain": 1, "note": "activity classifier 2026-12-02"}]
    assert pool.sent(themes.SET_NO_FIT) == [{"id": 11, "note": themes.NO_FIT}]
    assert [p[:2] for p in pool.sent(themes.TAG)] == [(7, 2), (7, 4)]


@pytest.mark.parametrize("open_", [True, False])
async def test_a_save_s_theming_joins_its_promotion_unless_that_is_undone(model, promotions, monkeypatch, open_):
    joined = []

    async def resume(_conn, promotion_id):
        joined.append(promotion_id)
        return open_
    monkeypatch.setattr(themes.undo, "resume", resume)
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: lines(10)})
    model([themes.Line(id=10, code="eye-care")])
    await themes.run(pool, funder=7, apply=True, today="d", join=88)
    assert joined == [88, 88]  # the lines' save, then the funder's tags
    assert promotions == ([] if open_ else ["csr-funder-data themes"] * 2)  # its own only once the save is undone


EDUCATION = [
    {"id": 5, "kind": "domain", "code": "education", "label": "Education", "parent": None, "domain": "education"},
    {"id": 6, "kind": "theme", "code": "school", "label": "School", "parent": "education", "domain": "education"},
]


async def test_a_theme_outside_a_researched_domain_is_noted_no_fit_and_each_save_is_a_promotion(model, promotions):
    pool = Pool({themes.TAXONOMY: TAXONOMY + EDUCATION, themes.LINES: lines(10, 11)})
    model([themes.Line(id=10, code="school"), themes.Line(id=11, code="eye-care")])
    stats = await themes.run(pool, funder=None, apply=True, today="2026-12-02")
    assert stats == {"lines": 2, "asked": 2, "themed": 1, "domain mismatch": 1, "tags held": 0, "tags dropped": 0,
                     "made stated": 0, "restored": 0}
    assert pool.sent(themes.SET_NO_FIT) == [{"id": 10, "note": themes.NO_FIT}]
    assert promotions == ["csr-funder-data themes"] * 2  # the lines' save, then the funder's tags


async def test_an_answer_outside_a_domain_read_from_the_filed_clause_replaces_it(model):
    filed = [{**line, "classified_by": "filed_sector"} for line in lines(10, 11, 12)]
    pool = Pool({themes.TAXONOMY: TAXONOMY + EDUCATION, themes.LINES: filed})
    model([themes.Line(id=10, code="school"), themes.Line(id=11, code="education"), themes.Line(id=12, code="others")])
    stats = await themes.run(pool, funder=None, apply=True, today="d")
    assert (stats["themed"], stats["domain only"], stats["no fit"]) == (1, 1, 1) and "domain mismatch" not in stats
    over = f"{themes.OVER_FILED} health"
    assert pool.sent(themes.REPLACE_THEME) == [{"id": 10, "theme": 6, "domain": 5, "note": f"activity classifier d; {over}"}]
    assert pool.sent(themes.REPLACE_DOMAIN) == [{"id": 11, "domain": 5, "note": f"{themes.DOMAIN_ONLY}; {over}"}]
    assert pool.sent(themes.SET_NO_FIT) == [{"id": 12, "note": themes.NO_FIT}]
    assert pool.sent(themes.SET_THEME) == pool.sent(themes.SET_DOMAIN) == []


async def test_lines_sharing_a_project_and_sector_are_asked_once_and_all_saved(monkeypatch):
    sent = []
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: [
        {**line, "project": "Eye Camps", "sector": "Health care"} for line in lines(10)] + [
        {**line, "project": "eye camps", "sector": "Health care"} for line in lines(11)] + lines(12)})
    m = Model([themes.Line(id=10, code="eye-care"), themes.Line(id=12, code="eye-care")])

    async def ainvoke(messages):
        sent.extend(json.loads(messages[1][1]))
        return themes.Lines(results=m.answer)
    m.ainvoke = ainvoke
    monkeypatch.setattr(themes, "resolve_model", lambda _name: m)
    monkeypatch.setattr(themes, "get_settings", lambda: SimpleNamespace(research_model="m"))
    stats = await themes.run(pool, funder=None, apply=True, today="d")
    assert [x["id"] for x in sent] == [10, 12] and sent[0]["sector"] == "Health care"
    assert sorted(p["id"] for p in pool.sent(themes.SET_THEME)) == [10, 11, 12]
    assert (stats["lines"], stats["asked"], stats["themed"]) == (3, 2, 3)


async def test_a_line_with_a_sector_that_fits_nothing_is_not_asked_again(model):
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: [{**lines(10)[0], "sector": "Roads"}] + lines(11)})
    model([themes.Line(id=10, code="unclear"), themes.Line(id=11, code="unclear")])
    await themes.run(pool, funder=None, apply=True, today="d")
    assert pool.sent(themes.SET_NO_FIT) == [{"id": 10, "note": themes.NO_FIT_SECTOR}, {"id": 11, "note": themes.NO_FIT}]


async def test_a_line_that_names_only_its_domain_is_saved_as_domain_only(model):
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: lines(10, 11)})
    model([themes.Line(id=10, code="health"), themes.Line(id=11, code="unclear")])
    stats = await themes.run(pool, funder=None, apply=True, today="d")
    assert (stats["domain only"], stats["no fit"]) == (1, 1) and "themed" not in stats
    assert pool.sent(themes.SET_DOMAIN) == [{"id": 10, "domain": 1, "note": themes.DOMAIN_ONLY}]
    assert pool.sent(themes.SET_THEME) == [] and pool.sent(themes.TAG) == []


async def test_a_domain_answer_from_another_domain_is_noted_no_fit(model):
    pool = Pool({themes.TAXONOMY: TAXONOMY + [
        {"id": 5, "kind": "domain", "code": "education", "label": "Education", "parent": None, "domain": "education"},
    ], themes.LINES: [{**lines(10)[0], "domain": "education"}]})
    model([themes.Line(id=10, code="health")])
    stats = await themes.run(pool, funder=None, apply=True, today="d")
    assert stats["domain mismatch"] == 1
    assert pool.sent(themes.SET_NO_FIT) == [{"id": 10, "note": themes.NO_FIT}] and pool.sent(themes.SET_DOMAIN) == []


async def test_a_reasked_line_left_open_is_noted_so_reask_asks_it_once(model):
    first, no_fit, domain = lines(12, 10, 11)
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: [first, {**no_fit, "note": themes.NO_FIT}, domain]})
    model([themes.Line(id=10, code="unclear"), themes.Line(id=11, code="health"), themes.Line(id=12, code="unclear")])
    await themes.run(pool, funder=None, apply=True, today="d", reask=True)
    assert pool.sent(themes.SET_NO_FIT) == [{"id": 12, "note": themes.NO_FIT}, {"id": 10, "note": themes.NO_FIT},
                                            {"id": 10, "note": themes.REASKED}]
    assert pool.sent(themes.SET_DOMAIN) == [{"id": 11, "domain": 1, "note": themes.DOMAIN_ONLY}]


async def test_reask_reads_lines_already_marked_no_fit():
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: lines(10)})
    await themes.run(pool, funder=None, apply=False, today="d", reask=True)
    assert pool.sent(themes.LINES) == [themes.line_params(None, reask=True)]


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


async def test_a_malformed_model_reply_loses_only_its_chunk_and_the_retag_still_runs(monkeypatch):
    pool = Pool({themes.TAXONOMY: TAXONOMY, themes.LINES: lines(10)})
    m = Model([])

    async def ainvoke(_messages):
        return None
    m.ainvoke = ainvoke
    monkeypatch.setattr(themes, "resolve_model", lambda _name: m)
    monkeypatch.setattr(themes, "get_settings", lambda: SimpleNamespace(research_model="m"))
    assert (await themes.run(pool, funder=None, apply=True, today="d"))["chunk failed"] == 1


FILED = {"company": "Acme Ltd", "spelling": "acme ltd", "fiscal_year": "FY2022-23", "average_net_profit": 100e7, "prescribed_csr": 2e7,
         "csr_spent": 2e7, "local_area_spent": 1e7}
SPENT = {"line_key": "k1", "company": "acme ltd", "fiscal_year": "FY2022-23", "project": "School",
         "development_sector": None, "state": None, "district": None, "mode": "Directly by company",
         "outlay": None, "amount_spent": 2e7}


@pytest.fixture
def even_words(monkeypatch):
    async def weights(_conn):
        return lambda _w: 1.0
    monkeypatch.setattr(matcher, "word_weights", weights)


async def test_mca_run_opens_a_promotion_only_when_applied(promotions, even_words):
    reads = {mca.FIGURES: [FILED], mca.FUNDER_NAMES: [{"id": 1, "names": ["Acme Ltd"]}], mca.LINES: [SPENT]}

    result = await mca.run(Pool(reads), apply=False, today="2026-12-02")
    assert (result["funders matched"], result["figure rows"], result["spend lines"]) == (1, 1, 1)
    assert promotions == []

    wet = Pool(reads)
    await mca.run(wet, apply=True, today="2026-12-02")
    assert [r[:2] for r in wet.sent(mca.UPSERT)] == [(1, "FY2022-23")]
    assert [(r["funder_id"], r["mode"], r["external_ref"]) for r in wet.sent(mca.SPEND_UPSERT)] == [
        (1, "direct", "mca:k1")]
    assert wet.sent(mca.STALE) == [{"scope": None, "refs": ["mca:k1"]}]
    assert promotions == ["csr-funder-data mca"]

    other = Pool(reads)
    assert (await mca.run(other, funder=2, apply=False, today="2026-12-02"))["figure rows"] == 0


async def test_mca_counts_another_sources_line_the_filing_replaced(even_words):
    reads = {mca.FIGURES: [FILED], mca.FUNDER_NAMES: [{"id": 1, "names": ["Acme Ltd"]}], mca.LINES: [SPENT],
             mca.DISPLACED: [{"source_key": "research"}, {"source_key": mca.SOURCE_KEY}]}
    pool = Pool(reads)
    result = await mca.run(pool, apply=True, today="d")
    assert (result["spend lines"], result["other sources' lines the filing replaced"]) == (1, 1)
    assert pool.sent(mca.DISPLACED)[0]["external_ref"] == ["mca:k1"]


async def test_a_negative_outlay_is_not_stored(even_words):
    reads = {mca.FIGURES: [FILED], mca.FUNDER_NAMES: [{"id": 1, "names": ["Acme Ltd"]}],
             mca.LINES: [{**SPENT, "outlay": -5e5}]}
    pool = Pool(reads)
    await mca.run(pool, apply=True, today="d")
    assert pool.sent(mca.SPEND_UPSERT)[0]["outlay"] is None


async def test_link_writes_only_the_saved_funder_scoped_to_it(even_words):
    reads = {mca.FUNDER_NAMES + " WHERE f.id = %s": [{"id": 1, "names": ["Acme Ltd"]}], mca.NEAR: [{"c": "acme ltd"}],
             mca.FIGURES: [FILED], mca.FUNDER_NAMES: [{"id": 1, "names": ["Acme Ltd"]}], mca.LINES: [SPENT]}
    pool = Pool(reads)
    async with pool.connection() as conn:
        assert (await mca.link(conn, 1))["spend lines"] == 1
        assert await mca.link(conn, 2) is None  # the filing matched funder 1, not the one saved
    assert pool.sent(mca.STALE)[0] == {"scope": [1], "refs": ["mca:k1"]}


async def test_a_foundation_held_from_its_parent_does_not_reach_it_by_score(even_words):
    pool = Pool({mca.FIGURES: [FILED], mca.FUNDER_NAMES: [{"id": 1, "names": ["Acme Foundation", "Acme Ltd"]}]})
    async with pool.connection() as conn:
        match, skipped, near, _ = await mca.matched(conn)
    assert (match, near) == ({}, {})
    assert skipped == [("foundation matched only to its parent company", 1, ["ACME LTD"])]


async def test_link_reads_every_spelling_the_matched_company_filed_under(even_words):
    names = [{"id": 1, "names": ["Acme Limited"]}]
    reads = {mca.FUNDER_NAMES + " WHERE f.id = %s": names, mca.NEAR: [{"c": "Acme Ltd"}],
             mca.FIGURES: [FILED, {**FILED, "company": "ACME LTD.", "spelling": "acme ltd."}], mca.FUNDER_NAMES: names, mca.LINES: [SPENT]}
    pool = Pool(reads)
    async with pool.connection() as conn:
        assert (await mca.link(conn, 1))["spend lines"] == 1
    assert pool.sent(mca.NEAR) == [{"n": "ACME"}, {"n": "ACME"}]  # one search per name once its legal words are out


async def test_a_link_skips_an_empty_name_and_one_of_only_legal_words(even_words):
    pool = Pool({mca.FUNDER_NAMES + " WHERE f.id = %s": [{"id": 1, "names": ["Acme Ltd", None, "Private Limited"]}]})
    async with pool.connection() as conn:
        assert await mca.link(conn, 1) is None
    assert pool.sent(mca.NEAR) == [{"n": "ACME"}]


def test_the_default_steps_leave_out_the_workbook_load():
    assert csr.DEFAULT == ("mca", "themes", "sectors", "match")


async def test_link_returns_none_when_no_company_filed_near_the_name(even_words):
    pool = Pool({mca.FUNDER_NAMES + " WHERE f.id = %s": [{"id": 1, "names": ["Acme Ltd"]}]})
    async with pool.connection() as conn:
        assert await mca.link(conn, 1) is None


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
                "skipped": [("company matched by several funders", 2, ["ACME LTD"])], "fuzzy": [(3, "ACME INDIA LTD", 0.9)]}

    async def load(_pool, **kw):
        calls.append(("load", kw["apply"]))
        return {"FY2022-23": "unchanged"}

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
    monkeypatch.setattr(csr.mca_load, "load", load)
    monkeypatch.setattr(csr.themes, "run", themes_run)

    async def retag_all(pool, *, funder, apply):
        calls.append(("retag", funder, apply))
        return {"funders": 1}

    monkeypatch.setattr(csr.themes, "retag_all", retag_all)
    monkeypatch.setattr(csr.sectors, "run", sectors_run)
    monkeypatch.setattr(csr.match, "main", match_main)
    return calls


async def test_a_dry_run_skips_match_and_writes_held_figures_for_a_person(steps, tmp_path, capsys):
    await csr.main(list(csr.STEPS), funder=7, org=None, apply=False, out=str(tmp_path))
    assert steps == [("load", False), ("mca", False), ("themes", 7), ("retag", 7, False), ("sectors", False), "closed"]
    assert "Dry run" in capsys.readouterr().out
    assert "differs more than 2x" in (tmp_path / "mca_held.csv").read_text()
    assert "several funders" in (tmp_path / "mca_skipped.csv").read_text()
    assert "ACME INDIA LTD" in (tmp_path / "mca_fuzzy.csv").read_text()


async def test_an_applied_run_does_only_the_steps_asked_and_matches_last(steps):
    await csr.main(["themes", "match"], funder=None, org="acme", apply=True, out=None)
    assert steps == [("themes", None), "closed", ("match", "acme")]
