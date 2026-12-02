"""Themes for funder_activity lines that have none, and the funder tags they imply, chosen by a model."""

from __future__ import annotations

import asyncio
import collections
import json
import logging
from typing import Any

from pydantic import BaseModel

from app.agentkit.models import resolve_model
from app.core.config import get_settings
from app.ingest.catalog import undo

log = logging.getLogger(__name__)

TAGGER = "activity-classifier"
# Written on a line the model could not place, so the next run does not pay to ask again.
NO_FIT = "activity classifier: no fit"
CHUNK = 50
PARALLEL = 8

TAXONOMY = """
SELECT t.id, t.kind, t.code, t.label, p.code AS parent, t.domain FROM tags t LEFT JOIN tags p ON p.id = t.parent_id
 WHERE t.kind IN ('domain', 'theme', 'sub_theme', 'population') AND t.status <> 'deprecated'
 ORDER BY t.sort_order NULLS LAST, t.id
"""
LINES = """
SELECT a.id, a.funder_id, a.kind, CASE WHEN d.status <> 'deprecated' THEN d.code END AS domain, left(a.project_name, 300) AS project, a.partner_name AS partner
  FROM funder_activity a LEFT JOIN tags d ON d.id = a.domain_tag_id
 WHERE a.theme_tag_id IS NULL AND NOT coalesce(a.classification_confirmed, false)
   AND coalesce(a.project_name, a.partner_name) IS NOT NULL
   AND coalesce(a.classification_note, '') NOT LIKE %(no_fit)s
   AND (%(funder)s::bigint IS NULL OR a.funder_id = %(funder)s)
 ORDER BY a.id
"""
SET_THEME = """
UPDATE funder_activity SET theme_tag_id = %(theme)s, domain_tag_id = coalesce(domain_tag_id, %(domain)s),
       classified_by = coalesce(classified_by, CASE WHEN project_name IS NULL THEN 'partner' ELSE 'project_name' END),
       classification_note = concat_ws('; ', classification_note, %(note)s::text)
 WHERE id = %(id)s AND theme_tag_id IS NULL
"""
SET_NO_FIT = "UPDATE funder_activity SET classification_note = concat_ws('; ', classification_note, %(note)s::text) WHERE id = %(id)s"
TAG = f"""
INSERT INTO funder_tags (funder_id, tag_id, role, is_inferred, tagged_by, note)
VALUES (%s, %s, 'secondary', true, '{TAGGER}', %s) ON CONFLICT (funder_id, tag_id) DO NOTHING
"""


class Line(BaseModel):
    id: int
    code: str
    populations: list[str] = []


class Lines(BaseModel):
    results: list[Line]


class Taxonomy:
    """The tags the model may answer with, read from the database so it cannot drift from what resolves."""

    def __init__(self, rows: list[dict[str, Any]]):
        self.ids = {(r["kind"], r["code"]): r["id"] for r in rows}
        self.themes = {r["code"]: r for r in rows if r["kind"] in ("theme", "sub_theme")
                       and ("domain", r["domain"]) in self.ids}
        self.populations = {r["code"]: r["id"] for r in rows if r["kind"] == "population"}
        tree = []
        for d in (r for r in rows if r["kind"] == "domain"):
            tree.append(f"{d['code']} — {d['label']}")
            for t in (r for r in rows if r["kind"] == "theme" and r["parent"] == d["code"]):
                tree.append(f"  {t['code']} — {t['label']}")
                tree += [f"    {s['code']} — {s['label']}" for s in rows if s["kind"] == "sub_theme"
                         and s["parent"] == t["code"]]
        pops = "\n".join(f"{r['code']} — {r['label']}" for r in rows if r["kind"] == "population")
        self.prompt = PROMPT.replace("{TREE}", "\n".join(tree)).replace("{POPS}", pops)

    def mismatch(self, line: dict[str, Any], answer: Line | None) -> bool:
        """A real theme from a domain other than the line's inferred one, which may itself be misfiled."""
        t = self.themes.get(answer.code) if answer else None
        return bool(t and line["domain"] and t["domain"] != line["domain"])

    def verdict(self, line: dict[str, Any], answer: Line | None) -> tuple[int, int, list[int]] | None:
        """(theme tag, domain tag, population tags), or None when there is no fit or it is outside the line's domain."""
        t = self.themes.get(answer.code) if answer else None
        if t is None or self.mismatch(line, answer):
            return None
        pops = [self.populations[p] for p in dict.fromkeys(answer.populations) if p in self.populations]
        return t["id"], self.ids[("domain", t["domain"])], pops


PROMPT = """You classify lines from Indian CSR reports and funder grant lists into a fixed taxonomy.

Taxonomy (domain > theme > sub-theme):
{TREE}

Populations:
{POPS}

For each line, return:
- code: the most specific sub-theme that clearly fits; a theme if no sub-theme fits; or "unclear".
- populations: only populations the line itself names or plainly implies (e.g. "orphans" -> children-in-need-of-care).
  Usually none.

Say "unclear" when the line is only an organisation's name, an annexure or line reference, admin cost, a corpus
transfer, a PM CARES or similar fund contribution, a religious event, or so generic ("Community Development",
"Social Inclusion") that you would be guessing. Use the partner's name only when it makes the purpose obvious
(e.g. "Sankara Eye Foundation" with "surgeries of needy patients"). When a domain is given and is plausible,
pick a code inside it. If no sub-theme genuinely fits, answer with the theme; never force the nearest sub-theme.
Never invent a code. Return one result for every line, by its id."""


async def _ask(model: Any, tax: Taxonomy, chunk: list[dict[str, Any]], gate: asyncio.Semaphore) -> dict[int, Line]:
    payload = [{k: v for k, v in line.items() if k != "funder_id" and v} for line in chunk]
    async with gate:
        try:
            reply = await model.ainvoke([("system", tax.prompt), ("user", json.dumps(payload, ensure_ascii=False))])
        except Exception as exc:  # noqa: BLE001 - one failed chunk stays unthemed and is asked again next run
            log.warning("a chunk of %d lines failed: %s", len(chunk), type(exc).__name__)
            return {}
    return {a.id: a for a in reply.results}


async def _save(pool: Any, tax: Taxonomy, chunk: list[dict[str, Any]], answers: dict[int, Line], note: str,
                stats: collections.Counter, apply: bool) -> None:
    themed, tags = [], collections.defaultdict(list)
    for line in chunk:
        if line["id"] not in answers:
            stats["not answered"] += 1
            continue
        if tax.mismatch(line, answers[line["id"]]):  # not "no fit": stays open to be asked again
            stats["domain mismatch"] += 1
            continue
        v = tax.verdict(line, answers[line["id"]])
        if v is None:
            stats["no fit"] += 1
            themed.append((SET_NO_FIT, {"id": line["id"], "note": NO_FIT}))
            continue
        theme, domain, pops = v
        stats["themed"] += 1
        themed.append((SET_THEME, {"id": line["id"], "theme": theme, "domain": domain, "note": note}))
        for tag in (theme, *pops):
            tags[(line["funder_id"], tag)].append(line["id"])
    if not apply:
        return
    if not themed:
        return
    async with pool.connection() as conn, conn.transaction():
        promotion = await undo.start(conn, None, "csr-funder-data themes", None)  # logged, so it can be undone
        for sql, params in themed:
            await conn.execute(sql, params)
        for (funder, tag), ids in sorted(tags.items()):
            await conn.execute(TAG, (funder, tag, f"from {len(ids)} activity line(s), e.g. [activity:{min(ids)}]"))
        await undo.finish(conn, promotion)


async def run(pool: Any, *, funder: int | None, apply: bool, today: str) -> dict[str, Any]:
    async with pool.connection() as conn:
        tax = Taxonomy(await (await conn.execute(TAXONOMY)).fetchall())
        lines = await (await conn.execute(LINES, {"funder": funder, "no_fit": f"%{NO_FIT}%"})).fetchall()
    if not apply and funder is None:  # a whole-catalog dry run would pay for answers it throws away
        return {"lines": len(lines), "model": "not asked; a dry run asks only with --funder"}
    model = resolve_model(get_settings().research_model).with_structured_output(Lines, method="json_schema")
    gate, stats = asyncio.Semaphore(PARALLEL), collections.Counter({"lines": len(lines)})
    note = f"activity classifier {today}"

    async def one(i: int) -> None:
        chunk = lines[i:i + CHUNK]
        try:
            await _save(pool, tax, chunk, await _ask(model, tax, chunk, gate), note, stats, apply)
        except Exception as exc:  # noqa: BLE001 - its lines stay unthemed and are asked again next run
            stats["chunk failed"] += 1
            log.warning("saving lines %d-%d failed: %s", i, i + len(chunk), type(exc).__name__)
            return
        log.info("%d of %d lines done", min(i + CHUNK, len(lines)), len(lines))

    await asyncio.gather(*(one(i) for i in range(0, len(lines), CHUNK)))
    return dict(stats)
