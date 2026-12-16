"""Source names a person reads are words, not bucket names, repositories or GitHub links."""

import re
from pathlib import Path

import pytest

from app.ingest.reading import staff_sources as ss

ROOT = Path(__file__).resolve().parents[2]
ENGINEERING = re.compile(r"github\.com|hand-vetting|org-grant-intelligence|staff-sources|activity backfill", re.IGNORECASE)


def test_a_staff_workbook_outside_a_registry_folder_is_named_in_words():
    assert ss.check_pick("staff-sources/misc/a.xlsx")[2] == "Sangam vetted sources"


def test_a_registry_folder_workbook_is_named_in_words():
    assert ss.check_pick("staff-sources/mca_csr/a.xlsx")[2] == "MCA CSR Data (MCA CDM)"


def test_the_unit_follows_the_folder_not_the_name():
    rows = {("S", 2): ("Acme", 12.5)}
    finding = {"concept": "spend", "evidence": "[source:7#S!A2]", "amount": {"value": 12.5, "unit": "lakh", "text": ""}}
    doc = {"storage_path": "staff-sources/mca_csr/a.xlsx", "source_name": "MCA CSR Data (MCA CDM)"}
    assert ss.figure_mismatches(finding, 7, ss.unit_key(doc), rows)  # the MCA sheet is in crore


@pytest.mark.parametrize("path", sorted((ROOT / "seed/data").rglob("*.json")) + [ROOT / "seed/graph_seed.py"],
                         ids=lambda p: p.name)
def test_seed_data_names_no_engineering_source(path):
    hit = ENGINEERING.search(path.read_text())
    assert hit is None, f"{path.name}: {hit.group()!r}"


def test_the_researcher_names_the_team_notes_in_words():
    prompt = (ROOT / "backend/app/ingest/prompts/entity_researcher.md").read_text()
    assert "Sangam research notes on <organisation>" in prompt


MIGRATION = ROOT / "db/migrations/0085_plain_source_names.sql"


def test_the_migration_renames_by_pattern_only():
    sql = MIGRATION.read_text()
    assert "'mca_csr'" in sql
    for new in ("Sangam vetted sources", "Sangam research notes on ", "ProPublica Nonprofit Explorer (US tax filings"):
        assert new in sql
    assert "count(*)" in sql  # the dry run comes first


def test_db_query_tells_the_model_a_person_reads_its_purpose():
    from app.ask.tools.sql_tools import db_query
    assert "no table or column names" in db_query.description


def test_the_migration_never_copies_a_hidden_owners_name():
    # It runs as the owner, past RLS: a hidden org's or funder's name would reach rows anon can read.
    sql = MIGRATION.read_text()
    assert sql.count("registry_status <> 'hidden'") == 2
