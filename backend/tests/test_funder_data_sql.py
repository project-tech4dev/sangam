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
    conn.execute(themes.LINES, {"funder": None, "no_fit": f"%{themes.NO_FIT}%"})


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
