"""Unit tests for the importer: no database, no network, no model."""

from __future__ import annotations

import inspect
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.ingest.agent import CATALOG_WRITER
from app.ingest.catalog.matcher import (
    CORE_FLOOR,
    Match,
    core,
    core_similarity,
    same_but_for_boilerplate,
)
from app.ingest.catalog.promote import promote
from app.ingest.catalog.promote_facts import _row_identity
from app.ingest.catalog.promote_records import CONCEPT_RECORDS, MERGEABLE, RENAMED, WRITE_ORDER
from app.ingest.catalog.rows import (
    ContactRecord,
    FunderCsrSpendRecord,
    FunderCsrYearRecord,
    FunderFootprintRecord,
    FunderPartnerRecord,
    FunderRecord,
    MetricRecord,
    OrgFinancialsRecord,
    OrgLocationRecord,
    OrgRecord,
    ProgramRecord,
    RfpRecord,
)
from app.ingest.catalog.writer import diff_row, slugify
from app.ingest.catalog.writer_funder import CSR_YEAR_UPDATABLE
from app.ingest.geography import _STATES, canonical_state, district_key
from app.ingest.reading.registry import SOURCES, AccessRule, Category, dispatchable, resolve
from app.ingest.research.expectations import (
    CONCEPT_TABLES,
    CONCEPT_TITLES,
    NOT_WRITTEN,
    PROMOTABLE,
    concepts_for,
    expected_fields,
    recent_fiscal_years,
)
from app.ingest.research.finding_types import (
    CONCEPTS,
    FINDING_MODELS,
    TYPED_SINCE,
    ContactFinding,
    CsrSpendFinding,
    CsrYearFinding,
    FootprintFinding,
    MetricFinding,
    Money,
    PartnerFinding,
    to_inr,
)
from app.ingest.research.findings import EntityResearch, PromotionReport, ResearchSummary
from app.ingest.taxonomy import clause_for
from app.ingest.tools.research_tools import save_research
from tests.cov_ingest_fakes import patch_catalog

NOW = datetime(2026, 9, 29, tzinfo=UTC)


def prov(**kw):
    return {"source_url": "https://indiacsr.in/a", "source_name": "indiacsr", "fetched_at": NOW, **kw}


class TestSourcesGateOnAccessRules:
    def test_only_open_api_crawl_allowed_and_licensed_api_are_dispatchable(self):
        # A rule, not a fixed set: the registry grows, the rule must not. A licensed API is used under its terms.
        allowed = {AccessRule.OPEN_API, AccessRule.CRAWL_ALLOWED, AccessRule.LICENSED_API}
        assert {s.access_rule for s in dispatchable()} <= allowed
        assert all(s.access_rule in allowed for s in SOURCES.values() if s.dispatchable)

    def test_only_sources_with_an_adapter_are_actually_fetched(self):
        """Permitted and built are different things, and the run report says which."""
        from app.ingest.runner import ADAPTERS, PARKED

        assert set(ADAPTERS) == set() and set(PARKED) == {"india_csr", "gdelt"}
        assert set(ADAPTERS) <= {s.key for s in dispatchable()}, "an adapter for a held source"

    def test_a_dispatchable_source_names_a_host_and_a_robots_check(self):
        # Something a crawler will visit has to say where, and when someone looked.
        for source in dispatchable():
            assert source.host, f"{source.key} is dispatchable with no host"
            assert source.robots_checked_at, f"{source.key} has no recorded robots check"

    def test_the_strictest_rule_on_a_host_wins(self):
        """mcacdm.nic.in carries four products. First-match-wins would let
        declaration order decide whether a crawler runs."""
        from app.ingest.reading.registry import rule_for_url, sources_on_host

        assert len(sources_on_host("mcacdm.nic.in")) > 1
        rule, _ = rule_for_url("https://mcacdm.nic.in/")
        assert rule == AccessRule.NO_SCRAPING
        assert rule_for_url("https://example.invalid/") is None

    def test_every_source_belongs_to_a_category(self):
        for source in SOURCES.values():
            assert source.categories, f"{source.key} belongs to no category"
            assert all(isinstance(c, Category) for c in source.categories)

    def test_the_registry_self_checks_at_import(self):
        """The JSON is loaded, so a malformed entry must fail loudly rather than
        producing a registry that is quietly wrong."""
        from app.ingest.reading import registry as module

        assert module._self_check() is None

    @pytest.mark.parametrize("key", ["give", "mca_csr", "csrbox"])
    def test_a_restricted_source_is_registered_but_never_dispatched(self, key):
        source = SOURCES[key]
        assert not source.dispatchable
        assert source.basis, "a refusal has to carry its evidence, not just its verdict"

    def test_every_source_states_the_basis_for_its_rule(self):
        # The rule alone is a verdict; the basis is what a reviewer can check.
        for source in SOURCES.values():
            assert len(source.basis) > 40, f"{source.key} has no real basis"
            assert source.access_rule in set(AccessRule)

    def test_an_unknown_source_name_is_reported_not_ignored(self):
        known, unknown = resolve(["india_csr", "nonesuch"])
        assert [s.key for s in known] == ["india_csr"]
        assert unknown == ["nonesuch"]


class TestRecordsRefuseWhatTheWriterCannotUse:
    def test_a_fact_without_a_source_is_rejected(self):
        with pytest.raises(ValidationError):
            FunderRecord(name="Acme Foundation", source_name="x", fetched_at=NOW)

    def test_source_url_must_be_a_url(self):
        with pytest.raises(ValidationError, match="http"):
            FunderRecord(name="Acme", **prov(source_url="indiacsr.in/a"))

    @pytest.mark.parametrize("bad", ["FY24", "2023-24", "FY2023-2024", "fy2023-24"])
    def test_fiscal_year_format_is_enforced_before_the_database_sees_it(self, bad):
        with pytest.raises(ValidationError, match="FY2023-24"):
            FunderCsrYearRecord(funder_name="Acme Ltd", fiscal_year=bad, **prov())

    def test_a_negative_csr_amount_is_rejected(self):
        with pytest.raises(ValidationError):
            FunderCsrYearRecord(funder_name="Acme Ltd", fiscal_year="FY2024-25", total_spent=-1, **prov())

    def test_a_funder_record_has_no_identifier_map(self):
        # funder_identifiers is gone (0031): a CIN and other spellings are columns on funders.
        with pytest.raises(ValidationError, match="identifiers"):
            FunderRecord(name="Acme", identifiers={"cin": "L12345MH2001PLC123456"}, **prov())

    def test_a_good_record_carries_its_provenance_through(self):
        rec = FunderCsrYearRecord(
            funder_name="Axis Bank Limited", fiscal_year="FY2024-25", total_spent=286.92,
            **prov(as_of="FY2024-25"),
        )
        assert (rec.as_of, rec.source_name, rec.total_spent) == ("FY2024-25", "indiacsr", 286.92)


class TestMatchingOnTheDistinctivePartOfAName:
    def test_boilerplate_is_stripped(self):
        assert core("Bata India Limited") == "bata"
        assert core("The Tata Trusts") == "tata"

    def test_an_all_boilerplate_name_falls_back_to_the_whole_string(self):
        # Otherwise every "India Foundation" would match every other one exactly.
        assert core("India Foundation") == "india foundation"

    @pytest.mark.parametrize(
        ("a", "b"),
        [("Bata India Limited", "BASF India Limited"),   # the bug this floor exists for
         ("SBI Foundation", "HDFC Foundation"),
         ("Infosys Foundation", "Wipro Foundation")],
    )
    def test_two_unrelated_firms_are_not_proposed_as_each_other(self, a, b):
        assert core_similarity(a, b) < CORE_FLOOR

    @pytest.mark.parametrize(
        ("a", "b"), [("Axis Bank Ltd", "Axis Bank Limited"), ("Tata Trusts", "Tata Trust")]
    )
    def test_the_same_firm_spelled_differently_is_proposed(self, a, b):
        assert core_similarity(a, b) >= CORE_FLOOR

    def test_a_foundation_is_not_its_parent_company(self):
        # They are separate rows linked by funders.parent_id, so this must NOT match.
        assert core_similarity("Reliance Foundation", "Reliance Industries Limited") < CORE_FLOOR

    @pytest.mark.parametrize(
        ("a", "b"),
        [("Axis Bank", "Axis Bank Limited"), ("Axis Bank Ltd", "Axis Bank Limited"),
         ("Azim Premji Foundation", "Azim Premji Trust")],
    )
    def test_the_same_name_plus_boilerplate_resolves_rather_than_queueing(self, a, b):
        """Queueing these fragments one funder's years across two rows."""
        assert same_but_for_boilerplate(a, b)

    @pytest.mark.parametrize(
        ("a", "b"),
        [("Tata Trusts", "Tata Foundation"),      # both reduce to 'tata'
         ("SBI Foundation", "SBI Trust"),
         ("Reliance Foundation", "Reliance Industries Limited")],
    )
    def test_a_one_word_core_still_needs_a_person(self, a, b):
        """With a single distinctive token the boilerplate is what tells two
        organisations apart, so it cannot be discarded."""
        assert not same_but_for_boilerplate(a, b)

    def test_only_identifier_and_exact_matches_resolve(self):
        assert Match("identifier", 3).resolved
        assert Match("exact", 3).resolved
        assert not Match("trigram", None, 0.9, [{"id": 3}]).resolved
        assert not Match("none").resolved


class TestWriterDiff:
    def test_a_proposed_null_never_erases_a_stored_value(self):
        assert diff_row({"website": "https://a.org"}, {"website": None}) == {}

    def test_an_unchanged_value_is_not_an_update(self):
        assert diff_row({"total_spent": 100.0}, {"total_spent": 100.0}) == {}

    def test_whitespace_is_not_a_change(self):
        assert diff_row({"name": "Axis Bank "}, {"name": "Axis Bank"}) == {}

    def test_a_real_change_records_both_sides(self):
        assert diff_row({"total_spent": 100.0}, {"total_spent": 120.5}) == {
            "total_spent": {"old": 100.0, "new": 120.5}
        }

    def test_slug_is_url_safe(self):
        assert slugify("Axis Bank Foundation (India)") == "axis-bank-foundation-india"


class TestIngestAgentIsSelfDescribing:
    """Same rule Ask Sangam has: a tool the instructions never name is a tool the
    model will not reach for."""

    def test_instructions_name_every_registered_tool(self):
        from app.ingest.agent import INSTRUCTIONS, TOOLS

        missing = [t.name for t in TOOLS if t.name not in INSTRUCTIONS]
        assert not missing, f"registered but never mentioned in instructions.md: {missing}"

    def test_a_tool_is_never_reachable_only_through_a_skill(self):
        """The rule this test exists for — "a tool the instructions never name
        is a tool the model will not reach for" — applies just as much to a
        skill the model may decide not to load. So the always-on prompt has to
        name every tool, and a skill may only add detail."""
        from app.ingest.agent import INSTRUCTIONS, TOOLS

        for tool in TOOLS:
            assert tool.name in INSTRUCTIONS, (
                f"{tool.name} is not in instructions.md. Naming it only in a SKILL.md "
                f"makes it invisible whenever that skill is not loaded."
            )

    @pytest.mark.parametrize("spec_name", ["ENTITY_RESEARCHER", "CATALOG_WRITER", "WORKBOOK_READER", "VAULT_READER"])
    def test_a_subagent_prompt_names_every_tool_its_spec_declares(self, spec_name):
        """The same rule, one level down, and it is easier to break here: a
        subagent is isolated, so instructions.md naming a tool does nothing for
        it. When the parent stopped researching, every web tool moved to a spec
        whose 17-line prompt named three of its seven.
        """
        from app.ingest import agent

        spec = getattr(agent, spec_name)
        missing = [t.name for t in spec["tools"] if t.name not in spec["system_prompt"]]
        assert not missing, f"{spec_name} declares but never names: {missing}"

    def test_the_wave_size_reaching_the_model_is_the_configured_one(self):
        """Raising MAX_PARALLEL_RESEARCH has to change what the agent does, not
        just how big the pool is. The number lives in the setting; the prompt
        carries a placeholder, because a number frozen in prose is how the
        setting would end up decorative.
        """
        from app.core.config import Settings
        from app.ingest.agent import _INSTRUCTIONS_MD, _render

        assert "{{MAX_PARALLEL_RESEARCH}}" in _INSTRUCTIONS_MD
        rendered = _render(_INSTRUCTIONS_MD, Settings(max_parallel_research=17))
        assert "Launch up to **17** at once" in rendered
        assert "{{" not in rendered, "a placeholder reached the model unrendered"

    def test_the_shipped_prompt_has_no_placeholder_left_in_it(self):
        from app.ingest.agent import INSTRUCTIONS

        assert "{{" not in INSTRUCTIONS

    def test_nothing_caps_how_many_organisations_may_be_asked_for(self):
        """The cap that was there — "research the first six and tell the user
        what is left" — turned a list of twenty into a list of six. Waves are
        the replacement: every organisation gets researched, just not at once.
        """
        from app.ingest.agent import INSTRUCTIONS

        assert "no limit on how many organisations" in INSTRUCTIONS
        assert "keep going until the list is done" in INSTRUCTIONS
        assert "tell the user what is left" not in INSTRUCTIONS

    def test_instructions_are_loaded_not_empty(self):
        from app.ingest.agent import INSTRUCTIONS

        assert len(INSTRUCTIONS.strip()) > 500
        assert "Sangam Import" in INSTRUCTIONS

    def test_every_tool_defined_is_also_registered(self):
        """The reverse of the rule above, and the one that actually bit: plan_import
        was written, documented and unreachable, because nothing added it to TOOLS."""
        import importlib
        import inspect
        import pkgutil

        from langchain_core.tools import BaseTool

        from app.ingest import tools
        from app.ingest.agent import TOOLS

        # Every module in app/ingest/tools/, discovered rather than listed: a
        # fourth one added later is covered without anyone remembering to.
        defined = {
            obj.name
            for info in pkgutil.iter_modules(tools.__path__)
            for _, obj in inspect.getmembers(importlib.import_module(f"{tools.__name__}.{info.name}"))
            if isinstance(obj, BaseTool)
        }

        # A subagent's tools are registered too — reachable through `task`,
        # not on the main agent. Both subagents count: the parent researches
        # nothing and writes only record_registry_check, so save_research reaches
        # the model only through the researcher and promote_research only through the writer.
        from app.ingest.agent import CATALOG_WRITER, ENTITY_RESEARCHER, VAULT_READER, WORKBOOK_READER

        registered = (
            {t.name for t in TOOLS}
            | {t.name for t in ENTITY_RESEARCHER["tools"]}
            | {t.name for t in CATALOG_WRITER["tools"]}
            | {t.name for t in WORKBOOK_READER["tools"]}
            | {t.name for t in VAULT_READER["tools"]}
        )
        assert not defined - registered, f"defined but never registered: {sorted(defined - registered)}"
        # The other direction, which is the property the package exists to give:
        # a tool the model can call is a file in app/ingest/tools/, always.
        assert not registered - defined, (
            f"registered but defined outside app/ingest/tools/: {sorted(registered - defined)}"
        )

    def test_planning_comes_before_writing(self):
        from app.ingest.agent import TOOLS

        names = [t.name for t in TOOLS]
        assert names.index("plan_import") < names.index("run_import_now")

    def test_the_importer_has_no_sql_tool(self):
        # The whole safety argument: this agent proposes typed records and the
        # writer does the SQL. A db_query here would undo that.
        from app.ingest.agent import TOOLS

        assert not [t for t in TOOLS if "query" in t.name or "sql" in t.name]


class TestAMarketIsNotAFunder:
    """A real sentence with a real number and no organisation in it."""

    @pytest.mark.parametrize(
        "name",
        ["NSE-listed companies", "India Inc", "Top 100 companies", "Indian corporates",
         "the IT sector", "Listed PSUs"],
    )
    def test_an_aggregate_is_refused(self, name):
        with pytest.raises(ValidationError, match="not one organisation"):
            FunderCsrYearRecord(funder_name=name, fiscal_year="FY2024-25", **prov())

    @pytest.mark.parametrize(
        "name",
        ["Axis Bank Limited", "State Bank of India", "Infosys Ltd.", "Tata Steel Ltd.",
         "Azim Premji Foundation"],
    )
    def test_a_real_organisation_is_kept(self, name):
        assert FunderCsrYearRecord(funder_name=name, fiscal_year="FY2024-25", **prov())


class TestResearchRecords:
    """Every finding carries the sentence behind it, or it is not a finding."""

    def finding(self, **kw):
        base = {
            "concept": "csr_year", "fiscal_year": "FY2024-25",
            "total_spent": {"value": 427.0, "unit": "crore", "text": "Rs 427 crore"},
            "evidence": "The Bank spent Rs 427 crore on CSR activities during FY2024-25.",
            "source_url": "https://axis.bank.in/report.pdf", "confidence": "high",
        }
        return CsrYearFinding(**{**base, **kw})

    def test_a_finding_needs_a_real_sentence(self):
        with pytest.raises(ValidationError):
            self.finding(evidence="spent 427cr")

    def test_a_finding_needs_a_reachable_source(self):
        with pytest.raises(ValidationError, match="http"):
            self.finding(source_url="the annual report")

    def test_fiscal_year_format_is_enforced_here_too(self):
        with pytest.raises(ValidationError, match="FY2023-24"):
            self.finding(fiscal_year="FY25")

    def test_complete_with_nothing_found_is_a_contradiction(self):
        with pytest.raises(ValidationError, match="complete"):
            EntityResearch(entity_name="Acme Ltd", entity_kind="funder", status="complete",
                           summary="A" * 25)

    @pytest.mark.parametrize("status", ["partial", "wrong_entity"])
    def test_stopping_early_has_to_say_why(self, status):
        with pytest.raises(ValidationError, match="stopped_reason"):
            EntityResearch(entity_name="Acme Ltd", entity_kind="funder", status=status,
                           summary="A" * 25)

    def test_not_found_stands_on_its_own(self):
        # The one status that needs neither findings nor a reason.
        assert EntityResearch(entity_name="Acme Ltd", entity_kind="unknown", status="not_found",
                              summary="A" * 25)

    def test_unknown_concepts_are_refused(self):
        with pytest.raises(ValidationError, match="unknown concept"):
            EntityResearch(
                entity_name="Acme Ltd", entity_kind="unknown", status="not_found",
                summary="A" * 25, gaps=[{"concept": "vibes", "reason": "not_stated", "detail": "n/a"}],
            )

    def test_findings_are_reachable_by_concept(self):
        r = EntityResearch(
            entity_name="Acme Ltd", entity_kind="funder", status="complete", summary="A" * 25,
            findings=[
                self.finding(),
                PartnerFinding(
                    fiscal_year="FY2024-25", partner_name="Harsha Trust", partner_kind="ngo",
                    evidence="Harsha Trust implemented the livelihoods programme in FY2024-25.",
                    source_url="https://axis.bank.in/report.pdf", confidence="high",
                ),
            ],
        )
        assert len(r.by_concept("csr_year")) == 1
        assert r.by_concept("metric") == []
        assert r.concepts_found() == ["csr_year", "partner"]


class TestDocRendering:
    """Generated blocks refresh; everything around them is left alone."""

    def test_only_the_marked_block_is_replaced(self):
        from app.ingest.render_docs import replace_block

        text = (
            "# KABIL\n\nHand-written analysis above.\n\n"
            "<!-- generated:funders -->\nOLD TABLE\n<!-- /generated -->\n\n"
            "Hand-written analysis below.\n"
        )
        out = replace_block(text, "funders", "NEW TABLE")
        assert "NEW TABLE" in out and "OLD TABLE" not in out
        assert "Hand-written analysis above." in out
        assert "Hand-written analysis below." in out

    def test_a_missing_block_is_appended_not_lost(self):
        from app.ingest.render_docs import replace_block

        out = replace_block("# KABIL\n\nJust prose.\n", "funders", "TABLE")
        assert "Just prose." in out and "TABLE" in out

    def test_rendering_twice_changes_nothing(self):
        from app.ingest.render_docs import replace_block

        once = replace_block("# X\n\nprose\n", "funders", "TABLE")
        assert replace_block(once, "funders", "TABLE") == once

    def test_amounts_read_as_crore(self):
        from app.ingest.brief_format import crore as _crore

        # Stored in INR because the column says so; shown in crore because a
        # reader thinks in crore.
        assert _crore("4270000000") == "₹427.00 cr"
        assert _crore("not a number") == "not a number"


class TestExpectationsComeFromTheSchema:
    """The research targets are derived from the SQL catalog, not a second list."""

    def test_every_concept_maps_to_a_catalogued_table(self):
        from app.ask.tools.sql.catalog import CATALOG

        for concept, table in CONCEPT_TABLES.items():
            assert table in CATALOG, f"{concept} targets {table}, which is not catalogued"

    def test_the_concept_vocabulary_and_the_table_map_agree(self):
        # Both lists are hand-written in different modules; a concept with no
        # table is a finding with nowhere to go.
        assert set(CONCEPTS) == set(CONCEPT_TABLES)

    def test_every_concept_has_a_brief_title(self):
        # brief.py iterates the TITLES, not the findings, so a concept without
        # one is dropped from every brief with no error anywhere. `rfp` was,
        # for its whole existence — the one concept instructions.md calls
        # "the one an NGO can act on this week".
        assert set(CONCEPT_TITLES) == set(CONCEPT_TABLES)

    def test_stated_geography_and_footprint_are_different_concepts(self):
        # A priority is not a spend. Collapsing them is the error the whole
        # agent brief is built to prevent.
        assert CONCEPT_TABLES["stated_geography"] == "funder_locations"
        from app.ingest.research.expectations import CONCEPTS
        assert (CONCEPT_TABLES["footprint"], CONCEPTS["footprint"].row_filter) == (
            "funder_activity", ("kind", "footprint"))

    def test_surrogate_keys_and_provenance_are_never_research_targets(self):
        for concept in CONCEPT_TABLES:
            names = {f.name for f in expected_fields(concept)}
            assert "id" not in names
            assert not names & {"source_url", "fetched_at", "document_id", "content_hash"}
            # A raw foreign key is the writer's job; only the named forms survive.
            assert not any(n.endswith("_id") for n in names), concept

    def test_a_named_foreign_key_survives_as_a_name(self):
        names = {f.name for f in expected_fields("csr_spend")}
        assert {"state", "district"} <= names
        assert "state_location_id" not in names

    def test_required_fields_are_marked(self):
        required = {f.name for f in expected_fields("csr_spend") if f.required}
        assert required == {"fiscal_year", "amount", "domain", "classified_by"}

    def test_enum_values_reach_the_researcher(self):
        kind = next(f for f in expected_fields("partner") if f.name == "partner_kind")
        assert "ngo" in kind.values and "armed_forces" in kind.values
        assert "one of:" in kind.describe()

    def test_an_ngo_is_not_offered_the_funder_only_concepts(self):
        assert "csr_year" not in concepts_for("org")
        assert "csr_year" in concepts_for("funder")

    @pytest.mark.parametrize(
        ("today", "expected"),
        [
            # April onwards, last April-to-March year has closed.
            (date(2026, 9, 29), "FY2025-26"),
            # Before April, it has not.
            (date(2026, 2, 1), "FY2024-25"),
        ],
    )
    def test_the_newest_year_asked_for_is_one_that_has_ended(self, today, expected):
        years = recent_fiscal_years(today)
        assert years[0] == expected
        assert len(years) == 3


class TestPromotionRefusesWhatItCannotWrite:
    async def test_an_ngo_is_not_written_into_funders(self):
        """An NGO now promotes, and the thing that must stay true is which
        table it reaches. The org path never calls a funder writer, so a row
        carrying only funder-shaped findings builds no organisation at all —
        which is the refusal, rather than an NGO landing in `funders`."""
        from app.ingest.catalog.promote_records import funder_from, org_from

        row = {
            "slug": "the-ant", "entity_name": "The ANT", "canonical_name": None,
            "entity_kind": "org", "researched_at": NOW, "schema_version": 2,
            "findings": [{"concept": "identity", "name": "The Ant",
                          "source_url": "https://theant.org",
                          "evidence": "The Ant is a registered society working in Assam.",
                          "confidence": "high"}],
        }
        report = await promote(None, row)
        assert report["entity"] is None
        assert any("org_identity" in r for r in report["reasons"])
        # The two builders read disjoint concepts, which is what keeps the
        # kinds apart before any connection is touched.
        assert org_from(row, row["findings"]) is None
        assert funder_from(row, row["findings"]) is not None


class TestFindingsAreShapedLikeTheRowsTheyBecome:
    """The models and the schema are held together mechanically, not by memory.

    A migration that adds a column changes expected_fields() the next time it
    runs, and these fail until someone decides whether a researcher can find it.
    """

    # The tier pair is the finding's own source, filled into source_type/evidence, never a target.
    # source_year is filled from a calendar-year fiscal_year, never by the researcher.
    EVIDENCE = frozenset({"concept", "evidence", "source_url", "source_name", "confidence", "basis",
                          "source_type", "evidence_tier", "page", "source_year", "source_class"})

    def fields_of(self, concept: str) -> set[str]:
        return set(FINDING_MODELS[concept].model_fields) - self.EVIDENCE

    def test_every_concept_has_a_model(self):
        assert set(FINDING_MODELS) == set(CONCEPT_TABLES)

    @pytest.mark.parametrize("concept", sorted(CONCEPT_TABLES))
    def test_the_model_carries_exactly_what_the_table_expects(self, concept):
        want = {f.name for f in expected_fields(concept)}
        assert self.fields_of(concept) == want

    @pytest.mark.parametrize("concept", sorted(CONCEPT_TABLES))
    def test_a_required_column_is_a_required_field(self, concept):
        model = FINDING_MODELS[concept]
        for expected in expected_fields(concept):
            if not expected.required:
                continue
            field = model.model_fields[expected.name]
            assert field.is_required(), (
                f"{concept}.{expected.name} is NOT NULL in the schema but optional on the model, "
                f"so a finding can be saved that no writer can ever store"
            )

    def test_every_finding_still_needs_its_sentence(self):
        with pytest.raises(ValidationError):
            CsrSpendFinding(
                fiscal_year="FY2024-25",
                amount={"value": 8.0, "unit": "crore", "text": "Rs 8 crore"},
                evidence="too short", source_url="https://a.b/c", confidence="high",
            )


class TestMoneyCarriesItsUnit:
    """The crore bug, closed at the source. It has cost this codebase twice."""

    def test_the_source_wording_is_kept_beside_the_number(self):
        m = Money(value=1068.03, unit="crore", text="Rs 1,068.03 crore")
        assert m.inr == 10_680_300_000
        assert m.text == "Rs 1,068.03 crore"

    @pytest.mark.parametrize(
        ("value", "unit", "inr"),
        [(1.0, "crore", 10_000_000), (1.0, "lakh", 100_000), (4_270_000_000.0, "inr", 4_270_000_000)],
    )
    def test_each_unit_converts_once(self, value, unit, inr):
        assert Money(value=value, unit=unit, text="x").inr == inr

    def test_a_unit_cannot_be_left_to_inference(self):
        # This is the whole point: the old code read "Rs 1,068.03 crore" as
        # 1068.03 because nothing forced the scale to be stated.
        with pytest.raises(ValidationError):
            Money(value=1068.03, text="Rs 1,068.03 crore")

    def test_an_unknown_unit_is_refused(self):
        with pytest.raises(ValidationError):
            Money(value=5, unit="million", text="5 million")


class TestFindingsRefuseContradictions:
    def test_a_row_is_a_project_or_an_aggregate_but_not_both(self):
        with pytest.raises(ValidationError, match="aggregate"):
            CsrSpendFinding(
                fiscal_year="FY2024-25", project_name="Thalassemia Bal Sewa Yojana",
                project_count=12, amount={"value": 8.0, "unit": "crore", "text": "Rs 8 crore"},
                domain="health", classified_by="project_name",
                evidence="The company spent Rs 8 crore across 12 education projects in FY2024-25.",
                source_url="https://a.b/c", confidence="high",
            )

    def test_a_metric_with_no_number_is_not_a_metric(self):
        with pytest.raises(ValidationError, match="neither a value nor a target"):
            MetricFinding(
                name="beneficiaries",
                evidence="The programme reached communities across the district last year.",
                source_url="https://a.b/c", confidence="high",
            )

    def test_a_district_cannot_float_without_its_state(self):
        # "Barpeta" alone cannot be resolved to a locations row; with Assam it can.
        with pytest.raises(ValidationError):
            FootprintFinding(
                fiscal_year="FY2024-25", district="Barpeta",
                evidence="The programme ran in Barpeta district during the year under review.",
                source_url="https://a.b/c", confidence="high",
            )


class TestOldFindingsAreNotPromoted:
    async def test_a_v1_row_is_reported_rather_than_guessed_at(self):
        row = {
            "slug": "acme", "entity_name": "Acme Ltd", "canonical_name": None,
            "entity_kind": "funder", "researched_at": NOW, "schema_version": 1,
            "findings": [{"concept": "csr_year", "label": "FY2024-25 spent", "value": "427",
                          "source_url": "https://a.b/c", "evidence": "x" * 20,
                          "confidence": "high"}],
        }
        report = await promote(None, row)
        assert report["entity"] is None
        assert any("Re-run the research" in r for r in report["reasons"])
        assert TYPED_SINCE == 2


class TestOneConversionTable:
    def test_a_stored_money_finding_converts_through_the_same_table(self):
        # The unit table lived in three places at one point, which is how the
        # crore bug came back. to_inr is the only reader of it now.
        stored = Money(value=94.18, unit="crore", text="Rs 94.18 crore").model_dump(mode="json")
        assert to_inr(stored) == Money(value=94.18, unit="crore", text="x").inr

    @pytest.mark.parametrize("bad", [None, {}, {"value": 5, "unit": "million"}])
    def test_an_unreadable_amount_is_none_not_a_guess(self, bad):
        assert to_inr(bad) is None


class TestTheSummaryCannotUnderreport:
    def test_fact_count_is_required(self):
        with pytest.raises(ValidationError):
            ResearchSummary(
                slug="acme", entity_name="Acme Ltd", entity_kind="funder", status="complete"
            )

    def test_the_kind_is_required_too(self):
        # The parent reads this to decide whether to launch a catalog-writer.
        # Defaulted, every NGO would get one and get back only a refusal.
        with pytest.raises(ValidationError):
            ResearchSummary(
                slug="acme", entity_name="Acme Ltd", status="complete", fact_count=3
            )

    def test_a_finished_run_cannot_still_be_undecided(self):
        # 'unknown' is honest for not_found and wrong_entity and nowhere else:
        # the search that confirms the entity is the search that classifies it.
        for status in ("complete", "partial"):
            with pytest.raises(ValidationError, match="unknown"):
                EntityResearch(
                    entity_name="Acme Ltd", entity_kind="unknown", status=status,
                    stopped_reason="budget spent", summary="A" * 25,
                    findings=[{
                        "concept": "csr_year", "fiscal_year": "FY2024-25",
                        "evidence": "The Bank spent Rs 427 crore on CSR activities in FY2024-25.",
                        "source_url": "https://axis.bank.in/report.pdf", "confidence": "high",
                    }],
                )


class TestPlaceNamesResolveOrAreRefused:
    """Both lists are closed; a district is matched ignoring case, punctuation and a trailing 'district'."""

    @pytest.mark.parametrize(
        ("printed", "canonical"),
        [
            ("Assam", "Assam"), ("assam", "Assam"), ("ASSAM", "Assam"),
            # Names annual reports still print years after they changed.
            ("Orissa", "Odisha"), ("Pondicherry", "Puducherry"), ("Uttaranchal", "Uttarakhand"),
            ("NCT of Delhi", "Delhi"), ("Jammu & Kashmir", "Jammu and Kashmir"),
            ("Tamilnadu", "Tamil Nadu"), ("Assam State", "Assam"),
        ],
    )
    def test_one_spelling_per_state(self, printed, canonical):
        assert canonical_state(printed) == canonical

    @pytest.mark.parametrize("not_a_state", ["Barpeta", "Atlantis", "Northeast", "Assam Pradesh"])
    def test_anything_else_is_refused_rather_than_created(self, not_a_state):
        # A typo that becomes a state row is wrong for good, and nothing in the
        # schema would ever flag it.
        assert canonical_state(not_a_state) is None

    def test_there_are_thirty_six_states_and_union_territories(self):
        assert len(_STATES) == 36

    @pytest.mark.parametrize("printed", ["Ri-Bhoi", "RI BHOI", "ri bhoi district", "Ri Bhoi Dist."])
    def test_one_key_per_district_spelling(self, printed):
        assert district_key(printed) == "ribhoi"


class TestTheWriterSideRecords:
    """Seven new record types, all refusing what the writer cannot store."""

    def base(self, **kw):
        return {"funder_name": "Oil India Limited", **prov(), **kw}

    # program, metric and contact sit on tables carrying both foreign keys, so
    # they name the entity rather than the funder. The rest are funder-only.
    NAMED = (
        (FunderCsrSpendRecord, "funder_name",
         {"fiscal_year": "FY2024-25", "amount": 1.0, "domain": "others", "classified_by": "filed_sector"}),
        (FunderFootprintRecord, "funder_name", {"fiscal_year": "FY2024-25", "state": "Assam"}),
        (FunderPartnerRecord, "funder_name",
         {"fiscal_year": "FY2024-25", "partner_name": "Harsha Trust"}),
        (ProgramRecord, "entity_name", {"name": "Rural Health"}),
        (MetricRecord, "entity_name", {"name": "beneficiaries"}),
        (ContactRecord, "entity_name", {"name": "A. Borgohain"}),
        (OrgRecord, "name", {}),
        (OrgFinancialsRecord, "entity_name", {"fiscal_year": "FY2024-25"}),
        (OrgLocationRecord, "entity_name", {"state": "Assam"}),
    )

    def test_a_market_is_not_a_funder_on_any_of_them(self):
        for model, key, extra in self.NAMED:
            with pytest.raises(ValidationError, match="group of companies"):
                model(**{**prov(), key: "NSE-listed companies", **extra})

    def test_a_real_ngo_name_is_not_mistaken_for_a_market(self):
        """The aggregate guard was written for funders, and the cohort is full
        of names built from the same words it refuses."""
        for name in (
            "Goonj",
            "SOCIETY FOR NORTH EAST HANDMADE PAPER DEVELOPMENT",
            "THE ANT THE ACTION NORTH EAST TRUST",
            "PEOPLES RESOURCE DEVELOPMENT ASSOCIATION",
            "Bodoland Development Foundation (BDF)",
        ):
            assert OrgRecord(name=name, source_type="org_document", evidence_tier="claimed",
                             **prov()).name == name

    def test_fiscal_year_format_is_enforced_on_every_yearly_record(self):
        for model, extra in (
            (FunderCsrSpendRecord, {"amount": 1.0, "domain": "others", "classified_by": "filed_sector"}),
            (FunderFootprintRecord, {"state": "Assam"}),
            (FunderPartnerRecord, {"partner_name": "Harsha Trust"}),
        ):
            with pytest.raises(ValidationError, match="FY2023-24"):
                model(**{**self.base(fiscal_year="FY25"), **extra})

    def test_an_amount_is_inr_and_cannot_be_negative(self):
        with pytest.raises(ValidationError):
            FunderCsrSpendRecord(**self.base(fiscal_year="FY2024-25", amount=-1.0, domain="others",
                                             classified_by="filed_sector"))


class TestPromotionCoversEveryConceptWithAWriter:
    def test_what_is_left_out_is_left_out_for_one_reason(self):
        # Every concept promotes. `grant` was the last exclusion; since 0034 a grant is a partner line,
        # whose org link is nullable.
        assert set(CONCEPT_TABLES) - set(PROMOTABLE) == set()

    def test_a_funder_concept_is_never_the_one_left_out(self):
        # The reason above is the whole reason. A funder concept that stopped
        # being promotable would be a regression, not a design decision.
        from app.ingest.research.expectations import concepts_for

        assert set(concepts_for("funder")) - set(PROMOTABLE) == set()

    def test_programmes_are_written_before_anything_that_names_one(self):
        # csr_spend, footprint, partner and metric all resolve program_name to
        # a program_id, so a programme written after them would leave nulls.
        assert "program" not in WRITE_ORDER
        assert {"csr_spend", "footprint", "partner", "metric"} <= set(WRITE_ORDER)

    def test_every_promotable_concept_is_written_by_one_kind_or_the_other(self):
        """The two orders are the whole dispatch. A concept with a writer and
        no place in either loop is researched, promotable and never written —
        which is the failure the order was split in two to risk."""
        from app.ingest.catalog.promote_records import ORG_WRITE_ORDER

        # Handled outside the fact loops: the entity itself, its documents and
        # its programmes each have their own step.
        apart = {"identity", "csr_year", "program", "document", "org_identity"}
        assert set(PROMOTABLE) - apart == set(WRITE_ORDER) | set(ORG_WRITE_ORDER)

    def test_the_funder_loop_never_tries_an_org_concept(self):
        from app.ingest.catalog.promote_records import ORG_WRITE_ORDER

        # metric and contact sit on tables with both foreign keys, and partner writes the funder's line from
        # either side; nothing else may overlap, or one kind writes the other's table.
        assert set(WRITE_ORDER) & set(ORG_WRITE_ORDER) == {"metric", "contact", "partner"}


class TestResearchGoalsAsksTheRightTables:
    """The kind decides the tables AND the foreign key, and both have to move
    together. `_held_per_concept` used to walk every concept in the registry
    emitting `WHERE funder_id = %s`, which worked only while every table had
    one. The day org tables joined the registry it became `SELECT … FROM orgs
    WHERE funder_id = %s` — an UndefinedColumn swallowed by the broad `except`
    in research_goals, for FUNDER runs too, since the loop runs before anything
    is printed. Nothing caught it, which is why this captures the SQL.
    """

    class _Cursor:
        async def fetchone(self):
            return {"n": 0, "years": []}

    class _Conn:
        def __init__(self):
            self.sql: list[str] = []

        async def execute(self, sql, params=None):
            self.sql.append(" ".join(sql.split()))
            return TestResearchGoalsAsksTheRightTables._Cursor()

    async def _sql_for(self, kind):
        from app.ingest.catalog.save import held_per_concept

        conn = self._Conn()
        await held_per_concept(conn, 7, kind)
        return conn.sql

    @pytest.mark.parametrize(
        ("kind", "fk", "other"), [("funder", "funder_id", "org_id"), ("org", "org_id", "funder_id")]
    )
    async def test_every_query_uses_the_foreign_key_for_its_kind(self, kind, fk, other):
        from app.ingest.research.expectations import CONCEPT_TABLES, concepts_for

        queries = await self._sql_for(kind)
        assert queries, f"{kind} asked nothing"
        for sql in queries:
            # An NGO's funder_activity lines are the ones naming it as the partner.
            via = "partner_org_id" if kind == "org" and "FROM funder_activity" in sql else fk
            assert f"WHERE {via} = %s" in sql, sql
            assert other not in sql, sql
        # And only tables this kind actually offers — the entity's own row is
        # the match already in hand, so it is counted rather than queried.
        asked = {sql.split(" FROM ")[1].split()[0] for sql in queries}
        offered = {CONCEPT_TABLES[c] for c in concepts_for(kind)}
        assert asked <= offered
        assert "orgs" not in asked and "funders" not in asked

    async def test_an_org_is_asked_about_its_own_tables(self):
        queries = " | ".join(await self._sql_for("org"))
        for table in ("org_identifiers", "org_financials", "org_locations"):
            assert table in queries
        assert "funder_identifiers" not in queries

    @pytest.mark.parametrize("kind", ["unknown", "", "FUNDER", "ngo"])
    async def test_a_kind_that_is_not_a_kind_is_refused_with_the_rule(self, kind):
        """`unknown` is a save-time value for not_found and wrong_entity rows,
        and the DB CHECK keeps it readable — but it is never a research target.
        A run given one would get the funder list, which is F6 exactly."""
        from app.ingest.tools.catalog_tools import funder_dossier, research_goals

        for tool in (research_goals, funder_dossier):
            out = await tool.ainvoke({"name": "Arpan", "entity_kind": kind})
            assert out.startswith("REFUSED:"), out
            # Correctable: it says what to send instead and how to decide.
            assert "'funder'" in out and "'org'" in out

    def test_the_kind_is_required_and_has_no_default(self):
        # A default is what made this decorative before: research_goals
        # defaulted to "funder" and nothing ever passed anything else.
        from app.ingest.tools.catalog_tools import research_goals

        schema = research_goals.args_schema.model_fields
        assert schema["entity_kind"].is_required()
        assert not schema["years"].is_required()


class TestTheWorkingBoardReadsThesePhrases:
    """The Import board (frontend features/ingest/lib/board.ts) reads two tool replies as prose."""

    @pytest.mark.parametrize("kind", ["funder", "org"])
    async def test_research_goals_lists_one_concept_per_line(self, kind, monkeypatch):
        import re

        from app.ingest.research.coverage import concepts_for
        from app.ingest.tools import catalog_tools

        class _Conn:
            async def execute(self, *a, **k):
                return self

            async def fetchone(self):
                return None

        class _Pool:
            @asynccontextmanager
            async def connection(self):
                yield _Conn()

        patch_catalog(monkeypatch, "get_pool", lambda: _Pool())
        out = await catalog_tools.research_goals.ainvoke({"name": "Arpan", "entity_kind": kind})
        # The board's "4 of 13 found" counts these lines.
        assert len(re.findall(r"^\w+ -> ", out, re.MULTILINE)) == len(concepts_for(kind))

    async def test_a_scanned_pdf_says_so(self, tmp_path, monkeypatch):
        from app.core import extract
        from app.ingest.reading import ocr
        from app.ingest.tools import research_tools

        (tmp_path / "report.pdf").write_bytes(b"%PDF")
        monkeypatch.setattr(research_tools, "downloads_dir", lambda: tmp_path)
        monkeypatch.setattr(ocr, "enabled", lambda: False)
        monkeypatch.setattr(extract, "pdf_page_texts", lambda *a: (12, ["", ""]))
        out = await research_tools.read_document_pages.ainvoke({"filename": "report.pdf"})
        # The board labels the line "Scanned — no text to read" from this phrase.
        assert "most likely scanned" in out


class TestTheCatalogWriterCannotResearch:
    """The second subagent exists to check the write, not to add to it."""

    def test_it_holds_no_research_tools(self):
        names = {t.name for t in CATALOG_WRITER["tools"]}
        assert names == {"promote_research", "funder_dossier"}
        # No search, no fetch, no save: every value it writes came out of a
        # saved research row through fixed SQL.
        assert not names & {"search_public_sources", "read_page", "fetch_document",
                            "read_document_pages", "save_research"}

    def test_it_runs_in_its_own_context(self):
        assert CATALOG_WRITER["mode"] == "isolated"
        assert CATALOG_WRITER["response_format"] is PromotionReport

    def test_both_subagents_are_registered(self):
        # A subagent defined and not passed to create_deep_agent is a subagent
        # the model cannot launch — the same bug plan_import had.
        import inspect

        from app.ingest import agent as agent_module

        source = inspect.getsource(agent_module.build_ingest_agent)
        assert "ENTITY_RESEARCHER" in source and "CATALOG_WRITER" in source

    def test_the_instructions_tell_the_main_agent_to_launch_it(self):
        from app.ingest.agent import INSTRUCTIONS

        assert "catalog-writer" in INSTRUCTIONS

    def test_a_report_must_say_how_many_rows_it_wrote(self):
        with pytest.raises(ValidationError):
            PromotionReport(slug="acme")

    def test_nothing_written_is_a_valid_report_when_it_says_why(self):
        report = PromotionReport(
            slug="the-ant", rows_written=0,
            held_back=["researched as an organisation, not a funder"],
        )
        assert report.rows_written == 0 and report.held_back


class TestASaveMergesWithTodaysRow:
    """A short re-run once replaced a long one and lost fifteen findings; a save now merges instead."""

    def test_the_save_takes_no_findings_and_no_replace(self):
        fields = save_research.args_schema.model_fields
        assert "findings" not in fields and "replace" not in fields

    def test_the_docstring_says_it_merges(self):
        assert "merge" in (save_research.description or "").lower()


class TestNothingResearchedIsSilentlyDropped:
    """A finding field with no record field is a fact that gets found,
    evidenced, saved — and thrown away on promotion without a word.

    Seven were: five of the ten statutory CSR items, the parent-company link
    and india_csr. That is the "pulled the information but nothing got
    saved" complaint in miniature, and nothing in the code would have said so.
    """

    # source_year reaches as_of where a foreign amount can land, and is the evidence's own year elsewhere.
    EVIDENCE = frozenset({"concept", "evidence", "source_url", "source_name", "confidence", "basis", "page",
                          "source_year", "source_class"})

    @pytest.mark.parametrize("concept", sorted(CONCEPT_TABLES))
    def test_every_finding_field_reaches_a_record(self, concept):
        fields = set(FINDING_MODELS[concept].model_fields) - self.EVIDENCE
        record = CONCEPT_RECORDS.get(concept)
        carried = set(record.model_fields) if record else set()
        excused = set(NOT_WRITTEN.get(concept, {}))
        dropped = sorted(
            f for f in fields
            if RENAMED.get((concept, f), f) not in carried and f not in excused
        )
        assert not dropped, (
            f"{concept}: researched and never written — {dropped}. Add the field to its "
            f"record and writer, or name it in the concept's not_written with a reason."
        )

    def test_the_excuses_are_reasons_not_labels(self):
        for concept, fields in NOT_WRITTEN.items():
            for field, reason in fields.items():
                assert len(reason) > 12, f"{concept}.{field}: {reason!r} explains nothing"

    def test_nothing_is_excused_that_is_actually_written(self):
        # An excuse left behind after the field was wired up would hide the
        # next real drop on that concept.
        for concept, fields in NOT_WRITTEN.items():
            record = CONCEPT_RECORDS.get(concept)
            if record is None:
                continue
            stale = sorted(set(fields) & set(record.model_fields))
            assert not stale, f"{concept}: {stale} are written now — drop the NOT_WRITTEN entry"

    def test_all_ten_statutory_items_are_carried(self):
        items = {
            "average_net_profit", "prescribed_csr", "spent_on_projects", "admin_overheads",
            "impact_assessment_cost", "total_spent", "unspent_transferred", "excess_spent",
            "impact_assessment_done", "section_135_applicable",
        }
        assert items <= set(FunderCsrYearRecord.model_fields)
        assert items <= set(CSR_YEAR_UPDATABLE)


class TestAParentIsLinkedOnlyWhenTheMatcherWouldMerge:
    def test_only_the_merging_methods_count(self):
        # Match.resolved happens to be False for a trigram hit because its
        # funder_id is None. Relying on that made the policy accidental.
        assert set(MERGEABLE) == {"identifier", "exact", "alias", "boilerplate", "website"}
        assert "trigram" not in MERGEABLE
        assert "none" not in MERGEABLE


class TestScheduleVIIIsAShelfNotAGuess:
    """A closed statutory list is safe to normalise against; a funder's own
    wording is not. Anything that does not place leaves csr_sector_id NULL."""

    @pytest.mark.parametrize(
        ("theme", "slug"),
        [
            ("Healthcare", "csr-hunger-poverty-health"),
            ("Education & Skilling", "csr-education-and-livelihoods"),
            ("Swachh Bharat sanitation drive", "csr-hunger-poverty-health"),
            ("Women empowerment", "csr-gender-equality-and-inequality"),
            ("Tree plantation", "csr-environment-and-animal-welfare"),
            ("Rural Development", "csr-rural-development"),
            ("Disaster relief", "csr-disaster-management"),
        ],
    )
    def test_a_recognisable_theme_is_placed(self, theme, slug):
        assert clause_for(theme) == slug

    @pytest.mark.parametrize("theme", ["Building Human Capital", "Project Unnati", "", None])
    def test_anything_needing_interpretation_is_left_alone(self, theme):
        # "Building Human Capital" is not Education until a person decides so.
        assert clause_for(theme) is None

    def test_skilling_reaches_education_before_rural_reaches_rural_development(self):
        # Ordering in CLAUSES is load-bearing: many themes mention "rural".
        assert clause_for("rural skill development centre") == "csr-education-and-livelihoods"


class TestOnlySharedMailboxesAreRecorded:
    def contact(self, **kw):
        return ContactFinding(
            name="R. Sharma", kind="grants",
            evidence="The CSR page lists this address for partnership enquiries from NGOs.",
            source_url="https://a.b/c", confidence="high", **kw,
        )

    @pytest.mark.parametrize(
        "email",
        # An allowlist of role words would have refused the last two, which is
        # most of what a fundraiser actually wants.
        ["csr@sbifoundation.in", "grants@itc.in", "csrhelpdesk@itc.in", "youthforindia@sbi.co.in"],
    )
    def test_a_shared_mailbox_is_kept(self, email):
        assert self.contact(email=email, is_role_mailbox=True).email == email

    @pytest.mark.parametrize("email", ["r.sharma@sbi.co.in", "rsharma@sbi.co.in", "sharma@x.org"])
    def test_an_individuals_address_is_refused_even_when_attested(self, email):
        with pytest.raises(ValidationError, match="personal address"):
            self.contact(email=email, is_role_mailbox=True)

    def test_an_address_with_no_attestation_is_refused(self):
        with pytest.raises(ValidationError, match="shared mailbox"):
            self.contact(email="csr@sbifoundation.in")

    def test_no_email_is_always_fine(self):
        assert self.contact().email is None


class TestRfpIsNowAConcept:
    def test_it_has_a_table_a_model_and_a_writer(self):
        assert CONCEPT_TABLES["rfp"] == "rfps"
        assert "rfp" in FINDING_MODELS
        assert "rfp" in PROMOTABLE
        assert "rfp" in WRITE_ORDER

    def test_the_grant_band_cannot_be_inverted(self):
        with pytest.raises(ValidationError, match="inverted"):
            RfpRecord(
                funder_name="SBI Foundation", title="A call", amount_min=100.0, amount_max=10.0,
                source_url="https://a.b/c", source_name="x", fetched_at=NOW,
            )

    def test_eligibility_survives_as_separate_lines(self):
        rec = RfpRecord(
            funder_name="SBI Foundation", title="Youth for India 2026",
            eligibility=["80G registration", "3 years of audited accounts"],
            source_url="https://a.b/c", source_name="x", fetched_at=NOW,
        )
        assert len(rec.eligibility) == 2


class TestPromotingTwiceChangesNothing:
    """Re-promotion used to churn six rows a run with no duplicate to show for
    it: two findings resolving to one row, and a float artifact."""

    def test_a_crore_amount_is_a_whole_number_of_rupees(self):
        # 4.73 * 10_000_000 is 47300000.00000001 in binary floating point.
        assert Money(value=4.73, unit="crore", text="Rs 4.73 crore").inr == 47_300_000
        assert to_inr({"value": 4.73, "unit": "crore", "text": "x"}) == 47_300_000

    def test_the_diff_tolerance_scales_with_the_amount(self):
        # An absolute 1e-9 epsilon is below float precision at crore scale, so
        # every comparison read as a change.
        assert diff_row({"amount": 47_300_000}, {"amount": 47300000.00000001}) == {}
        assert "amount" in diff_row({"amount": 47_300_000}, {"amount": 47_400_000})

    def test_two_findings_on_one_row_are_distinguished(self):
        # Distinct findings can still resolve to one row: two sector wordings
        # under the same Schedule VII clause, or two unresolved programme names
        # that are both a NULL program_id.
        spend = CsrSpendFinding(
            fiscal_year="FY2024-25", sector="Healthcare",
            amount={"value": 1.0, "unit": "crore", "text": "Rs 1 crore"},
            domain="health", classified_by="filed_sector",
            evidence="The company spent Rs 1 crore on healthcare during the year.",
            source_url="https://a.b/c", confidence="high",
        )
        first = _row_identity("csr_spend", spend, None, None, None, 7)
        same = _row_identity("csr_spend", spend, None, None, None, 7)
        other = _row_identity("csr_spend", spend, None, None, None, 9)
        assert first == same
        assert first != other


class TestJsonbColumnsCompareByValue:
    def test_a_jsonb_round_trip_is_not_a_change(self):
        # Postgres returns jsonb as a dict; the proposed value is the JSON
        # string about to be sent. Comparing them directly made every re-run
        # of an RFP look like an edit.
        stored = {"requirements": ["Registered under 80G"]}
        proposed = '{"requirements": ["Registered under 80G"]}'
        assert diff_row({"eligibility": stored}, {"eligibility": proposed}) == {}

    def test_a_real_jsonb_change_is_still_seen(self):
        assert "eligibility" in diff_row(
            {"eligibility": {"requirements": ["80G"]}},
            {"eligibility": '{"requirements": ["12A"]}'},
        )


class TestTheOrgWriter:
    """An NGO reaches the catalog the way a funder does, bar one rule: a value from
    an equal or weaker source is filled where blank, never overwritten."""

    class _Conn:
        """Replays a queued row per execute() and records the SQL."""

        def __init__(self, rows):
            self.rows, self.sql, self.params = list(rows), [], []

        async def execute(self, sql, params=None):
            self.sql.append(" ".join(sql.split()))
            self.params.append(params)
            return self

        async def fetchone(self):
            return self.rows.pop(0) if self.rows else None

        async def fetchall(self):
            return self.rows.pop(0) if self.rows else []

    def rec(self, **kw):
        from app.ingest.catalog.rows import OrgRecord

        return OrgRecord(**{"name": "Goonj", "source_type": "org_document", "evidence_tier": "claimed",
                            **prov(), **kw})

    @staticmethod
    def stored(**kw):
        from app.ingest.catalog.writer_org import ORG_UPDATABLE

        return {"name": "Goonj", "aliases": [], "source_type": "org_document",
                "source_url": "https://goonj.org", **dict.fromkeys(ORG_UPDATABLE), **kw}

    async def test_a_new_org_is_inserted_as_a_placeholder(self):
        from app.ingest.catalog.matcher import Match
        from app.ingest.catalog.writer_org import write_org

        conn = self._Conn([None, {"id": 42}])
        status, org_id, _changes, conflicts = await write_org(
            conn, self.rec(legal_form="Trust"), Match("none")
        )
        assert (status, org_id, conflicts) == ("added", 42, [])
        insert = next(q for q in conn.sql if q.startswith("INSERT INTO orgs"))
        # Not 'in_vetting': an imported row and a row the client vetted must be
        # tellable apart in the registry.
        assert "'placeholder'" in insert

    async def test_an_existing_org_is_filled_not_overwritten(self):
        """The whole reason the org rule differs from write_funder's: an equal source fills, never wins."""
        from app.ingest.catalog.matcher import Match
        from app.ingest.catalog.writer_org import write_org

        conn = self._Conn([
            self.stored(org_kind="cso", legal_form="Registered Society (Societies Registration Act)"),
        ])
        status, _id, changes, conflicts = await write_org(
            conn, self.rec(legal_form="Society", registration_date=date(1999, 3, 12)),
            Match("exact", 9),
        )
        assert status == "updated"
        assert set(changes) == {"registration_date"}
        assert len(conflicts) == 1 and "Registered Society" in conflicts[0].describe()
        update = next(q for q in conn.sql if q.startswith("UPDATE orgs"))
        assert "legal_form" not in update and "source_type" not in update

    async def test_nothing_to_fill_writes_nothing_at_all(self):
        from app.ingest.catalog.matcher import Match
        from app.ingest.catalog.writer_org import write_org

        conn = self._Conn([self.stored(org_kind="cso", legal_form="Trust")])
        status, _, changes, conflicts = await write_org(
            conn, self.rec(legal_form="Trust"), Match("exact", 9)
        )
        # Provenance describes the write, so with nothing written it stays put.
        assert (status, changes, conflicts) == ("matched", {}, [])
        assert not any(q.startswith("UPDATE orgs") for q in conn.sql)

    async def test_an_unstated_kind_is_not_a_finding_that_contradicts_one(self):
        """orgs.org_kind is NOT NULL DEFAULT 'cso', so it is never a blank to
        fill — a default on the record would only ever read as research
        disagreeing with every intermediary and government row we hold."""
        from app.ingest.catalog.matcher import Match
        from app.ingest.catalog.writer_org import write_org

        conn = self._Conn([self.stored(org_kind="intermediary", legal_form="Trust")])
        status, _id, changes, conflicts = await write_org(
            conn, self.rec(legal_form="Trust"), Match("exact", 9)
        )
        assert self.rec().org_kind is None
        assert (status, changes, conflicts) == ("matched", {}, [])

    async def test_write_org_writes_no_identifier(self):
        """Each registration is its own finding with its own source and status (write_org_identifier)."""
        from app.ingest.catalog.matcher import Match
        from app.ingest.catalog.writer_org import write_org

        conn = self._Conn([None, {"id": 42}])
        await write_org(
            conn, self.rec(identifiers={"12a": "AAATG5219M", "80g": "AAATG5219MF2021"}),
            Match("none"),
        )
        assert not any("org_identifiers" in q for q in conn.sql)

    async def test_a_free_slug_steps_aside_for_one_already_taken(self):
        from app.ingest.catalog.writer import free_slug

        conn = self._Conn([{"?": 1}, None])
        assert await free_slug(conn, "goonj", "orgs") == "goonj-2"
        assert all("FROM orgs" in q for q in conn.sql)

    async def test_a_registered_address_only_fills_an_empty_one(self):
        from app.ingest.catalog.writer import Owner
        from app.ingest.catalog.writer_org import set_registered_location

        conn = self._Conn([None])
        assert await set_registered_location(conn, Owner.org(42), 7) is False
        assert "registered_location_id IS NULL" in conn.sql[0]


class TestASaveIsCountedPerConcept:
    def test_every_label_promotion_counts_under_names_a_concept(self):
        # A label with no concept would drop its rows from Import's Done step without a sound.
        import re

        from app.ingest.catalog import promote, promote_documents, promote_facts, promote_records
        from app.ingest.research.coverage import CONCEPT_OF_WRITTEN

        source = "".join(inspect.getsource(m) for m in (promote, promote_documents, promote_facts, promote_records))
        labels = set(re.findall(r'count_write\(report, "([^"]+)"', source))
        assert labels and labels - set(CONCEPT_OF_WRITTEN) == set()

    def test_the_entity_and_its_years_count_alongside_the_tables(self):
        from app.ingest.research.coverage import changes_by_concept

        report = {
            "entity": {"kind": "funder", "status": "added", "id": 7, "name": "X"},
            "csr_years": [{"fiscal_year": "FY2023-24", "status": "added"},
                          {"fiscal_year": "FY2022-23", "status": "matched"}],
            "written": {"funder_activity (spend)": {"added": 2, "updated": 1}, "documents": {"added": 3}},
        }
        assert changes_by_concept(report) == {
            "identity": {"added": 1, "updated": 0},
            "csr_year": {"added": 1, "updated": 0},
            "csr_spend": {"added": 2, "updated": 1},
            "document": {"added": 3, "updated": 0},
        }

    def test_a_second_save_that_writes_nothing_keeps_the_first(self):
        from app.ingest.research.coverage import saved_record

        first = saved_record(None, {"entity": {"kind": "funder", "status": "added", "id": 7},
                                    "written": {"metrics": {"added": 4}}}, {"identity": 1, "metric": 4})
        assert first["rows_before"] == {"identity": 0, "metric": 0}
        again = {"entity": {"kind": "funder", "status": "matched", "id": 7}, "written": {}}
        assert saved_record(first, again, {"identity": 1, "metric": 4}) is None

    def test_a_first_save_refused_before_writing_is_not_a_save(self):
        from app.ingest.research.coverage import saved_record

        refused = {"entity": None, "written": {}, "reasons": ["resembles X: not merged"]}
        assert saved_record(None, refused, None) is None

    def test_a_later_save_that_writes_more_keeps_the_first_before(self):
        from app.ingest.research.coverage import saved_record

        first = saved_record(None, {"entity": {"kind": "funder", "status": "added", "id": 7},
                                    "written": {"metrics": {"added": 4}}}, {"identity": 1, "metric": 4})
        more = {"entity": {"kind": "funder", "status": "matched", "id": 7}, "written": {"metrics": {"added": 2}}}
        second = saved_record(first, more, {"identity": 1, "metric": 6})
        assert second["rows_before"] == {"identity": 0, "metric": 0}
        assert second["changes"]["metric"] == {"added": 6, "updated": 0}


class TestAnsweringANameWaitingForReview:
    async def test_same_needs_the_candidate(self, client_for):
        from app.api.routes import ingest as ingest_api

        async with client_for(ingest_api.router) as client:
            response = await client.post("/api/ingest/queue/4", json={"answer": "same"})
        assert response.status_code == 422

    async def test_the_answer_reaches_the_repository(self, client_for, monkeypatch):
        from app.api.routes import ingest as ingest_api

        seen = {}

        async def fake(pool, item_id, **kw):
            seen.update(item_id=item_id, **kw)
            return {"id": item_id, "status": "accepted"}

        monkeypatch.setattr("app.api.routes.ingest.repo.answer_queue", fake)
        async with client_for(ingest_api.router) as client:
            response = await client.post("/api/ingest/queue/4", json={"answer": "same", "candidate_id": 9})
        assert response.status_code == 200 and response.json() == {"id": 4, "status": "accepted"}
        assert seen["same"] is True and seen["candidate_id"] == 9

    async def test_the_answer_is_written_as_the_owner(self, client_for, monkeypatch):
        from app.api.routes import ingest as ingest_api
        from app.db.pool import CallerPool

        pools = []

        async def fake(pool, item_id, **kw):
            pools.append(pool)
            return {"id": item_id, "status": "rejected"}

        monkeypatch.setattr("app.api.routes.ingest.repo.answer_queue", fake)
        async with client_for(ingest_api.router) as client:
            response = await client.post("/api/ingest/queue/4", json={"answer": "different"})
        assert response.status_code == 200
        assert not isinstance(pools[0], CallerPool)

    async def test_a_name_already_answered_is_404(self, client_for, monkeypatch):
        from app.api.routes import ingest as ingest_api

        async def fake(pool, item_id, **kw):
            return None

        monkeypatch.setattr("app.api.routes.ingest.repo.answer_queue", fake)
        async with client_for(ingest_api.router) as client:
            response = await client.post("/api/ingest/queue/4", json={"answer": "different"})
        assert response.status_code == 404


class TestListingWorkbooksForTheSpreadsheetsCard:
    async def test_only_workbooks_with_their_folder(self, client_for, monkeypatch):
        from app.api.routes import ingest as ingest_api
        from app.integrations import storage

        async def fake(bucket, prefix=""):
            return [
                {"key": "mca_csr/csr_2023-24.xlsx", "size": 2048, "updated_at": "2026-09-01T10:00:00Z"},
                {"key": "notes.pdf", "size": 1, "updated_at": None},
                {"key": "cso.xlsx", "size": None, "updated_at": None},
            ]

        monkeypatch.setattr(storage, "list_all", fake)
        async with client_for(ingest_api.router) as client:
            body = (await client.get("/api/ingest/workbooks")).json()
        assert [w["path"] for w in body] == ["staff-sources/mca_csr/csr_2023-24.xlsx", "staff-sources/cso.xlsx"]
        assert body[0]["folder"] == "mca_csr" and body[0]["updated_at"] == "2026-09-01"
        assert body[1]["folder"] == "" and body[1]["folder_label"] == "Not in a folder"

    @pytest.mark.parametrize("bucket", ["../x", "org-vault", "source-archive"])
    async def test_any_bucket_but_the_staff_one_is_refused(self, client_for, bucket):
        # The Doc Vault holds an org's private files; they are never listed as staff datasets.
        from app.api.routes import ingest as ingest_api

        async with client_for(ingest_api.router) as client:
            response = await client.get("/api/ingest/workbooks", params={"bucket": bucket})
        assert response.status_code == 422


class TestOnlyTheStaffBucketHoldsStaffData:
    def test_a_vault_workbook_cannot_be_picked(self):
        from app.ingest.reading.staff_sources import check_pick

        assert isinstance(check_pick("org-vault/12/abc-accounts.xlsx"), str)
        assert check_pick("staff-sources/mca_csr/abc.xlsx") == ("staff-sources", "mca_csr/abc.xlsx", "MCA CSR Data (MCA CDM)")


class TestTheReviewCardSpeaksPlainly:
    """The review card shows findings and questions with no table, column or enum codes in them."""

    URL = "https://example.org/about"

    def test_a_finding_becomes_facts_with_amounts_in_rupees(self):
        from app.ingest.catalog import review

        f = {"concept": "csr_year", "fiscal_year": "FY2023-24", "evidence": "x" * 30, "source_url": self.URL,
             "prescribed_csr": {"value": 4.37, "unit": "crore", "text": "Rs 4.37 crore"},
             "section_135_applicable": True, "notes": "kept out"}
        assert review.facts(f) == [{"label": "Prescribed CSR", "value": 43700000.0, "money": True}]

    def test_codes_become_words(self):
        from app.ingest.catalog import review

        assert review.code_words("corporate_csr") == "Corporate CSR"
        assert review.code_words("12a") == "12A"
        assert review.code_words("SBI Foundation") == "SBI Foundation"

    @pytest.mark.parametrize(("finding", "expected"), [
        ({"evidence_tier": "evidenced"}, "confirmed"),
        ({"evidence_tier": "claimed", "source_url": "https://x.gov.in/a.pdf"}, "self_reported"),
        ({"source_url": "https://www.mca.gov.in/csr"}, "confirmed"),
        ({"source_url": "https://staff-sources.sangam.invalid/doc/1", "source_class": 2}, "self_reported"),
        ({"source_url": "https://www.coalindia.in/csr", "source_class": 2}, "confirmed"),
        ({"source_url": "https://indiacsr.in/coal-india-report.pdf", "source_class": 3}, "claimed"),
        ({"source_url": "https://en.wikipedia.org/wiki/X"}, "claimed"),
        ({"source_url": "https://bank.example/annual-report.pdf"}, "claimed"),
    ])
    def test_a_funders_tag_follows_the_source_class(self, finding, expected):
        from app.ingest.catalog import review

        assert review.tag(finding, entity_kind="funder") == expected

    @pytest.mark.parametrize(("finding", "expected"), [
        ({"evidence_tier": "evidenced", "source_url": "https://indiacsr.in/x", "source_class": 3}, "confirmed"),
        ({"evidence_tier": "claimed", "source_url": "https://x.gov.in/a.pdf", "source_class": 1}, "self_reported"),
        ({"source_url": "https://indiacsr.in/ngo-report.pdf", "source_class": 3}, "confirmed"),
        ({"source_url": "https://en.wikipedia.org/wiki/X", "source_class": 3}, "self_reported"),
        ({"source_url": "https://staff-sources.sangam.invalid/doc/1"}, "confirmed"),
    ])
    def test_an_ngos_tag_is_unchanged(self, finding, expected):
        from app.ingest.catalog import review

        assert review.tag(finding, entity_kind="org") == expected

    def test_an_old_row_takes_its_own_site_from_its_identity(self):
        from app.ingest.catalog import review

        row = {"entity_kind": "funder", "canonical_name": "Coal India Limited",
               "findings": [{"concept": "identity", "name": "Coal India Limited", "website": "https://www.coalindia.in",
                             "source_url": "https://www.coalindia.in/about"},
                            {"concept": "csr_spend", "source_url": "https://coalindia.in/csr/report.pdf"},
                            {"concept": "partner", "source_url": "https://en.wikipedia.org/wiki/Coal_India"}]}
        tags = {a["concept"]: a["tag"] for a in review.answers(row)}
        assert tags["csr_spend"] == "confirmed" and tags["partner"] == "claimed"

    def test_a_website_only_a_third_party_names_is_not_its_own_site(self):
        from app.ingest.catalog import review

        row = {"entity_kind": "funder", "canonical_name": "Coal India Limited",
               "findings": [{"concept": "identity", "name": "Coal India Limited", "website": "https://www.coalindia.in",
                             "source_url": self.URL},
                            {"concept": "csr_spend", "source_url": "https://coalindia.in/csr/report.pdf"}]}
        assert {a["concept"]: a["tag"] for a in review.answers(row)}["csr_spend"] == "claimed"

    def test_a_page_naming_another_body_never_becomes_the_funders_site(self):
        from app.ingest.catalog import review

        row = {"entity_kind": "funder", "canonical_name": "Coal India Limited",
               "findings": [{"concept": "identity", "name": "XYZ Foundation", "website": "https://evil.org",
                             "source_url": "https://evil.org/about"},
                            {"concept": "csr_spend", "source_url": "https://evil.org/csr"}]}
        assert {a["concept"]: a["tag"] for a in review.answers(row)}["csr_spend"] == "claimed"

    def test_identity_first_then_one_per_topic(self):
        from app.ingest.catalog import review

        row = {"findings": [{"concept": c, "source_url": self.URL} for c in ("partner", "partner", "footprint", "identity")]}
        assert [a["concept"] for a in review.answers(row)] == ["identity", "partner", "footprint", "partner"]

    def test_missing_topics_say_why(self):
        from app.ingest.catalog import review

        row = {"findings": [{"concept": "partner"}], "gaps": [
            {"concept": "partner", "reason": "blocked", "detail": "found anyway"},
            {"concept": "rfp", "reason": "not_stated", "detail": "no call"},
            {"concept": "rfp", "reason": "blocked", "detail": "403"},
            {"concept": "csr_year", "field": "admin_overheads", "reason": "not_stated", "detail": "one field"},
        ]}
        assert [(m["concept"], m["tag"]) for m in review.missing(row)] == [("rfp", "couldnt_read")]

    def test_a_question_keeps_its_id_and_loses_its_column_names(self):
        from app.ingest.catalog import review

        q = review.question({"id": "abc", "case": 3, "table": "funder_csr_years", "label": "FY2023-24",
                             "changes": {"prescribed_csr": {"old": 1, "new": 2}, "funder_type": {"old": "corporate_csr", "new": "x"}},
                             "choices": ["update", "keep"]})
        assert q["id"] == "abc"
        assert [(f["label"], f["money"]) for f in q["fields"]] == [("Prescribed CSR", True), ("Funder type", False)]
        assert q["fields"][1]["old"] == "Corporate CSR"
        assert [c["label"] for c in q["choices"]] == ["Use the new one", "Keep what Sangam has"]
        assert "_" not in q["topic"]

    def test_an_activity_question_is_titled_by_its_kind_and_amounts_are_numbers(self):
        from app.ingest.catalog import review

        q = review.question({"id": "p1", "case": 3, "table": "funder_activity", "label": "partner · KABIL",
                             "row_kind": "partner", "changes": {"amount": {"old": "43700000.00", "new": 5}},
                             "choices": ["keep"]})
        assert q["topic"] == review.topic("partner")
        assert q["about"] == "KABIL"
        assert q["fields"][0]["old"] == 43700000.0

    async def test_a_funder_review_with_a_third_party_finding_is_served(self, client_for, monkeypatch):
        from app.api.routes import ingest as ingest_api
        from app.ingest.catalog import review

        row = {"entity_kind": "funder", "findings": [
            {"concept": "partner", "source_url": "https://en.wikipedia.org/wiki/X", "source_class": 3}]}

        async def view(slug, caller):
            return {"slug": "acme", "name": "Acme", "kind": "funder", "existing": False,
                    "answers": review.answers(row), "missing": [], "questions": [], "saves": []}

        monkeypatch.setattr("app.ingest.catalog.save.review_view", view)
        async with client_for(ingest_api.router) as client:
            resp = await client.get("/api/ingest/research/acme/review")
        assert resp.status_code == 200
        assert resp.json()["answers"][0]["tag"] == "claimed"

    async def test_no_research_is_404(self, client_for, monkeypatch):
        from app.api.routes import ingest as ingest_api

        async def none(slug, caller):
            return None

        monkeypatch.setattr("app.ingest.catalog.save.review_view", none)
        async with client_for(ingest_api.router) as client:
            assert (await client.get("/api/ingest/research/nobody/review")).status_code == 404
