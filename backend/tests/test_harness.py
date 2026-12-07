"""The tool surface deepagents gives us, and the parts we take back.

`create_deep_agent` is a preset. It adds eight filesystem tools and, whenever
any subagent is declared, a `general-purpose` one carrying the main agent's
entire tool list. Neither was asked for, and the second could write to the
catalog under none of the importer's instructions. These tests pin both, so a
library upgrade cannot quietly restore them.
"""

from __future__ import annotations

from typing import Annotated

import pytest
from langchain_core.tools import InjectedToolCallId, tool
from langgraph.types import Command

from app.agentkit.harness import (
    FILESYSTEM_TOOLS,
    REQUIRED_MINIMUM,
    SKILL_READING_TOOLS,
    install,
)


@tool
def read_file(path: str) -> str:
    """Stand-in for the deepagents built-in."""
    return path


@tool
def db_query(sql: str) -> str:
    """Stand-in for one of ours."""
    return sql


class TestTheProfileIsInstalled:
    def test_install_is_idempotent(self):
        install()
        install()  # a second builder must not raise or double-register

    def test_it_resolves_for_the_model_we_run(self):
        from deepagents.profiles.harness.harness_profiles import _harness_profile_for_model

        from app.agentkit.models import resolve_model
        from app.core.config import get_settings

        install()
        profile = _harness_profile_for_model(resolve_model(get_settings().model), None)
        assert profile.general_purpose_subagent is not None
        assert profile.general_purpose_subagent.enabled is False

    def test_the_profile_does_not_decide_tools(self):
        # A profile is registered per PROVIDER, so it is global to every agent
        # sharing a model. Sangam Import needs read_file to load a skill and
        # Ask Sangam must not have it, so the tool surface is per-agent
        # middleware instead.
        from deepagents.profiles.harness.harness_profiles import _harness_profile_for_model

        from app.agentkit.models import resolve_model
        from app.core.config import get_settings

        install()
        profile = _harness_profile_for_model(resolve_model(get_settings().model), None)
        assert not profile.excluded_tools

    @pytest.mark.parametrize("name", sorted(FILESYSTEM_TOOLS))
    def test_every_filesystem_tool_is_named(self, name):
        # If deepagents adds a ninth, this list is where it has to be noticed.
        assert name in FILESYSTEM_TOOLS

    def test_execute_is_excluded(self):
        # Advertised to the model as "executes a shell command in an isolated
        # sandbox", on an agent whose job is reading untrusted web pages.
        assert "execute" in FILESYSTEM_TOOLS


class TestTheFilesystemMiddlewareIsReplaced:
    """Our FilesystemMiddleware takes the default one's place by name, so an
    unwanted tool is never registered rather than merely hidden."""

    def test_only_the_named_tools_exist(self):
        from deepagents.backends.state import StateBackend

        from app.agentkit.harness import filesystem

        assert [t.name for t in filesystem(StateBackend()).tools] == ["read_file"]
        kept = {t.name for t in filesystem(StateBackend(), keep=SKILL_READING_TOOLS).tools}
        assert kept == {"read_file", "ls"}

    def test_nothing_that_writes_is_ever_kept(self):
        # read_file is the floor: FilesystemMiddleware refuses to be built
        # without it. Everything that mutates is gone from both agents.
        assert not set(SKILL_READING_TOOLS) & {"write_file", "edit_file", "delete", "execute"}
        assert not set(REQUIRED_MINIMUM) & {"write_file", "edit_file", "delete", "execute"}


class TestTheBuiltAgentsAdvertiseOnlyWhatWeDeclared:
    def test_ask_sangam_has_no_subagents(self):
        from app.ask.agent import build_agent
        from app.core.config import get_settings

        tools = build_agent(get_settings(), None).nodes["tools"].bound.tools_by_name
        # It declares none, so the task tool should not exist at all. It did,
        # because a general-purpose subagent was inserted carrying db_query.
        assert "task" not in tools

    def test_ask_sangam_holds_its_seven_tools_and_the_skill_readers(self):
        from app.ask.agent import build_agent
        from app.core.config import get_settings

        tools = set(build_agent(get_settings(), None).nodes["tools"].bound.tools_by_name)
        assert tools == {
            "db_list_tables", "db_describe_table", "db_profile_column", "db_query",
            "search_graph", "compare_fit", "quick_scan_funder", "quick_scan_org", "public_research", "remember", "read_file", "ls",
        }

    def test_neither_agent_can_write_a_file_or_run_a_command(self):
        from app.ask.agent import build_agent
        from app.core.config import get_settings
        from app.ingest.agent import build_ingest_agent

        forbidden = {"write_file", "edit_file", "delete", "execute", "glob", "grep"}
        for build in (build_agent, build_ingest_agent):
            tools = set(build(get_settings(), None).nodes["tools"].bound.tools_by_name)
            assert not tools & forbidden, f"{build.__name__}: {sorted(tools & forbidden)}"

    def test_import_advertises_exactly_its_two_subagents(self):
        from app.core.config import get_settings
        from app.ingest.agent import build_ingest_agent

        tools = build_ingest_agent(get_settings(), None).nodes["tools"].bound.tools_by_name
        # Parse the advertised list rather than searching the whole string:
        # deepagents' boilerplate mentions general-purpose in a generic
        # sentence whether or not the subagent exists.
        advertised = {
            line.strip()[2:].split(":", 1)[0]
            for line in tools["task"].description.splitlines()
            if line.strip().startswith("- ") and ":" in line
        }
        assert "entity-researcher" in advertised
        assert "catalog-writer" in advertised
        assert "general-purpose" not in advertised


class TestEachTierGetsItsModel:
    """A strong model reasons, cheaper ones do subtasks (config.py). A blank tier
    inherits MODEL, so a deploy can still run everything on one model."""

    @staticmethod
    def built(build_import, **overrides):
        # The spec string of each model create_deep_agent receives.
        seen = build_import(**overrides)
        return seen["model"].name, {s["name"]: s["model"].name for s in seen["subagents"]}

    def test_each_subagent_runs_on_its_tier(self, build_import):
        main, subs = self.built(build_import, model="m:strong", research_model="m:mid", utility_model="m:cheap")
        assert main == "m:strong"
        assert subs == {"entity-researcher": "m:mid", "catalog-writer": "m:cheap", "workbook-reader": "m:cheap",
                        "vault-reader": "m:mid"}

    def test_a_tier_set_to_the_main_model_runs_on_it(self, build_import):
        _, subs = self.built(build_import, model="m:strong", research_model="m:strong", utility_model="m:strong")
        assert set(subs.values()) == {"m:strong"}

    @pytest.mark.parametrize("field", ["model", "research_model", "utility_model", "sql_audit_model"])
    def test_a_blank_model_variable_takes_its_default(self, field):
        # One meaning for blank everywhere; docker-compose forwards an unset variable as "".
        from app.core.config import Settings

        assert getattr(Settings(_env_file=None, **{field: "  "}), field) == Settings.model_fields[field].default

    @pytest.mark.parametrize("value", ["off", "OFF", " Off "])
    def test_off_disables_the_sql_audit(self, value):
        from app.core.config import Settings

        assert Settings(_env_file=None, sql_audit_model=value).sql_audit_model == ""

    @pytest.mark.parametrize(("value", "judge"), [("", "m:cheap"), ("  ", "m:cheap"), ("off", ""), (" OFF ", ""),
                                                  ("m:other", "m:other")])
    def test_the_research_judge_follows_utility_unless_set_or_off(self, value, judge):
        from app.core.config import Settings

        got = Settings(_env_file=None, utility_model="m:cheap", research_judge_model=value)
        assert got.research_judge_model == judge

    def test_a_compat_run_needs_the_research_judge_on_compat_or_off(self):
        from pydantic import ValidationError

        from app.core.config import Settings

        c = "compat:open-model"
        rest = {"model": c, "research_model": c, "utility_model": c, "sql_audit_model": "off",
                "compat_base_url": "https://llm.example/v1", "compat_api_key": "k"}
        assert Settings(_env_file=None, **rest).research_judge_model == c
        assert Settings(_env_file=None, **rest, research_judge_model="off").research_judge_model == ""
        with pytest.raises(ValidationError, match="RESEARCH_JUDGE_MODEL"):
            Settings(_env_file=None, **rest, research_judge_model="anthropic:claude-haiku-5-5")

    def test_the_defaults_are_strong_mid_cheap(self):
        from app.core.config import Settings

        s = Settings(_env_file=None)
        assert "opus" in s.model and "sonnet" in s.research_model and "haiku" in s.utility_model
        assert "haiku" in s.sql_audit_model

    def test_haiku_5_5_runs_at_low_effort(self, monkeypatch):
        """It thinks at medium by default; the utility tier's short jobs need little or none."""
        from app.agentkit import models

        monkeypatch.setattr(models, "init_chat_model", lambda name, **kw: kw)
        assert models.resolve_model("anthropic:claude-haiku-5-5")["output_config"] == {"effort": "low"}
        assert models.resolve_model("anthropic:claude-haiku-5-5-20261007")["output_config"] == {"effort": "low"}
        assert "output_config" not in models.resolve_model("anthropic:claude-opus-5-5")

    def test_compat_calls_its_own_openai_compatible_endpoint(self, monkeypatch):
        from app.agentkit import models
        from app.core.config import Settings

        monkeypatch.setattr(models, "init_chat_model", lambda name, **kw: {"name": name, **kw})
        monkeypatch.setattr(models, "get_settings", lambda: Settings(
            _env_file=None, compat_base_url="https://llm.example/v1", compat_api_key="k"))
        got = models.resolve_model("compat:open-model")
        assert got == {"name": "open-model", "model_provider": "openai", "base_url": "https://llm.example/v1",
                       "api_key": "k", "stream_usage": True}

    def test_compat_without_a_base_url_refuses_to_build(self, monkeypatch):
        from app.agentkit import models
        from app.core.config import Settings

        monkeypatch.setattr(models, "get_settings", lambda: Settings(_env_file=None))
        with pytest.raises(ValueError, match="COMPAT_BASE_URL"):
            models.resolve_model("compat:open-model")

    def test_a_compat_tier_puts_every_tier_on_compat(self):
        from pydantic import ValidationError

        from app.core.config import Settings

        c = "compat:open-model"
        url = {"compat_base_url": "https://llm.example/v1", "compat_api_key": "k"}
        judge = {"source_check_judge_model": c, "source_check_gap_model": c}
        with pytest.raises(ValidationError, match="MODEL, UTILITY_MODEL, SQL_AUDIT_MODEL"):
            Settings(_env_file=None, research_model=c, **url)
        with pytest.raises(ValidationError, match="SQL_AUDIT_MODEL"):
            Settings(_env_file=None, model=c, research_model=c, utility_model=c, **judge, **url)
        with pytest.raises(ValidationError, match="SOURCE_CHECK_JUDGE_MODEL"):
            Settings(_env_file=None, model=c, research_model=c, utility_model=c, sql_audit_model="off",
                     source_check_judge_model="anthropic:claude-haiku-5-5", **url)
        assert Settings(_env_file=None, model=c, research_model=c, utility_model=c, sql_audit_model="off",
                        **judge, **url)
        # A compat deployment from before the judge existed sets no judge, and still boots: it follows UTILITY_MODEL.
        unset = Settings(_env_file=None, model=c, research_model=c, utility_model=c, sql_audit_model="off", **url)
        assert unset.source_check_judge_model == c and unset.source_check_gap_model == c
        with pytest.raises(ValidationError, match="SOURCE_CHECK_GAP_MODEL"):
            Settings(_env_file=None, model=c, research_model=c, utility_model=c, sql_audit_model="off",
                     source_check_gap_model="anthropic:claude-haiku-5-5", **url)
        assert Settings(_env_file=None, model=c, research_model=c, utility_model=c, sql_audit_model=c,
                        **judge, **url)

    def test_a_blank_judge_follows_the_utility_tier(self):
        from app.core.config import Settings

        assert Settings(_env_file=None, source_check_judge_model="").source_check_judge_model == \
            Settings(_env_file=None).utility_model

    def test_compat_tiers_refuse_to_boot_without_their_endpoint(self):
        from pydantic import ValidationError

        from app.core.config import Settings

        c = "compat:open-model"
        for missing in ({"compat_api_key": "k"}, {"compat_base_url": "https://llm.example/v1"}):
            with pytest.raises(ValidationError, match="COMPAT_BASE_URL and COMPAT_API_KEY"):
                Settings(_env_file=None, model=c, research_model=c, utility_model=c, sql_audit_model="off",
                         source_check_judge_model=c, **missing)

    def test_the_module_level_specs_are_not_mutated(self, build_import):
        # build_ingest_agent copies each spec before adding a model, so builds cannot leak between them.
        from app.ingest.agent import CATALOG_WRITER, ENTITY_RESEARCHER, VAULT_READER, WORKBOOK_READER

        self.built(build_import, model="m:strong", research_model="m:mid", utility_model="m:cheap")
        assert all("model" not in spec for spec in (CATALOG_WRITER, ENTITY_RESEARCHER, WORKBOOK_READER, VAULT_READER))


class TestTheSkillIsFoundAndIsProgressive:
    """A skill the model cannot reach is dead weight in the prompt; a skill it
    loads on every turn is the prompt with extra steps."""

    def test_the_skills_directory_ships_inside_the_package(self):
        from app.ingest.agent import SKILLS_DIR

        # Inside app/, so it rides the ./backend/app mount and the image's
        # `COPY app/ app/`. Outside it, a skill would exist on neither.
        assert SKILLS_DIR.is_dir()
        assert "app/ingest/skills" in SKILLS_DIR.as_posix()

    def test_every_skill_is_one_directory_deep_with_matching_frontmatter(self):
        import yaml

        from app.ingest.agent import SKILLS_DIR

        # Discovery is exactly one level: ls the source, then look for
        # <dir>/SKILL.md. A nested one is never found, and neither is a
        # SKILL.md at the root.
        found = [*SKILLS_DIR.glob("*/SKILL.md"), *SKILLS_DIR.glob("research/*/SKILL.md")]
        assert found, "no skills discovered where the middleware will look"
        for path in found:
            head = path.read_text(encoding="utf-8").split("---")[1]
            meta = yaml.safe_load(head)
            assert meta["name"] == path.parent.name, (
                f"{path}: name {meta['name']!r} must equal its directory"
            )
            assert len(meta["description"]) <= 1024, "truncated in the prompt above 1024"
            # The description is all the model sees before deciding to load,
            # so it says WHEN to use the skill, not what it is.
            assert "use when" in meta["description"].lower()

    def test_the_route_round_trips(self):
        from app.ingest.agent import SKILLS_ROUTE, _backend

        # ls strips the prefix, the routed backend lists its own root, and the
        # composite prepends it back — so the path printed in the prompt is
        # the path the model's read_file resolves.
        backend = _backend()
        listed = backend.ls(SKILLS_ROUTE)
        assert listed.error is None
        paths = [e["path"] for e in (listed.entries or [])]
        assert paths and all(p.startswith(SKILLS_ROUTE) for p in paths)

        target = f"{paths[0].rstrip('/')}/SKILL.md"
        downloaded = backend.download_files([target])[0]
        assert downloaded.error is None
        content = downloaded.content or b""
        text = content if isinstance(content, str) else content.decode("utf-8")
        assert "name:" in text

    def test_only_the_researcher_declares_skills_and_only_the_pull_ones(self):
        """The pull skills are the researcher's contract; an isolated subagent inherits none, so it declares them."""
        from app.ingest.agent import (
            CATALOG_WRITER,
            ENTITY_RESEARCHER,
            RESEARCH_SKILLS_ROUTE,
            VAULT_READER,
            WORKBOOK_READER,
        )

        assert ENTITY_RESEARCHER["skills"] == [RESEARCH_SKILLS_ROUTE]
        for spec in (CATALOG_WRITER, WORKBOOK_READER, VAULT_READER):
            assert "skills" not in spec, spec["name"]

    def test_every_skill_is_advertised_to_the_supervisor(self):
        """Pinned as a literal set, not a count, because the hazard is a skill
        that overlaps another's trigger: the model picks between them on the
        description alone. Two per stage of the run, split by entity kind
        where the kinds genuinely differ — an NGO brief is not a funder scan
        with fewer rows; it opens on 12A, 80G and CSR-1, which no funder table
        holds — plus the three that are the same job either way.
        """
        from app.ingest.agent import SKILLS_DIR

        names = {d.name for d in SKILLS_DIR.iterdir() if (d / "SKILL.md").exists()}
        # What to pull, per kind, is the researcher's: one level down, so the supervisor's listing skips it.
        pulled = {d.name for d in (SKILLS_DIR / "research").iterdir() if (d / "SKILL.md").exists()}
        assert pulled == {"funder-intake-research", "ngo-credential-research"}
        assert names == {
            # the record for one organisation, either kind
            "entity-record",
            # onto the catalog, and back out again
            "catalog-mapping",
            "catalog-write-report",
            # the comparison across several, per kind
            "funder-scan-for-fundraisers",
            "ngo-brief-for-funders",
        }


def _subagent_graphs(graph) -> dict:
    """Each subagent's own compiled graph, by name."""
    # deepagents 0.7.16 keeps compiled subagents only in the task tool's
    # closure; an upgrade that moves them must fail here, not pass silently.
    task = graph.nodes["tools"].bound.tools_by_name["task"]
    found: dict = {}
    for cell in (task.func or task.coroutine).__closure__ or ():
        value = cell.cell_contents
        if not isinstance(value, dict):
            continue
        for name, sub in value.items():
            if "tools" in getattr(sub, "nodes", {}):
                found[name] = sub
    assert found, "no compiled subagent graphs found — deepagents moved them"
    return found


def _subagent_tools(graph) -> dict[str, set[str]]:
    """What each subagent's own graph runs — which is not what its spec declares."""
    return {name: set(sub.nodes["tools"].bound.tools_by_name) for name, sub in _subagent_graphs(graph).items()}


@pytest.fixture(scope="module")
def subagents() -> dict[str, set[str]]:
    from app.core.config import get_settings
    from app.ingest.agent import build_ingest_agent

    return _subagent_tools(build_ingest_agent(get_settings(), None))


class TestASubagentRunsOnlyTheToolsItsSpecDeclares:
    """The parent's restricted filesystem does not reach an isolated subagent.

    deepagents builds it a stack of its own with an unrestricted
    FilesystemMiddleware, so both subagents ran write_file, edit_file and
    delete against the backend whose /skills/ route is real disk.
    """

    def test_both_subagents_are_compiled_and_found(self, subagents):
        assert set(subagents) == {"entity-researcher", "catalog-writer", "workbook-reader", "vault-reader"}

    def test_neither_subagent_can_write_a_file_or_run_a_command(self, subagents):
        forbidden = {"write_file", "edit_file", "delete", "execute", "glob", "grep"}
        for name, tools in subagents.items():
            assert not tools & forbidden, f"{name}: {sorted(tools & forbidden)}"

    def test_the_vault_reader_cannot_reach_the_web(self, subagents):
        # Private text never shares a context with a web tool: the leak rule of docs/features/2026-10-10-*.
        assert subagents["vault-reader"] == {
            "list_vault_documents", "read_vault_document", "research_goals", "save_vault_findings", "read_file",
        }

    def test_the_researcher_gets_its_own_and_nothing_of_the_filesystem(self, subagents):
        assert subagents["entity-researcher"] == {
            "research_goals", "funder_dossier", "list_library_documents", "read_library_document",
            "read_source_rows", "search_public_sources", "read_page", "fetch_document", "read_document_pages",
            "record_findings", "save_research",
            "read_file",
        }
        # Staff rows last: once the run has asked for read_source_rows, the compiled node refuses read_page.
        from langchain_core.messages import AIMessage, ToolMessage
        from langgraph.prebuilt.tool_node import ToolCallRequest

        from app.core.config import get_settings
        from app.ingest.agent import build_ingest_agent
        from app.ingest.middleware import STAFF_LOCK_REPLY

        task = build_ingest_agent(get_settings(), None).nodes["tools"].bound.tools_by_name["task"]
        graphs = next(c.cell_contents for c in (task.func or task.coroutine).__closure__
                      if isinstance(c.cell_contents, dict) and "entity-researcher" in c.cell_contents)
        node = graphs["entity-researcher"].nodes["tools"].bound
        staff = [AIMessage("", tool_calls=[{"name": "read_source_rows", "args": {"name": "x"}, "id": "1"}]),
                 ToolMessage("rows", tool_call_id="1", name="read_source_rows")]
        call = {"name": "read_page", "args": {"url": "https://example.org"}, "id": "2", "type": "tool_call"}
        request = ToolCallRequest(tool_call=call, tool=node.tools_by_name["read_page"],
                                  state={"messages": staff}, runtime=None)
        from app.ingest.reading import run_sources

        # With no sources chosen nothing is read; with the web chosen, staff rows still close it.
        assert node._wrap_tool_call(request, lambda r: None).content.startswith("REFUSED: no sources")
        token = run_sources.CURRENT.set(run_sources.Sources(web=True, staff_docs=frozenset({1})))
        try:
            assert node._wrap_tool_call(request, lambda r: None).content == STAFF_LOCK_REPLY
        finally:
            run_sources.CURRENT.reset(token)

    def test_the_writer_gets_the_floor_and_not_the_skill_reader(self, subagents):
        assert subagents["catalog-writer"] == {"promote_research", "funder_dossier", "read_file"}

    def test_neither_gets_ls_because_neither_loads_a_skill(self, subagents):
        # read_file is left on both only because FilesystemMiddleware refuses
        # to be constructed without it. `ls` is how a skill is discovered, and
        # skills are the supervisor's — so on a subagent it is dead weight
        # pointing at the one backend route that is real disk.
        for name, tools in subagents.items():
            assert "ls" not in tools, name


class TestOnlyTheWriterIsCheckpointed:
    """A subagent's every step was saved in full, 97% of checkpoint bytes; what it found is in its own rows."""

    def test_the_researcher_and_readers_write_no_checkpoint_and_the_writer_resumes(self):
        from app.core.config import get_settings
        from app.ingest.agent import build_ingest_agent

        graphs = _subagent_graphs(build_ingest_agent(get_settings(), None))
        assert {n for n, g in graphs.items() if g.checkpointer is False} == {
            "entity-researcher", "workbook-reader", "vault-reader",
        }
        # The approval card is an interrupt inside the writer, and resuming one needs the parent's checkpointer.
        assert graphs["catalog-writer"].checkpointer is None

    def test_every_subagent_keeps_the_same_step_limit(self):
        from app.core.config import get_settings
        from app.ingest.agent import build_ingest_agent

        graphs = _subagent_graphs(build_ingest_agent(get_settings(), None))
        # The run's 200 would stop a researcher at ~66 model turns; its limits are its call and page caps.
        assert {g.config["recursion_limit"] for g in graphs.values()} == {graphs["catalog-writer"].config["recursion_limit"]}


class TestASubagentLeavesNoFiles:
    """A researcher's evicted pages merged into Scout's state, saved at every later step and handed to the next."""

    def test_every_subagent_drops_its_files_on_exit(self):
        from app.core.config import get_settings
        from app.ingest.agent import build_ingest_agent

        graphs = _subagent_graphs(build_ingest_agent(get_settings(), None))
        drops = {n for n, g in graphs.items() if "DropFilesOnExit.after_agent" in g.nodes}
        assert drops == set(graphs)

    def test_the_judge_scores_and_never_sends_the_researcher_back(self):
        from app.core.config import get_settings
        from app.ingest.agent import build_ingest_agent

        settings = get_settings().model_copy(update={"langfuse_public_key": "pk", "langfuse_secret_key": "sk"})
        researcher = _subagent_graphs(build_ingest_agent(settings, None))["entity-researcher"]
        edges = {(e.source, e.target) for e in researcher.get_graph().edges}
        # Quality is a Langfuse score, not a gate: the judge's only way out is onward.
        assert {t for s, t in edges if s == "ResearchJudge.after_agent"} == {"DropFilesOnExit.after_agent"}

    async def test_through_an_unsaved_subagent_the_parent_keeps_its_own_and_gets_none(self):
        from deepagents import create_deep_agent
        from deepagents.backends.state import StateBackend
        from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
        from langchain_core.messages import AIMessage, ToolMessage

        from app.agentkit.harness import filesystem
        from app.ingest.agent import _unsaved
        from app.ingest.middleware import DropFilesOnExit

        def file(text):
            return {"content": [text], "created_at": "2026-11-17", "modified_at": "2026-11-17"}

        @tool
        def evicted(tool_call_id: Annotated[str, InjectedToolCallId]) -> Command:
            """Leaves a file in state, as an eviction would."""
            return Command(update={"files": {"/large_tool_results/page": file("annual report")},
                                   "messages": [ToolMessage("ok", tool_call_id=tool_call_id)]})

        class Fake(GenericFakeChatModel):
            def bind_tools(self, tools, **kw):
                return self

        def says(*msgs):
            return Fake(messages=iter(msgs))

        backend = StateBackend()
        researcher = _unsaved({
            "name": "entity-researcher", "description": "r", "system_prompt": "r", "tools": [evicted],
            "response_format": None,
            "middleware": [filesystem(backend, evict=False), DropFilesOnExit()],
            "model": says(AIMessage("", tool_calls=[{"name": "evicted", "args": {}, "id": "e"}]), AIMessage("done")),
        }, backend)
        task = {"name": "task", "args": {"description": "go", "subagent_type": "entity-researcher"}, "id": "t"}
        parent = create_deep_agent(model=says(AIMessage("", tool_calls=[task]), AIMessage("fin")),
                                   tools=[], subagents=[researcher], backend=backend)
        out = await parent.ainvoke({"messages": [{"role": "user", "content": "go"}],
                                    "files": {"/conversation_history/scout": file("Scout's own")}})
        assert sorted(out["files"]) == ["/conversation_history/scout"]
