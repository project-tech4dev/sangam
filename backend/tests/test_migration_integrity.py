"""Post-migration integrity checks against the live compose Postgres."""

import os
from pathlib import Path

import psycopg
import pytest

DSN = os.environ.get("TEST_DATABASE_URL", "postgresql://sangam:sangam@localhost:5433/sangam")

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def conn():
    try:
        with psycopg.connect(DSN, connect_timeout=3) as connection:
            yield connection
    except psycopg.OperationalError:
        pytest.skip("compose Postgres not reachable on localhost:5433")


def test_preserved_row_counts(conn):
    # At least 96, not exactly: the importer adds a documents row per source it
    # reads. What this guards is that the restored research documents survive.
    assert conn.execute("SELECT count(*) FROM documents").fetchone()[0] >= 96
    assert conn.execute("SELECT count(*) FROM graph_ingest_log").fetchone()[0] == 29


def test_seed_order_invariant(conn):
    rows = dict(conn.execute("SELECT slug, id FROM orgs ORDER BY id").fetchall())
    assert rows.get("kabil") == 9 and rows.get("bdf") == 10
    funders = dict(conn.execute("SELECT slug, id FROM funders ORDER BY id").fetchall())
    assert funders.get("axis-bank-foundation") == 1
    assert funders.get("tata-trusts") == 4


def test_documents_sequence_advanced(conn):
    next_id = conn.execute(
        "SELECT nextval(pg_get_serial_sequence('documents','id'))"
    ).fetchone()[0]
    conn.execute("SELECT setval(pg_get_serial_sequence('documents','id'), %s)", (next_id - 1,))
    assert next_id > 96


def test_v2_content_present(conn):
    assert conn.execute(
        "SELECT count(*) FROM funder_activity WHERE kind = 'partner' AND partner_org_id IS NOT NULL"
    ).fetchone()[0] == 4
    assert conn.execute("SELECT count(*) FROM programs").fetchone()[0] == 4
    assert conn.execute(
        "SELECT count(*) FROM org_identifiers WHERE id_type = 'fcra'"
    ).fetchone()[0] >= 1
    assert conn.execute("SELECT count(*) FROM contacts WHERE kind = 'office_bearer'").fetchone()[0] >= 50
    primary = conn.execute(
        """
        SELECT count(*) FROM org_tags ot
        JOIN orgs o ON o.id = ot.org_id
        WHERE o.slug = 'the-ant' AND ot.role = 'primary'
        """
    ).fetchone()[0]
    assert primary >= 1


def test_funder_types_are_the_nine_and_roll_up(conn):
    groups = dict(conn.execute(
        "SELECT funder_type, funder_group FROM funders WHERE funder_type IS NOT NULL GROUP BY 1, 2"
    ).fetchall())
    assert groups.get("csr_company") == "corporate"
    assert groups.get("private_foundation") == "philanthropy"
    tata = conn.execute("SELECT profile->>'source_funder_type' FROM funders WHERE slug = 'tata-trusts'").fetchone()
    assert tata == ("family_trust_network",)
    assert conn.execute("SELECT count(*) FROM funders WHERE money_origin IS NULL").fetchone()[0] == 0


@pytest.mark.parametrize("column, value", [("funder_type", "corporate_csr"), ("money_origin", "abroad")])
def test_funders_refuse_an_unknown_type_or_origin(conn, column, value):
    with pytest.raises(psycopg.errors.CheckViolation), conn.transaction(force_rollback=True):
        conn.execute(f"UPDATE funders SET {column} = %s WHERE slug = 'tata-trusts'", (value,))


MIGRATION_0070 = Path(__file__).resolve().parents[2] / "db" / "migrations" / "0070_india_csr.sql"


def test_india_csr_backfills_corporate_funders_and_their_undo_log(conn):
    # Replays 0070 on rows written as Import wrote them before it, then rolls everything back.
    with conn.transaction(force_rollback=True):
        conn.execute("ALTER TABLE funders RENAME COLUMN india_csr TO section_135_bound")
        (promotion,) = conn.execute("INSERT INTO promotions (slug) VALUES ('zz-0070') RETURNING id").fetchone()
        conn.execute("SELECT set_config('sangam.promotion_id', %s, true)", (str(promotion),))
        cases = {"zz-company-unknown": ("csr_company", None, "unknown"),
                 "zz-foundation-false": ("csr_foundation", False, "unknown"),
                 "zz-company-true": ("csr_company", True, "unknown"),
                 "zz-trust-false": ("private_foundation", False, "unknown"),
                 "zz-agency-unknown": ("international_agency", None, "foreign"),
                 "zz-foreign-foundation-false": ("csr_foundation", False, "foreign")}
        for slug, (kind, bound, origin) in cases.items():
            conn.execute("INSERT INTO funders (slug, name, funder_type, section_135_bound, money_origin) "
                         "VALUES (%s, %s, %s, %s, %s)", (slug, slug, kind, bound, origin))
        conn.execute("UPDATE funders SET website = 'https://zz.example' WHERE slug = 'zz-company-unknown'")
        conn.execute("SELECT set_config('sangam.promotion_id', '', true)")

        conn.execute(MIGRATION_0070.read_text())

        got = dict(conn.execute("SELECT slug, india_csr FROM funders WHERE slug LIKE 'zz-%'").fetchall())
        assert got == {"zz-company-unknown": True, "zz-foundation-false": None,
                       "zz-company-true": True, "zz-trust-false": False, "zz-agency-unknown": False,
                       "zz-foreign-foundation-false": False}
        logged = conn.execute("SELECT count(*) FROM catalog_writes WHERE promotion_id = %s AND "
                              "(new_row ? 'section_135_bound' OR old_row ? 'section_135_bound')", (promotion,))
        assert logged.fetchone()[0] == 0
        # Undo's own test: the live row must equal the last row the save logged for it.
        same = conn.execute(
            "SELECT bool_and(to_jsonb(f.*) = w.new_row) FROM funders f JOIN LATERAL ("
            " SELECT new_row FROM catalog_writes WHERE promotion_id = %s AND (new_row->>'id')::bigint = f.id"
            " ORDER BY id DESC LIMIT 1) w ON true WHERE f.slug LIKE 'zz-%%'", (promotion,)).fetchone()[0]
        assert same is True


def test_plain_source_names_rename_by_pattern(conn):
    sql = (Path(__file__).resolve().parents[2] / "db/migrations/0085_plain_source_names.sql").read_text()
    with conn.transaction(force_rollback=True):
        org = conn.execute("SELECT org_id, location_id FROM org_locations LIMIT 1").fetchone()
        places = conn.execute("SELECT funder_id, location_id FROM funder_locations LIMIT 4").fetchall()
        if org is None or len(places) < 4:
            pytest.skip("needs seeded org_locations and funder_locations")
        conn.execute("UPDATE org_locations SET source_name = 'org-grant-intelligence A_B.md' "
                     "WHERE org_id = %s AND location_id = %s", org)
        olds = ["Some filing (activity backfill)", "staff-sources (MCA export 2024-25)",
                "ProPublica Nonprofit Explorer - 990-PF TY2023", "mca_csr"]
        for key, old in zip(places, olds, strict=True):
            conn.execute("UPDATE funder_locations SET source_name = %s WHERE funder_id = %s AND location_id = %s",
                         (old, *key))

        def names():
            return [conn.execute("SELECT source_name FROM funder_locations WHERE funder_id = %s AND location_id = %s",
                                 key).fetchone()[0] for key in places]

        conn.execute(sql)
        name = conn.execute("SELECT name FROM orgs WHERE id = %s", (org[0],)).fetchone()[0]
        got = conn.execute("SELECT source_name FROM org_locations WHERE org_id = %s AND location_id = %s",
                           org).fetchone()[0]
        assert got == f"Sangam research notes on {name}"
        renamed = names()
        assert renamed == ["Some filing", "Sangam vetted sources (MCA export 2024-25)",
                           "ProPublica Nonprofit Explorer (US tax filings, tax year 2023)",
                           "MCA CSR Data (MCA CDM)"]
        conn.execute(sql)  # a second run changes nothing
        assert names() == renamed
