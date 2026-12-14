"""make csr-funder-data's writes, type-checked by a real Postgres and rolled back."""

from __future__ import annotations

import os

import psycopg
import pytest

from app.ingest.funder_data import mca, themes

DSN = os.environ.get("TEST_DATABASE_URL", "postgresql://sangam:sangam@localhost:5433/sangam")

pytestmark = pytest.mark.integration


@pytest.fixture
def conn():
    try:
        with psycopg.connect(DSN, connect_timeout=3) as connection:
            yield connection
            connection.rollback()
    except psycopg.OperationalError:
        pytest.skip("compose Postgres not reachable on localhost:5433")


def test_theme_updates_bind(conn):
    # An untyped note inside concat_ws failed every save on the first production run.
    conn.execute(themes.SET_THEME, {"id": -1, "theme": 1, "domain": 1, "note": "x"})
    conn.execute(themes.SET_NO_FIT, {"id": -1, "note": "x"})
    conn.execute(themes.SET_DOMAIN, {"id": -1, "domain": 1, "note": "x"})
    conn.execute(themes.REPLACE_THEME, {"id": -1, "theme": 1, "domain": 1, "note": "x"})
    conn.execute(themes.REPLACE_DOMAIN, {"id": -1, "domain": 1, "note": "x"})
    conn.execute(themes.LINES, themes.line_params(None))
    conn.execute(themes.RETAGGABLE)
    conn.execute(themes.HELD_ELSEWHERE, {"funders": [-1]})
    conn.execute(themes.RESEARCH_TAGS, {"funders": [-1]})
    conn.execute(themes.SET_ROLE, ("stated", "stated (was primary)", -1, -1))


def test_mca_reads_bind(conn):
    conn.execute(mca.FUNDER_NAMES)
    conn.execute(mca.FUNDER_NAMES + " WHERE f.id = %s", (-1,))
    conn.execute(mca.HAVE, ([-1],))
    conn.execute(mca.FIGURES, {"names": None})
    conn.execute(mca.FIGURES, {"names": ["acme ltd"]})
    conn.execute(mca.NEAR, {"n": "ACME"})
    conn.execute(mca.LINES, (["acme ltd"],))
    conn.execute(mca.CLAUSES)
    none = [None]
    conn.execute(mca.REKEY, {"funder_id": [-1], "fiscal_year": ["FY2022-23"], "sector_id": none, "state_id": none,
                             "district_id": none, "project_name": ["x"], "external_ref": ["mca:x"]})
    conn.execute(mca.REKEY, {c: [] for c in (*mca.KEY, "external_ref")})
    conn.execute(mca.DISPLACED, {"funder_id": [-1], "fiscal_year": ["FY2022-23"], "sector_id": none, "state_id": none,
                                 "district_id": none, "project_name": ["x"], "external_ref": ["mca:x"]})
    conn.execute(mca.STALE, {"scope": [-1], "refs": []})
    conn.execute(mca.STALE, {"scope": None, "refs": ["mca:none"]})  # rolled back by the fixture


def test_an_unchanged_filed_line_is_not_rewritten(conn):
    fid = conn.execute("SELECT min(id) FROM funders").fetchone()[0]
    if fid is None:
        pytest.skip("no funders seeded")
    line = {"funder_id": fid, "fiscal_year": "FY2022-23", "sector_id": None, "state_id": None, "district_id": None,
            "project_name": "Test school kits", "mode": None, "outlay": None, "amount": 100, "notes": None,
            "external_ref": "mca:test-unchanged"}
    assert conn.execute(mca.SPEND_UPSERT, line).rowcount == 1
    assert conn.execute(mca.SPEND_UPSERT, line).rowcount == 0
    assert conn.execute(mca.SPEND_UPSERT, {**line, "amount": 200}).rowcount == 1


def test_near_finds_a_company_by_its_name_core_and_a_short_core_only_as_a_whole_word(conn):
    conn.execute("CREATE TEMP TABLE mca_csr_lines (company text)")  # shadows the real table for this transaction
    conn.execute("CREATE INDEX ON mca_csr_lines USING gin (company gin_trgm_ops)")
    conn.execute("INSERT INTO mca_csr_lines VALUES ('NORTHWIND PHARMA LIMITED'), ('NORTHWIND STEEL LIMITED'),"
                 " ('GE SHIPPING LIMITED'), ('GENUS POWER LIMITED'), ('CONTOSO PRIVATE LIMITED'),"
                 " ('M R F LIMITED'), ('D.B. CORP LIMITED')")

    def near(n):
        return {r[0] for r in conn.execute(mca.NEAR, {"n": n})}
    assert near("NORTHWIND PHARMA") == {"northwind pharma limited"}
    assert near("GE") == {"ge shipping limited"}
    assert near("ACME") == set()
    assert near("M R F") == {"m r f limited"}
    assert near("D B") == {"d.b. corp limited"}


def test_a_line_themed_only_by_its_filed_clause_counts_toward_the_funders_tags(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-clause', 'Northwind') RETURNING id").fetchone()[0]
    clause = conn.execute("SELECT id FROM tags WHERE kind = 'csr_sector' AND status <> 'deprecated' LIMIT 1").fetchone()
    if clause is None:
        pytest.skip("no csr_sector tags seeded")
    conn.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, source_key, csr_sector_id) "
                 "VALUES (%s, 'spend', 'FY2023-24', 'x', 'mca_csr', %s)", (fid, clause[0]))
    rows = conn.execute(themes.LINE_THEMES, {"funders": [fid]}).fetchall()
    assert rows == [(fid, clause[0], "clause", True, True, 1.0, None, 1.0)]


def test_a_themed_filed_line_counts_its_theme_and_its_clause(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-both', 'Northwind') RETURNING id").fetchone()[0]
    clause = conn.execute("SELECT id FROM tags WHERE kind = 'csr_sector' AND status <> 'deprecated' LIMIT 1").fetchone()
    theme = conn.execute("SELECT id FROM tags WHERE kind = 'sub_theme' AND status <> 'deprecated' LIMIT 1").fetchone()
    if clause is None or theme is None:
        pytest.skip("no taxonomy seeded")
    conn.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, source_key, csr_sector_id, "
                 "theme_tag_id) VALUES (%s, 'spend', 'FY2023-24', 'x', 'mca_csr', %s, %s)", (fid, clause[0], theme[0]))
    rows = conn.execute(themes.LINE_THEMES, {"funders": [fid]}).fetchall()
    assert sorted((r[1], r[2]) for r in rows) == sorted([(theme[0], "theme"), (clause[0], "filed")])


def test_a_research_line_counts_only_in_a_year_with_no_mca_filing(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-years', 'Northwind') RETURNING id").fetchone()[0]
    clause = conn.execute("SELECT id FROM tags WHERE kind = 'csr_sector' AND status <> 'deprecated' LIMIT 1").fetchone()
    if clause is None:
        pytest.skip("no csr_sector tags seeded")
    line = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, source_key, csr_sector_id) "
            "VALUES (%s, 'spend', %s, %s, %s, %s)")
    conn.execute(line, (fid, "FY2023-24", "filed", "mca_csr", clause[0]))
    conn.execute(line, (fid, "FY2023-24", "research, filed year", "sangam-import", clause[0]))
    conn.execute(line, (fid, "FY2022-23", "research, open year", "sangam-import", clause[0]))
    rows = conn.execute(themes.LINE_THEMES, {"funders": [fid]}).fetchall()
    assert sorted((r[3], r[5]) for r in rows) == [(False, 1.0), (True, 1.0)]


def test_a_filed_clause_or_donor_sector_line_is_asked_with_its_sector_once(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-sector', 'Northwind') RETURNING id").fetchone()[0]
    clause = conn.execute("SELECT id, label FROM tags WHERE kind = 'csr_sector' AND status <> 'deprecated' LIMIT 1").fetchone()
    if clause is None:
        pytest.skip("no csr_sector tags seeded")
    line = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, source_key, csr_sector_id, notes, "
            "classification_note) VALUES (%s, 'spend', 'FY2023-24', %s, %s, %s, %s, %s)")
    iati = "IATI activity x. Sector: Basic health care (DAC 12220). Finance type not given."
    conn.execute(line, (fid, "filed", "mca_csr", clause[0], None, None))
    conn.execute(line, (fid, "donor, asked without its sector", "iati_d_portal", None, iati, themes.NO_FIT))
    conn.execute(line, (fid, "donor, asked with it", "iati_d_portal", None, iati, f"{themes.NO_FIT}; {themes.NO_FIT_SECTOR}"))
    conn.execute(line, (fid, "research, no fit", "sangam-import", None, None, themes.NO_FIT))
    rows = conn.execute(themes.LINES, themes.line_params(fid)).fetchall()
    assert sorted((r[4], r[6]) for r in rows) == [("donor, asked without its sector", "Basic health care"),
                                                  ("filed", clause[1])]


def test_a_domain_only_line_is_never_asked_again_and_reask_reads_no_fit_lines(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-domain', 'Northwind') RETURNING id").fetchone()[0]
    line = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, source_key, classification_note) "
            "VALUES (%s, 'spend', 'FY2023-24', %s, 'sangam-import', %s)")
    conn.execute(line, (fid, "open", None))
    conn.execute(line, (fid, "no fit", themes.NO_FIT))
    conn.execute(line, (fid, "domain only", f"{themes.NO_FIT}; {themes.DOMAIN_ONLY}"))
    assert [r[4] for r in conn.execute(themes.LINES, themes.line_params(fid)).fetchall()] == ["open"]
    assert [r[4] for r in conn.execute(themes.LINES, themes.line_params(fid, reask=True)).fetchall()] == ["open", "no fit"]
    conn.execute(line, (fid, "re-asked", f"{themes.NO_FIT}; {themes.REASKED}"))
    assert [r[4] for r in conn.execute(themes.LINES, themes.line_params(fid, reask=True)).fetchall()] == ["open", "no fit"]


def test_a_no_fit_note_is_written_once_even_beside_a_longer_one(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-note', 'Northwind') RETURNING id").fetchone()[0]
    aid = conn.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, classification_note) "
                       "VALUES (%s, 'spend', 'FY2023-24', %s) RETURNING id", (fid, themes.NO_FIT_SECTOR)).fetchone()[0]
    assert conn.execute(themes.SET_NO_FIT, {"id": aid, "note": themes.NO_FIT}).rowcount == 1
    assert conn.execute(themes.SET_NO_FIT, {"id": aid, "note": themes.NO_FIT}).rowcount == 0


def test_a_domain_only_answer_replaces_a_deprecated_domain(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-old', 'Northwind') RETURNING id").fetchone()[0]
    old = conn.execute("INSERT INTO tags (kind, code, slug, label, status, domain) VALUES "
                       "('domain', 'zz-old', 'domain-zz-old', 'Old', 'deprecated', 'zz-old') RETURNING id").fetchone()[0]
    new = conn.execute("SELECT id FROM tags WHERE slug = 'domain-health'").fetchone()[0]
    aid = conn.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, domain_tag_id, classified_by) "
                       "VALUES (%s, 'spend', 'FY2023-24', %s, 'report') RETURNING id", (fid, old)).fetchone()[0]
    conn.execute(themes.SET_DOMAIN, {"id": aid, "domain": new, "note": themes.DOMAIN_ONLY})
    assert conn.execute("SELECT domain_tag_id FROM funder_activity WHERE id = %s", (aid,)).fetchone()[0] == new


def test_a_theme_answer_replaces_a_deprecated_domain(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-old-t', 'Northwind') RETURNING id").fetchone()[0]
    old = conn.execute("INSERT INTO tags (kind, code, slug, label, status, domain) VALUES "
                       "('domain', 'zz-old', 'domain-zz-old', 'Old', 'deprecated', 'zz-old') RETURNING id").fetchone()[0]
    new = conn.execute("SELECT id FROM tags WHERE slug = 'domain-health'").fetchone()[0]
    theme = conn.execute("SELECT id FROM tags WHERE kind = 'theme' AND domain = 'health' ORDER BY id LIMIT 1").fetchone()[0]
    aid = conn.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, domain_tag_id, classified_by) "
                       "VALUES (%s, 'spend', 'FY2023-24', %s, 'report') RETURNING id", (fid, old)).fetchone()[0]
    conn.execute(themes.SET_THEME, {"id": aid, "theme": theme, "domain": new, "note": "n"})
    assert conn.execute("SELECT domain_tag_id FROM funder_activity WHERE id = %s", (aid,)).fetchone()[0] == new


@pytest.mark.parametrize(("sql", "theme"), [("REPLACE_THEME", True), ("REPLACE_DOMAIN", False)])
def test_the_classifier_replaces_a_domain_read_from_the_filed_clause(conn, sql, theme):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-filed', 'Northwind') RETURNING id").fetchone()[0]
    health, edu = (conn.execute("SELECT id FROM tags WHERE slug = %s", (s,)).fetchone()[0]
                   for s in ("domain-health", "domain-education"))
    school = conn.execute("SELECT id FROM tags WHERE kind = 'theme' AND domain = 'education' ORDER BY id LIMIT 1").fetchone()[0]
    aid = conn.execute("INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, domain_tag_id, classified_by) "
                       "VALUES (%s, 'spend', 'FY2023-24', 'p', %s, 'filed_sector') RETURNING id", (fid, health)).fetchone()[0]
    conn.execute(getattr(themes, sql), {"id": aid, "theme": school, "domain": edu, "note": "n"})
    row = conn.execute("SELECT domain_tag_id, theme_tag_id, classified_by, classification_note FROM funder_activity "
                       "WHERE id = %s", (aid,)).fetchone()
    assert row == (edu, school if theme else None, "project_name", "n")


def test_reask_reads_a_no_fit_line_whose_domain_came_from_the_filed_clause(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-reask', 'Northwind') RETURNING id").fetchone()[0]
    health = conn.execute("SELECT id FROM tags WHERE slug = 'domain-health'").fetchone()[0]
    line = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, domain_tag_id, classified_by, "
            "classification_note) VALUES (%s, 'spend', 'FY2023-24', %s, %s, %s, %s)")
    conn.execute(line, (fid, "filed", health, "filed_sector", themes.NO_FIT))
    conn.execute(line, (fid, "researched", health, "report", themes.NO_FIT))
    conn.execute(line, (fid, "filed, re-asked", health, "filed_sector", f"{themes.NO_FIT}; {themes.REASKED}"))
    assert [r[4] for r in conn.execute(themes.LINES, themes.line_params(fid)).fetchall()] == []
    assert [r[4] for r in conn.execute(themes.LINES, themes.line_params(fid, reask=True)).fetchall()] == ["filed"]


def test_a_catch_all_domain_reads_as_none_and_gives_way_to_the_answer(conn):
    fid = conn.execute("INSERT INTO funders (slug, name) VALUES ('northwind-others', 'Northwind') RETURNING id").fetchone()[0]
    others = conn.execute("SELECT id FROM tags WHERE slug = 'domain-others'").fetchone()[0]
    health = conn.execute("SELECT id FROM tags WHERE slug = 'domain-health'").fetchone()[0]
    theme = conn.execute("SELECT id FROM tags WHERE kind = 'theme' AND domain = 'health' ORDER BY id LIMIT 1").fetchone()[0]
    line = ("INSERT INTO funder_activity (funder_id, kind, fiscal_year, project_name, domain_tag_id, classified_by, "
            "classification_note) VALUES (%s, 'spend', 'FY2023-24', %s, %s, 'report', %s) RETURNING id")
    themed = conn.execute(line, (fid, "themed", others, None)).fetchone()[0]
    only = conn.execute(line, (fid, "domain only", others, None)).fetchone()[0]
    conn.execute(line, (fid, "no fit", others, themes.NO_FIT))
    rows = conn.execute(themes.LINES, themes.line_params(fid, reask=True)).fetchall()
    assert [(r[4], r[3]) for r in rows] == [("themed", None), ("domain only", None), ("no fit", None)]
    conn.execute(themes.SET_THEME, {"id": themed, "theme": theme, "domain": health, "note": "n"})
    conn.execute(themes.SET_DOMAIN, {"id": only, "domain": health, "note": themes.DOMAIN_ONLY})
    got = conn.execute("SELECT domain_tag_id, classified_by FROM funder_activity WHERE id = ANY(%s) ORDER BY id",
                       ([themed, only],))
    assert [tuple(r) for r in got.fetchall()] == [(health, "project_name"), (health, "project_name")]
