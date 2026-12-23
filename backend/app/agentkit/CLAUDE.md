# What every agent shares

Model tiers, the harness and the common middleware. Rules and decisions: `docs/ARCHITECTURE.md` §3, §4, §10.

**`deepagents` is LangGraph, not an alternative to it.** `create_deep_agent()` is a preset
middleware stack over `langchain.agents.create_agent` and returns a compiled LangGraph
graph — which is exactly what `AsyncPostgresSaver` checkpointing and the AG-UI agent
require. Dropping `deepagents` would not drop LangGraph.

`app/agentkit/harness.py` is what holds each agent to the tools it declares.
`create_deep_agent` adds eight filesystem tools of its own — including `write_file`, `delete`
and `execute` — and, whenever any subagent is declared, a `general-purpose` subagent carrying
**the main agent's entire tool list** under deepagents' generic prompt. Ask Sangam was running
fifteen tools; Sangam Import twenty-one, with a subagent that could call `run_import_now` and
`promote_research` under none of its instructions. `app/agentkit/harness.py` removes both, by
two different mechanisms, and the difference matters: a `HarnessProfile` is registered per
**provider**, so it is global to every agent sharing a model — right for the subagent, wrong for
tools, since both supervisors need `ls` to find a skill and no subagent may hold it. So
`install()` disables the subagent globally, and `filesystem(backend, keep=...)` replaces the
preset's `FilesystemMiddleware` **per agent**. Ask Sangam ends at its nine tools and the two web tools, plus
`read_file` and `ls`; a subagent keeps only `read_file`, which `FilesystemMiddleware` refuses to
be built without. Nothing that writes survives on any of them; `remember` writes one row, and only once the person approves. A third deep agent, the news verifier
(`app/ingest/news/verify.py`, `RESEARCH_MODEL`), runs inside a news pull with `read_page`,
`search_public_sources` and that `read_file` floor; it is off until `NEWS_VERIFY_MAX` is above 0.

**A subagent inherits none of that and must say so itself.** `create_deep_agent` builds an
isolated subagent's middleware from scratch with an *unrestricted* `FilesystemMiddleware`, and
folds the parent's in only for `mode="fork"`. So `entity-researcher` and `catalog-writer` each
carry their own `middleware=[filesystem(backend, keep=...)]` in `app/ingest/agent.py` — without
it they run all eight tools, and `write_file`/`edit_file`/`delete` reach real disk through the
`/skills/` route. A test that reads only `build(...).nodes["tools"]` cannot see this: it is the
parent's tool node. `TestASubagentRunsOnlyTheToolsItsSpecDeclares` walks the compiled subagent
graphs instead.

Tests pin all of it, because the next library upgrade is free to add more.

The tiers these agents run on are in `app/core/CLAUDE.md`.
