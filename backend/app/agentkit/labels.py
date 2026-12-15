"""What a person reads while a tool runs: each tool's label, written beside the tool.

`make tool-labels` writes them to frontend/lib/toolLabels.json; a test keeps that file fresh.
"""

import importlib
import inspect
import json
import pkgutil
from collections.abc import Iterable

from langchain_core.tools import BaseTool

PACKAGES = ("app.ask.tools", "app.ingest.tools", "app.proposals.tools")

# Tools the libraries add, which we cannot label at their definition. None hides the step.
NOT_OURS: dict[str, dict | None] = {
    "read_file": {"label": "Looking up how to do this", "detail": None},
    "ls": None,
    "write_todos": {"label": "Planning", "detail": None},
    "task": {"label": "Researching one organisation", "detail": None},
    "web_search": {"label": "Searching the web", "detail": "{query}"},
    "web_fetch": {"label": "Reading", "detail": "{url|host}"},
}


def label(t: BaseTool, text: str, detail: str | None = None) -> BaseTool:
    """Detail fills `{arg}` (or `{arg|host}`, `{arg|count}`, `{arg|file}`) from the call; a missing one drops its part."""
    t.metadata = {**(t.metadata or {}), "label": text, "detail": detail}
    return t


def package_tools() -> list[BaseTool]:
    seen: dict[str, BaseTool] = {}
    for pkg_name in PACKAGES:
        pkg = importlib.import_module(pkg_name)
        for info in pkgutil.iter_modules(pkg.__path__):
            module = importlib.import_module(f"{pkg_name}.{info.name}")
            for _, obj in inspect.getmembers(module, lambda o: isinstance(o, BaseTool)):
                seen.setdefault(obj.name, obj)
    return list(seen.values())


def tool_labels(extra: Iterable[BaseTool] = ()) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for t in [*package_tools(), *extra]:
        meta = t.metadata or {}
        if not meta.get("label"):
            raise ValueError(f"{t.name} has no label")
        out[t.name] = {"label": meta["label"], "detail": meta.get("detail")}
    for name, value in NOT_OURS.items():
        out[name] = value if value is not None else {"hidden": True}
    return out


def main() -> None:
    print(json.dumps(tool_labels(), indent=2, sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()
