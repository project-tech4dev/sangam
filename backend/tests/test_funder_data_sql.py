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
