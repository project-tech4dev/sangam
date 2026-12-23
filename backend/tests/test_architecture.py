"""Code-boundary rules from backend/CLAUDE.md, checked over the source with ast so they cannot drift into prose."""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
APP = BACKEND / "app"
# Code outside app/ that may be the only caller of an app/ name. Tests are not callers.
CALLERS = [APP, REPO / "seed", REPO / "scripts"]

# R1: the modules that build an agent, and so may import its tools.
BUILDERS = {"app/ask/agent.py", "app/ingest/agent.py", "app/proposals/agent.py", "app/ingest/news/verify.py"}
# Ask's SQL engine and the catalog every agent reads live under ask/tools/sql/ but are not tools.
NOT_TOOLS = "app.ask.tools.sql"

# R3: the three agents, and what one may import from another. Shared code lives in agentkit/ and core/.
AGENTS = ("ask", "ingest", "proposals")
SHARED_ACROSS_AGENTS = (
    "app.ask.tools.sql.catalog",  # the SQL catalog: Ask's allowlist, which Import also reads
    # Pitch reads with Import's brief, places, reading rules (reading/), source guards and reading tools.
    "app.ingest.brief", "app.ingest.geography", "app.ingest.reading.", "app.ingest.research.source_guards",
    "app.ingest.tools.research_tools", "app.ingest.tools.library_tools",
    "app.ingest.middleware.RunSources",
)

# R4: a file the size cap does not apply to, because it is one entry per table or concept.
LONG_BY_DESIGN = {
    "app/ask/tools/sql/catalog.py",  # the SQL catalog: one entry per table
    "app/ingest/research/finding_types.py",  # one finding model per concept, and FINDING_MODELS joining them
}
MAX_LINES = 800

# R7: the matcher's word-level pieces; anywhere else calls same_name, name_key, by_name/pick or resolve_*.
MATCHER = "app/ingest/catalog/matcher.py"
MATCHER_PIECES = {"name_words", "variants", "non_latin", "core", "core_similarity", "name_score", "word_weights"}

# R2: where an import inside a function is the point, to keep a cold start or a cron job light.
COLD_START = ("app/api/routes/", "app/core/lifespan.py", "app/db/migrate.py", "app/integrations/", "app/ingest/news/",
              "app/ingest/calls/")
# The circular imports left. A later PR may shrink this set, never grow it.
CYCLES = {
    ("app/proposals/tools/reading_tools.py", "app.proposals.readers"),  # the subagent built from this module's tools
}


def _rel(path: Path) -> str:
    return str(path.relative_to(BACKEND))


def _imports(tree: ast.AST) -> list[tuple[ast.AST, str]]:
    """Each app import as (node, target), a `from pkg import mod` resolving to `pkg.mod`."""
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [(node, a.name) for a in node.names if a.name.startswith("app.")]
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("app"):
            out += [(node, f"{node.module}.{a.name}") for a in node.names]
    return out


def _inside_functions(tree: ast.AST) -> set[int]:
    return {id(n) for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
            for n in ast.walk(f) if isinstance(n, (ast.Import, ast.ImportFrom))}


def _module_of(target: str) -> str:
    """`app.ingest.reading.vault.read` -> `app.ingest.reading.vault`, the longest prefix that is a module or package."""
    parts = target.split(".")
    for end in range(len(parts), 1, -1):
        base = BACKEND.joinpath(*parts[:end])
        if base.with_suffix(".py").exists() or (base / "__init__.py").exists():
            return ".".join(parts[:end])
    return target


def test_r1_only_a_builder_imports_from_tools():
    wrong = sorted(
        f"{_rel(path)}:{node.lineno} {target}"
        for path in APP.rglob("*.py")
        if "/tools/" not in _rel(path) and _rel(path) not in BUILDERS
        for node, target in _imports(ast.parse(path.read_text()))
        if ".tools." in f"{target}." and not target.startswith(NOT_TOOLS)
    )
    assert not wrong, "only an agent's builder imports from tools/ (R1); move the helper out:\n" + "\n".join(wrong)


def test_r3_an_agent_imports_another_only_through_its_public_pieces():
    wrong = []
    for path in APP.rglob("*.py"):
        home = _rel(path).split("/")[1]
        if home not in AGENTS:
            continue
        wrong += [f"{_rel(path)}:{node.lineno} {target}" for node, target in _imports(ast.parse(path.read_text()))
                  if target.split(".")[1] in AGENTS and target.split(".")[1] != home
                  and not target.startswith(SHARED_ACROSS_AGENTS)]
    assert not wrong, "move shared code to agentkit/ or core/ (R3):\n" + "\n".join(sorted(wrong))


def test_r3_a_cold_start_does_not_load_the_agent_stack():
    probe = "import sys, app.main; print(sorted(m for m in ('deepagents', 'langchain') if m in sys.modules))"
    out = subprocess.run([sys.executable, "-c", probe], cwd=BACKEND, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]", "app.main imported the agent stack; import it inside the route that needs it"


def test_r4_no_file_is_over_the_cap():
    long = sorted(f"{_rel(p)}: {n} lines" for p in APP.rglob("*.py")
                  if (n := len(p.read_text().splitlines())) > MAX_LINES and _rel(p) not in LONG_BY_DESIGN)
    assert not long, f"split at a line the file already draws (R4, {MAX_LINES} lines):\n" + "\n".join(long)


def test_r2_an_import_inside_a_function_has_a_reason():
    wrong = []
    for path in APP.rglob("*.py"):
        if _rel(path).startswith(COLD_START):
            continue
        tree = ast.parse(path.read_text())
        inner = _inside_functions(tree)
        wrong += [f"{_rel(path)}:{node.lineno} {_module_of(target)}" for node, target in _imports(tree)
                  if id(node) in inner and (_rel(path), _module_of(target)) not in CYCLES]
    assert not wrong, "move these imports to the top of the module (R2); a cycle is fixed, not hidden:\n" + \
        "\n".join(sorted(wrong))


def test_r2_every_listed_cycle_is_still_there():
    found = set()
    for rel, _ in CYCLES:
        tree = ast.parse((BACKEND / rel).read_text())
        inner = _inside_functions(tree)
        found |= {(rel, _module_of(t)) for node, t in _imports(tree) if id(node) in inner}
    assert CYCLES <= found, f"no longer lazy, so take it off CYCLES: {sorted(CYCLES - found)}"


def _top_level_names(path: Path) -> list[tuple[str, int]]:
    """Functions and classes defined at module level; a decorated one is registered by its decorator."""
    names = []
    for node in ast.parse(path.read_text()).body:
        defines = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        if defines and not node.decorator_list and node.name != "main" and not node.name.startswith("__"):
            names.append((node.name, node.lineno))
    return names


def test_r7_names_are_compared_only_in_the_matcher():
    wrong = sorted(
        f"{_rel(path)}:{node.lineno} {target}"
        for path in APP.rglob("*.py") if _rel(path) != MATCHER
        for node, target in _imports(ast.parse(path.read_text()))
        if target.rsplit(".", 1) == ["app.ingest.catalog.matcher", target.rsplit(".", 1)[1]]
        and target.rsplit(".", 1)[1] in MATCHER_PIECES
    )
    wrong += sorted(
        f"{_rel(path)}:{node.lineno} matcher.{node.attr}"
        for path in APP.rglob("*.py") if _rel(path) != MATCHER
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
        and node.value.id == "matcher" and node.attr in MATCHER_PIECES
    )
    assert not wrong, "compare names through the matcher's entry points (R7):\n" + "\n".join(wrong)


def test_r6_every_top_level_name_has_a_caller():
    # By name across files, so a dead copy that shares a live one's name (`_money` x3) is not caught.
    text = "\n".join(p.read_text() for root in CALLERS for p in root.rglob("*.py"))
    counts: dict[str, int] = {}
    for word in re.findall(r"\b\w+\b", text):
        counts[word] = counts.get(word, 0) + 1
    dead = sorted(
        f"{path.relative_to(BACKEND)}:{line} {name}"
        for path in APP.rglob("*.py")
        for name, line in _top_level_names(path)
        if counts.get(name, 0) < 2
    )
    assert not dead, "defined but never used outside tests (R6 in backend/CLAUDE.md); delete it:\n" + "\n".join(dead)
