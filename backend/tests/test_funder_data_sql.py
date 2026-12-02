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
    conn.execute(mca.HAVE)
