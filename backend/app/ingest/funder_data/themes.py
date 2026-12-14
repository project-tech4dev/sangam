"""Themes for funder_activity lines that have none, and the funder tags they imply, chosen by a model.

India's lines only: a funder's tags say what it funds in India, and a grant abroad is not asked about."""

from __future__ import annotations

import asyncio
import collections
import json
import logging
import re
from collections.abc import Collection
from typing import Any

from pydantic import BaseModel

from app.agentkit.models import resolve_model
from app.core.config import get_settings
from app.ingest.catalog import undo
from app.ingest.catalog.writer import ACTIVITY_TAGGER, EXTRACTOR_TAGGER, FILED_SECTOR_TAGGER
from app.matching.rules import CATCH_ALL_DOMAIN
from app.repositories import matching
from app.repositories.matching import COMPLETE_SOURCES, FILED_SOURCES, INDIA_GRANTS, counted_line

log = logging.getLogger(__name__)

TAGGER = ACTIVITY_TAGGER
CATCH_ALL = CATCH_ALL_DOMAIN.removeprefix("domain-")  # "others" places nothing, so it is no answer


def _sql_list(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


# Written on a line the model could not place, so the next run does not pay to ask again.
NO_FIT = "activity classifier: no fit"
# A line first asked without its filed sector is asked once more with it.
NO_FIT_SECTOR = "activity classifier: no fit, given its sector"
# A line that names only its broad area (education, health) keeps that domain and is not asked again.
DOMAIN_ONLY = "activity classifier: domain only"
# A no-fit line a REASK run asked again and still could not place, so the next REASK skips it.
REASKED = "activity classifier: re-asked"
OVER_FILED = "activity classifier: domain over the filed sector's"
CHUNK = 50
PARALLEL = 8

TAXONOMY = """
SELECT t.id, t.kind, t.code, t.label, p.code AS parent, t.domain FROM tags t LEFT JOIN tags p ON p.id = t.parent_id
 WHERE t.kind IN ('domain', 'theme', 'sub_theme', 'population') AND t.status <> 'deprecated'
 ORDER BY t.sort_order NULLS LAST, t.id
"""
# The sector a line was filed under: its Schedule VII clause, or the DAC sector an IATI activity names.
# The catch-all domain places nothing, so a line holding it reads, and is saved, as having none.
LINES = f"""
SELECT * FROM (
  SELECT a.id, a.funder_id, a.kind, CASE WHEN d.status <> 'deprecated' AND d.slug <> '{CATCH_ALL_DOMAIN}' THEN d.code END AS domain,
         left(a.project_name, 300) AS project, a.partner_name AS partner,
         nullif(btrim(coalesce(s.label, substring(a.notes from 'Sector: (.*?) \\(DAC'))), '') AS sector,
         a.classification_note AS note, a.classified_by
    FROM funder_activity a LEFT JOIN tags d ON d.id = a.domain_tag_id
    LEFT JOIN tags s ON s.id = a.csr_sector_id AND s.status <> 'deprecated'
   WHERE a.theme_tag_id IS NULL AND NOT coalesce(a.classification_confirmed, false)
     AND coalesce(a.project_name, a.partner_name) IS NOT NULL
     AND (a.recipient_country IS NULL OR a.recipient_country = 'IN')
     AND (%(funder)s::bigint IS NULL OR a.funder_id = %(funder)s)
) x WHERE coalesce(note, '') NOT LIKE %(domain_only)s
   AND (coalesce(note, '') NOT LIKE %(no_fit)s OR (sector IS NOT NULL AND note NOT LIKE %(no_fit_sector)s)
        OR (%(reask)s AND (domain IS NULL OR classified_by = 'filed_sector') AND note NOT LIKE %(reasked)s))
 ORDER BY id
"""


def line_params(funder: int | None, reask: bool = False) -> dict[str, Any]:
    """reask: also read no-fit lines with no domain or only the filed clause's, once, for the domain and trust rules."""
    return {"funder": funder, "no_fit": f"%{NO_FIT}%", "no_fit_sector": f"%{NO_FIT_SECTOR}%",
            "domain_only": f"%{DOMAIN_ONLY}%", "reasked": f"%{REASKED}%", "reask": reask}

CLASSIFIED_BY_TEXT = "CASE WHEN project_name IS NULL THEN 'partner' ELSE 'project_name' END"
KEPT_DOMAIN = (f"(SELECT d.id FROM tags d WHERE d.id = funder_activity.domain_tag_id AND d.status <> 'deprecated' "
               f"AND d.slug <> '{CATCH_ALL_DOMAIN}')")
SET_THEME = f"""
UPDATE funder_activity SET theme_tag_id = %(theme)s, domain_tag_id = coalesce({KEPT_DOMAIN}, %(domain)s),
       classified_by = CASE WHEN {KEPT_DOMAIN} IS NULL THEN {CLASSIFIED_BY_TEXT} ELSE classified_by END,
       classification_note = concat_ws('; ', classification_note, %(note)s::text)
 WHERE id = %(id)s AND theme_tag_id IS NULL
"""
SET_DOMAIN = f"""
UPDATE funder_activity SET domain_tag_id = coalesce({KEPT_DOMAIN}, %(domain)s),
       classified_by = CASE WHEN {KEPT_DOMAIN} IS NULL THEN {CLASSIFIED_BY_TEXT} ELSE classified_by END,
       classification_note = concat_ws('; ', classification_note, %(note)s::text)
 WHERE id = %(id)s AND theme_tag_id IS NULL
"""
# A domain read only from the filed clause gives way to the classifier's answer from the project text.
REPLACE_THEME = f"""
UPDATE funder_activity SET theme_tag_id = %(theme)s, domain_tag_id = %(domain)s, classified_by = {CLASSIFIED_BY_TEXT},
       classification_note = concat_ws('; ', classification_note, %(note)s::text)
 WHERE id = %(id)s AND theme_tag_id IS NULL AND classified_by = 'filed_sector'
"""
REPLACE_DOMAIN = f"""
UPDATE funder_activity SET domain_tag_id = %(domain)s, classified_by = {CLASSIFIED_BY_TEXT},
       classification_note = concat_ws('; ', classification_note, %(note)s::text)
 WHERE id = %(id)s AND theme_tag_id IS NULL AND classified_by = 'filed_sector'
"""
# A re-asked line keeps one copy of each note; whole parts are compared, as NO_FIT begins NO_FIT_SECTOR.
SET_NO_FIT = """
UPDATE funder_activity SET classification_note = concat_ws('; ', classification_note, %(note)s::text)
 WHERE id = %(id)s AND NOT %(note)s::text = ANY(string_to_array(coalesce(classification_note, ''), '; '))
"""
# A funder carries an inferred tag only when this share of its themed India spend carries it, by amount when every
# themed line has one and by line count otherwise: Funder Match reads these tags. A research line in a year the funder
# filed MCA is left out (counted_line). An unthemed line to a partner Sangam holds takes the partner's themes, split.
MIN_SHARE = 0.05
LINE_THEMES = f"""
WITH a AS MATERIALIZED (
  SELECT id, funder_id, theme_tag_id, csr_sector_id, partner_org_id, source_key, amount FROM funder_activity
   WHERE funder_id = ANY(%(funders)s) AND {INDIA_GRANTS} AND {counted_line('funder_activity')}
), lined AS (
  SELECT a.funder_id, a.source_key, a.amount, x.tag, x.via, coalesce(x.w, 1) AS w
    FROM a LEFT JOIN LATERAL (
      SELECT t.id AS tag, CASE WHEN t.id = a.theme_tag_id THEN 'theme' ELSE 'clause' END AS via, 1.0 AS w
        FROM tags t WHERE t.id = coalesce(a.theme_tag_id, a.csr_sector_id) AND t.status <> 'deprecated'
      UNION ALL  -- a themed line still backs the clause it was filed under
      SELECT t.id, 'filed', 1.0 FROM tags t
       WHERE a.theme_tag_id IS NOT NULL AND t.id = a.csr_sector_id AND t.id <> a.theme_tag_id AND t.status <> 'deprecated'
      UNION ALL
      SELECT o.tag_id, 'partner', 1.0 / count(*) OVER ()
        FROM org_tags o JOIN tags t ON t.id = o.tag_id AND t.kind IN ('theme', 'sub_theme') AND t.status <> 'deprecated'
       WHERE a.theme_tag_id IS NULL AND a.csr_sector_id IS NULL AND o.org_id = a.partner_org_id
    ) x ON true
)
SELECT funder_id, tag, via, coalesce(source_key IN ({_sql_list(FILED_SOURCES)}), false) AS filed,
       coalesce(source_key IN ({_sql_list(COMPLETE_SOURCES)}), false) AS complete, sum(w)::float AS lines,
       sum(CASE WHEN amount > 0 THEN amount * w END)::float AS amount,
       sum(CASE WHEN amount > 0 THEN 0 ELSE w END)::float AS unpriced
  FROM lined GROUP BY 1, 2, 3, 4, 5
"""
# Populations are not kept on a line, so an earlier run's count lives only in its tag's note.
TAGGED = f"""
SELECT ft.funder_id, ft.tag_id AS tag, t.kind, substring(ft.note from '^from ([0-9]+) ')::int AS n
  FROM funder_tags ft JOIN tags t ON t.id = ft.tag_id
 WHERE ft.tagged_by = '{TAGGER}' AND ft.funder_id = ANY(%(funders)s)
"""
# Another tagger's row (a person's, a save's) is left as it is; it is counted apart in a dry run.
HELD_ELSEWHERE = f"""
SELECT funder_id, tag_id FROM funder_tags
 WHERE funder_id = ANY(%(funders)s) AND coalesce(tagged_by, '') NOT IN ('{TAGGER}', '{FILED_SECTOR_TAGGER}')
"""
# A research tag the filings contradict turns 'stated', its earlier role kept in the note; staff tags are never judged.
RESEARCH_TAGGERS = (EXTRACTOR_TAGGER, "sonnet-backfill", "activity-backfill")
RESEARCH_TAGS = f"""
SELECT funder_id, tag_id AS tag, role, note FROM funder_tags
 WHERE funder_id = ANY(%(funders)s) AND tagged_by IN ({_sql_list(RESEARCH_TAGGERS)}) ORDER BY funder_id, tag_id
"""
SET_ROLE = f"""
UPDATE funder_tags SET role = %s, note = %s
 WHERE funder_id = %s AND tag_id = %s AND tagged_by IN ({_sql_list(RESEARCH_TAGGERS)})
"""
STATED = re.compile(r"^stated \(was (\w+)\)(?:; (.*))?$", re.DOTALL)
UNTAG = f"DELETE FROM funder_tags WHERE funder_id = %s AND tag_id = %s AND tagged_by = '{TAGGER}'"
TAG = f"""
INSERT INTO funder_tags (funder_id, tag_id, role, is_inferred, tagged_by, note)
VALUES (%s, %s, 'secondary', true, '{TAGGER}', %s)
ON CONFLICT (funder_id, tag_id) DO UPDATE SET note = excluded.note, tagged_by = excluded.tagged_by
 WHERE funder_tags.tagged_by IN ('{TAGGER}', '{FILED_SECTOR_TAGGER}')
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
        self.domains = {r["code"]: r["id"] for r in rows if r["kind"] == "domain"}
        tree = []
        for d in (r for r in rows if r["kind"] == "domain"):
            tree.append(f"{d['code']} — {d['label']}")
            for t in (r for r in rows if r["kind"] == "theme" and r["parent"] == d["code"]):
                tree.append(f"  {t['code']} — {t['label']}")
                tree += [f"    {s['code']} — {s['label']}" for s in rows if s["kind"] == "sub_theme"
                         and s["parent"] == t["code"]]
        pops = "\n".join(f"{r['code']} — {r['label']}" for r in rows if r["kind"] == "population")
        self.prompt = PROMPT.replace("{TREE}", "\n".join(tree)).replace("{POPS}", pops)

    def _domain_of(self, answer: Line | None) -> str | None:
        if answer is None or answer.code == CATCH_ALL:
            return None
        t = self.themes.get(answer.code)
        return t["domain"] if t else answer.code if answer.code in self.domains else None

    def mismatch(self, line: dict[str, Any], answer: Line | None) -> bool:
        """A real theme or domain other than the line's inferred domain, which may itself be misfiled."""
        d = self._domain_of(answer)
        return bool(d and line["domain"] and d != line["domain"])

    def domain(self, line: dict[str, Any], answer: Line | None) -> int | None:
        """The domain tag when the answer is a domain alone and agrees with the line's."""
        if answer is None or answer.code not in self.domains or answer.code == CATCH_ALL or self.mismatch(line, answer):
            return None
        return self.domains[answer.code]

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

A line may carry the sector it was filed under (a Schedule VII clause, or a donor's sector). It settles what the
project text leaves open; on its own it supports a theme, never a sub-theme.

For each line, return:
- code: the most specific sub-theme that clearly fits; a theme if no sub-theme fits; a domain if the line names
  only the broad area ("Promoting education" -> education, "Health care" -> health); or "unclear".
- populations: only populations the line itself names or plainly implies (e.g. "orphans" -> children-in-need-of-care).
  Usually none.

Say "unclear" when the line is only an organisation's name, an annexure or line reference, admin cost, a corpus
transfer, a PM CARES or similar fund contribution, a religious event, spans several domains, or is so generic
("Community Development", "Social Inclusion") that you would be guessing even the domain. A filed sector alone
supports a domain only when the project text agrees with it. Use the partner's name only when it makes the purpose obvious
(e.g. "Sankara Eye Foundation" with "surgeries of needy patients"). When a domain is given and is plausible,
pick a code inside it. If no sub-theme genuinely fits, answer with the theme; never force the nearest sub-theme.
Never invent a code. Return one result for every line, by its id."""


async def _ask(model: Any, tax: Taxonomy, chunk: list[dict[str, Any]], gate: asyncio.Semaphore) -> dict[int, Line]:
    payload = [{k: v for k, v in line.items() if k not in ("funder_id", "note", "classified_by") and v} for line in chunk]
    async with gate:
        try:
            reply = await model.ainvoke([("system", tax.prompt), ("user", json.dumps(payload, ensure_ascii=False))])
        except Exception as exc:  # noqa: BLE001 - one failed chunk stays unthemed and is asked again next run
            log.warning("a chunk of %d lines failed: %s", len(chunk), type(exc).__name__)
            return {}
    return {a.id: a for a in reply.results}


async def _save(pool: Any, tax: Taxonomy, chunk: list[dict[str, Any]], answers: dict[int, Line], note: str,
                stats: collections.Counter, pops: collections.Counter, apply: bool, join: int | None = None,
                reask: bool = False) -> None:
    themed, found = [], collections.Counter()
    for line in chunk:
        if line["id"] not in answers:
            stats["not answered"] += 1
            continue
        answer = answers[line["id"]]
        no_fit = (SET_NO_FIT, {"id": line["id"], "note": NO_FIT_SECTOR if line.get("sector") else NO_FIT})
        again = reask and NO_FIT in (line.get("note") or "")
        reasked = [(SET_NO_FIT, {"id": line["id"], "note": REASKED})] if again else []
        # A domain read from the filed clause alone yields to the answer; one research gave is kept, and the line closed.
        set_theme, set_domain, after = SET_THEME, SET_DOMAIN, ""
        if tax.mismatch(line, answer) and line.get("classified_by") == "filed_sector":
            set_theme, set_domain, after = REPLACE_THEME, REPLACE_DOMAIN, f"; {OVER_FILED} {line['domain']}"
            line = {**line, "domain": None}
        elif tax.mismatch(line, answer):
            stats["domain mismatch"] += 1
            themed += [no_fit] + reasked
            continue
        v = tax.verdict(line, answer)
        if v is None and (domain := tax.domain(line, answer)):
            stats["domain only"] += 1
            themed.append((set_domain, {"id": line["id"], "domain": domain, "note": DOMAIN_ONLY + after}))
            continue
        if v is None:
            stats["no fit"] += 1
            themed += [no_fit] + reasked
            continue
        theme, domain, who = v
        stats["themed"] += 1
        themed.append((set_theme, {"id": line["id"], "theme": theme, "domain": domain, "note": note + after}))
        found.update((line["funder_id"], p) for p in who)
    if not apply or not themed:
        return
    async with pool.connection() as conn, conn.transaction():
        promotion = await _promotion(conn, join)
        for sql, params in themed:
            await conn.execute(sql, params)
        if promotion:
            await undo.finish(conn, promotion)
    pops.update(found)  # counted once its lines are saved


Key = tuple[int, int]


def _measure(rows: list[dict[str, Any]]) -> str:
    """'amount' when every row is priced and some money is there, else 'lines', so rupees and counts never mix."""
    priced = rows and all(not r["unpriced"] for r in rows) and sum(r["amount"] or 0 for r in rows) > 0
    return "amount" if priced else "lines"


def _by_funder(lines: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    out: dict[int, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in lines:
        out[r["funder_id"]].append(r)
    return out


def _note(n: float, base: float, m: str) -> str:
    return f"{n / base:.0%} of themed India spend" if m == "amount" else f"from {n:g} of {base:g} themed activity lines"


def tag_plan(lines: list[dict[str, Any]], tagged: list[dict[str, Any]], pops: collections.Counter,
             ) -> tuple[dict[Key, str], list[Key]]:
    """(tags to hold with their notes, tags to drop). A theme is a share of the funder's themed lines, a filed clause
    of those and its clause-only lines, so many filings never crowd out a theme; a population is a share of lines."""
    by_funder = _by_funder(lines)
    pop = collections.Counter(pops)
    for r in tagged:
        if r["kind"] == "population":
            pop[(r["funder_id"], r["tag"])] += r["n"] or 0
    keep: dict[Key, str] = {}
    for fid, rows in by_funder.items():
        tagged_rows = [r for r in rows if r["tag"] is not None]
        m = _measure(tagged_rows)
        theme_base = sum(r[m] or 0 for r in tagged_rows if r["via"] not in ("clause", "filed"))
        clause_base = theme_base + sum(r[m] or 0 for r in tagged_rows if r["via"] == "clause")
        support: collections.Counter = collections.Counter()
        for r in tagged_rows:  # a 'filed' row repeats a themed line, so it counts toward its clause and no base
            support[(r["tag"], r["via"] in ("clause", "filed"))] += r[m] or 0
        for (tag, clause), n in support.items():
            base = clause_base if clause else theme_base
            if base and n >= MIN_SHARE * base and (m == "amount" or n >= 1):
                keep[(fid, tag)] = _note(n, base, m)
    for (fid, tag), n in pop.items():
        base = sum(r["lines"] for r in by_funder.get(fid, []) if r["tag"] is not None and r["via"] not in ("clause", "filed"))
        if base and n >= max(1, MIN_SHARE * base):
            keep[(fid, tag)] = _note(n, base, "lines")
    drop = [(r["funder_id"], r["tag"]) for r in tagged if (r["funder_id"], r["tag"]) not in keep]
    return keep, drop


def _clauses(tax: matching.Taxonomy, tag: int) -> set[str]:
    t = tax.by_id.get(tag)
    if t is None:
        return set()
    return {t["slug"]} if t["kind"] == "csr_sector" else tax.clauses.get(tag, set())


def _lineage(tax: matching.Taxonomy, tag: int) -> set[int]:
    seen: set[int] = set()
    while tag is not None and tag not in seen:
        seen.add(tag)
        tag = (tax.by_id.get(tag) or {}).get("parent_id")
    return seen


def _backs(tax: matching.Taxonomy, line_tag: int, tag: int) -> bool:
    """A filed line backs a tag through a shared Schedule VII clause, or when one is the other's ancestor."""
    return bool(_clauses(tax, line_tag) & _clauses(tax, tag)) or tag in _lineage(tax, line_tag) \
        or line_tag in _lineage(tax, tag)


def _pool(rows: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]], float] | None:
    """The lines that judge a funder's research tags: a complete filing alone, a partial one with research lines.
    None when there is no filing or it is thin: under 3 themed lines, or under half its weight themed."""
    rows = [r for r in rows if r["via"] != "filed"]  # its line is already counted under its theme
    pool = [r for r in rows if r["complete"]] or (rows if any(r["filed"] for r in rows) else [])
    m = _measure(pool)
    themed = [r for r in pool if r["tag"] is not None]
    base = sum(r[m] or 0 for r in themed)
    if sum(r["lines"] for r in themed) < 3 or not base or base < sum(r[m] or 0 for r in pool) / 2:
        return None
    return m, themed, base


def stated_plan(lines: list[dict[str, Any]], research: list[dict[str, Any]], tax: matching.Taxonomy,
                keep: Collection[Key] = ()) -> list[tuple[int, int, str, str | None]]:
    """(funder, tag, role, note) for each research tag whose role changes: 'stated' under 5% of the filed spend that
    can judge it, its earlier role back once backed, kept by the retag, or no longer judged."""
    by_funder = _by_funder(lines)
    pools = {fid: _pool(rows) for fid, rows in by_funder.items()}
    out = []
    for r in research:
        fid, tag, role, note = r["funder_id"], r["tag"], r["role"], r["note"]
        pool, t = pools.get(fid), tax.by_id.get(tag)
        judged = pool is not None and t is not None and t["kind"] != "domain" and bool(_clauses(tax, tag))
        backed = not judged or (fid, tag) in keep
        if judged and not backed:
            m, themed, base = pool
            backed = sum(x[m] or 0 for x in themed if _backs(tax, x["tag"], tag)) / base >= MIN_SHARE
        if not backed and role != "stated":
            out.append((fid, tag, "stated", f"stated (was {role})" + (f"; {note}" if note else "")))
        elif backed and role == "stated" and (was := STATED.match(note or "")):
            out.append((fid, tag, was[1], was[2]))
    return out


def plan_counts(keep: dict[Key, str], drop: list[Key], tagged: list[dict[str, Any]], elsewhere: set[Key],
                stated: list[tuple[int, int, str, str | None]]) -> dict[str, int]:
    """What a retag would change, for a dry run: tags it would write anew, the dropped ones by kind, roles it moves."""
    held = {(r["funder_id"], r["tag"]): r["kind"] for r in tagged}
    new = [k for k in keep if k not in held]
    funders = {f for f, _ in keep} | {f for f, _ in drop} | {f for f, *_ in stated}
    out = collections.Counter({"funders": len(funders), "tags held": len(keep),
                               "tags added": sum(k not in elsewhere for k in new),
                               "held by another tagger": sum(k in elsewhere for k in new)})
    out.update(f"dropped {held[k]}" for k in drop)
    out.update("made stated" if role == "stated" else "restored" for *_, role, _ in stated)
    return dict(out)


async def _promotion(conn: Any, join: int | None) -> int | None:
    """Its own logged promotion to finish, or None once `join` (a save's, which undo reverses first) is resumed."""
    if join and await undo.resume(conn, join):
        return None
    return await undo.start(conn, None, "csr-funder-data themes", None)


async def retag(pool: Any, funders: list[int], pops: collections.Counter, join: int | None = None,
                apply: bool = True) -> dict[str, int]:
    """Rewrite the funders' inferred tags from all their themed lines, and mark research tags their filings contradict."""
    tax = await matching.taxonomy(pool)
    async with pool.connection() as conn, conn.transaction():
        lines = await (await conn.execute(LINE_THEMES, {"funders": funders})).fetchall()
        tagged = await (await conn.execute(TAGGED, {"funders": funders})).fetchall()
        research = await (await conn.execute(RESEARCH_TAGS, {"funders": funders})).fetchall()
        keep, drop = tag_plan(lines, tagged, pops)
        stated = stated_plan(lines, research, tax, keep)
        if not apply:
            elsewhere = await (await conn.execute(HELD_ELSEWHERE, {"funders": funders})).fetchall()
            return plan_counts(keep, drop, tagged, {(r["funder_id"], r["tag_id"]) for r in elsewhere}, stated)
        promotion = await _promotion(conn, join)
        for funder, tag in drop:  # a delete is not logged: the next run writes the tag back if it earns it
            await conn.execute(UNTAG, (funder, tag))
        for (funder, tag), note in sorted(keep.items()):
            await conn.execute(TAG, (funder, tag, note))
        for funder, tag, role, note in stated:  # not logged either: the next run sets it again from the same lines
            await conn.execute(SET_ROLE, (role, note, funder, tag))
        if promotion:
            await undo.finish(conn, promotion)
    return {"tags held": len(keep), "tags dropped": len(drop), "made stated": sum(s[2] == "stated" for s in stated),
            "restored": sum(s[2] != "stated" for s in stated)}


RETAG_BATCH = 500
# Every funder a retag would touch: one with a themed or clause line, or a tag this tagger wrote.
RETAGGABLE = f"""
SELECT funder_id FROM funder_activity WHERE coalesce(theme_tag_id, csr_sector_id) IS NOT NULL
UNION SELECT funder_id FROM funder_tags WHERE tagged_by = '{TAGGER}'
"""


async def retag_all(pool: Any, *, funder: int | None, apply: bool) -> dict[str, int]:
    """Rewrite every funder's inferred tags from its lines as they stand, with no model; the backfill's step."""
    async with pool.connection() as conn:
        funders = [funder] if funder else [r["funder_id"] for r in await (await conn.execute(RETAGGABLE)).fetchall()]
    stats = collections.Counter({"funders": 0})
    for i in range(0, len(funders), RETAG_BATCH):  # a transaction a batch, so a dropped connection loses one batch
        stats.update(await retag(pool, funders[i:i + RETAG_BATCH], collections.Counter(), apply=apply))
    return dict(stats)


async def run(pool: Any, *, funder: int | None, apply: bool, today: str, join: int | None = None,
              reask: bool = False) -> dict[str, Any]:
    async with pool.connection() as conn:
        tax = Taxonomy(await (await conn.execute(TAXONOMY)).fetchall())
        lines = await (await conn.execute(LINES, line_params(funder, reask))).fetchall()
    same: dict[tuple, list[dict[str, Any]]] = collections.defaultdict(list)  # one question per distinct line
    for line in lines:
        same[(line["kind"], line["domain"], (line["project"] or "").lower(), (line["partner"] or "").lower(),
              line.get("sector"))].append(line)
    asked = [group[0] for group in same.values()]
    if not apply and funder is None:  # a whole-catalog dry run would pay for answers it throws away
        return {"lines": len(lines), "asked": len(asked), "model": "not asked; a dry run asks only with --funder"}
    # One funder's tags are rewritten even with no line to ask about: its filed clauses alone may tag it.
    funders = sorted({line["funder_id"] for line in lines} | ({funder} if funder else set()))
    if not lines:
        return {"lines": 0, **(await retag(pool, funders, collections.Counter(), join, apply=apply) if funders else {})}
    model = resolve_model(get_settings().research_model).with_structured_output(Lines, method="json_schema")
    gate, stats = asyncio.Semaphore(PARALLEL), collections.Counter({"lines": len(lines), "asked": len(asked)})
    group = {g[0]["id"]: g for g in same.values()}
    pops: collections.Counter = collections.Counter()
    note = f"activity classifier {today}"

    async def one(i: int) -> None:
        chunk = asked[i:i + CHUNK]
        try:
            answers = await _ask(model, tax, chunk, gate)
            every = [line for first in chunk for line in group[first["id"]]]
            answered = {line["id"]: answers[first["id"]] for first in chunk if first["id"] in answers
                        for line in group[first["id"]]}
            await _save(pool, tax, every, answered, note, stats, pops, apply, join, reask)
        except Exception as exc:  # noqa: BLE001 - its lines stay unthemed and are asked again next run
            stats["chunk failed"] += 1
            log.warning("questions %d-%d failed: %s", i, i + len(chunk), type(exc).__name__)
            return
        log.info("%d of %d asked", min(i + CHUNK, len(asked)), len(asked))

    await asyncio.gather(*(one(i) for i in range(0, len(asked), CHUNK)))
    for i in range(0, len(funders) if apply else 0, RETAG_BATCH):  # a transaction a batch, as in retag_all
        stats.update(await retag(pool, funders[i:i + RETAG_BATCH], pops, join))
    return dict(stats)
