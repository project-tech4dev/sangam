"""One claimed pool row: resolve it against Sangam's funders, else research it with Scout, which saves a new one."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

from app.ingest.catalog import identity
from app.ingest.catalog.matcher import Match, resolve_funder
from app.ingest.catalog.writer_funder import cin_holder
from app.ingest.pool import queue
from app.ingest.runner import record_item

SOURCE = "funder_pool"

Research = Callable[[dict[str, Any]], Awaitable[list[dict[str, Any]]]]

# Each slug's latest research, with the CIN its identity finding names.
IDENTITY_CIN = """
SELECT r.slug, r.entity_name, r.canonical_name, r.status, r.auto_save, r.resolved_funder_id, f->>'cin' AS cin
  FROM entity_research r LEFT JOIN LATERAL jsonb_array_elements(r.findings) f ON f->>'concept' = 'identity'
 WHERE r.slug = ANY(%s)
   AND r.researched_on = (SELECT max(researched_on) FROM entity_research WHERE slug = r.slug)
"""

# When Scout's change check finds nothing new it runs no researcher; the funder's earlier research stands.
EARLIER = """
SELECT slug FROM entity_research
 WHERE lower(entity_name) = lower(%(name)s) OR lower(canonical_name) = lower(%(name)s)
 ORDER BY researched_at DESC LIMIT 1
"""


def method(match_method: str) -> str:
    """ingest_run_items.match_method has no 'website'; a website match is an identifier match there."""
    return "identifier" if match_method == "website" else match_method


async def same_or_not(conn: Any, row: dict[str, Any], match: Match) -> tuple[identity.Verdict, int | None]:
    """The model's answer for a close name, and the funder it is the same as; DIFFERENT only from every candidate."""
    signals = row["signals"] or {}
    pooled = {"name": row["name"], "cin": row["cin"], "website": signals.get("website"),
              "parent_name": signals.get("parent_name"), "aliases": signals.get("aliases")}
    verdicts = []
    for candidate in match.candidates:
        stored = await identity.stored(conn, "funders", candidate["id"])
        answer = await identity.decide(pooled, stored) if stored else identity.UNSURE
        if answer.decision == "SAME":
            return answer, candidate["id"]
        verdicts.append(answer)
    if verdicts and all(v.decision == "DIFFERENT" for v in verdicts):
        return identity.Verdict(decision="DIFFERENT", reason=" ".join(v.reason for v in verdicts)), None
    return next((v for v in verdicts if v.decision == "UNSURE"), identity.UNSURE), None


async def decided_by_model(conn: Any, row: dict[str, Any], status: str, funder_id: int | None, notes: str) -> None:
    await conn.execute(
        "INSERT INTO resolution_queue (raw_name, entity_kind, context, status, resolved_funder_id, notes, source) "
        "VALUES (%s, 'funder', %s::jsonb, %s, %s, %s, %s) ON CONFLICT (entity_kind, raw_name, source) "
        "DO UPDATE SET status = excluded.status, resolved_funder_id = excluded.resolved_funder_id, "
        "notes = excluded.notes",
        (row["name"], json.dumps({"pool_funder_id": row["pool_funder_id"], "category": row["category"]}),
         status, funder_id, notes, SOURCE))


async def process(pool: Any, row: dict[str, Any], research: Research) -> tuple[str, str | None]:
    """(status, error) for one row; the row and its run are updated before this returns."""
    async with pool.connection() as conn:
        run_id = await queue.start_run(conn, row)
        website = (row["signals"] or {}).get("website")
        match = await resolve_funder(conn, row["name"], cin=row["cin"], website=website)
        if match.resolved:
            await record_item(conn, run_id, SOURCE, "funder", "matched", subject=row["name"], target_table="funders",
                              target_id=str(match.entity_id), match_method=method(match.method))
            await queue.finish(conn, row, "skipped", funder_id=match.entity_id)
            return "skipped", None
        prior = await (await conn.execute(
            "SELECT status, resolved_funder_id FROM resolution_queue "
            "WHERE entity_kind = 'funder' AND raw_name = %s AND source = %s", (row["name"], SOURCE))).fetchone()
        decided = prior["status"] if prior else "pending"
        if match.method == "trigram" and decided == "accepted" and prior["resolved_funder_id"]:
            await record_item(conn, run_id, SOURCE, "funder", "matched", subject=row["name"], target_table="funders",
                              target_id=str(prior["resolved_funder_id"]), match_method="trigram",
                              match_score=match.score)
            await queue.finish(conn, row, "skipped", funder_id=prior["resolved_funder_id"])
            return "skipped", None
        if match.method == "trigram" and decided == "pending" and match.candidates:
            answer, same_id = await same_or_not(conn, row, match)
            if same_id:
                await decided_by_model(conn, row, "accepted", same_id, f"identity check: {answer.reason}")
                await record_item(conn, run_id, SOURCE, "funder", "matched", subject=row["name"],
                                  target_table="funders", target_id=str(same_id), match_method="trigram",
                                  match_score=match.score)
                await queue.finish(conn, row, "skipped", funder_id=same_id)
                return "skipped", None
            if answer.decision == "DIFFERENT":
                await decided_by_model(conn, row, "rejected", None, f"identity check: {answer.reason}")
                decided = "rejected"
        if match.method == "trigram" and decided != "rejected":  # a rejected close name is researched as its own funder
            reason = "a close name in Sangam; a person decides whether it is the same funder"
            await record_item(conn, run_id, SOURCE, "funder", "queued", reason=reason, subject=row["name"],
                              match_method="trigram", match_score=match.score)
            await conn.execute(
                "INSERT INTO resolution_queue (raw_name, entity_kind, context, candidates, source) "
                "VALUES (%s, 'funder', %s::jsonb, %s::jsonb, %s) ON CONFLICT DO NOTHING",
                (row["name"], json.dumps({"pool_funder_id": row["pool_funder_id"], "category": row["category"]}),
                 json.dumps(match.candidates), SOURCE))
            await queue.finish(conn, row, "needs_review", error=reason)
            return "needs_review", reason

    summaries = await research(row)
    slugs = [s["slug"] for s in summaries if s.get("slug") and s.get("saved") is not False]
    unsaved = {s["slug"] for s in summaries if s.get("saved") is False} - set(slugs)
    async with pool.connection() as conn, conn.transaction():
        if summaries and not slugs:
            raise RuntimeError(f"researchers ran but saved nothing (researchers: {len(summaries)})")
        if not slugs:
            earlier = await (await conn.execute(EARLIER, {"name": row["name"]})).fetchone()
            slugs = [earlier["slug"]] if earlier else []
        saved = await (await conn.execute(IDENTITY_CIN, (slugs,))).fetchall()
        if not saved:
            raise RuntimeError(f"research saved nothing (researchers: {len(summaries)})")
        if unsaved and not named(saved, row["name"]):  # a parent's failed save is fine; the row's own is not
            raise RuntimeError(f"{len(unsaved)} researcher(s) saved nothing and none saved is this funder's")
        await conn.execute(
            "UPDATE entity_research SET run_id = %s "
            "WHERE slug = ANY(%s) AND researched_on = current_date AND run_id IS NULL", (run_id, slugs))
        found = pick(saved, row["name"])
        status, error = verdict(found)
        auto = (found.get("auto_save") or {}) if status == "done" else {}
        funder_id = found.get("resolved_funder_id") if auto.get("outcome") == "saved" else None
        holder = await cin_holder(conn, found["cin"]) if found["cin"] and not funder_id else None
        if holder:
            status, error = "needs_review", f"CIN {found['cin']} is already on {holder['name']} [funder:{holder['id']}]"
        elif auto.get("outcome") == "held":
            error = f"held for Review: {auto.get('reason')}"
        if funder_id:
            await record_item(conn, run_id, SOURCE, "funder", "added", subject=row["name"], target_table="funders",
                              target_id=str(funder_id), match_method="none")
        else:
            await record_item(conn, run_id, SOURCE, "funder", "queued",
                              reason=error or "research saved; waits for Review", subject=row["name"],
                              target_table="entity_research", target_id=found["slug"], match_method="none")
        await queue.finish(conn, row, status, funder_id=funder_id, cin=found["cin"], error=error)
    return status, error


def verdict(saved: dict[str, Any]) -> tuple[str, str | None]:
    """Research that found the funder is done; research that did not waits for a person."""
    if saved["status"] == "unmatched":
        return "needs_review", "research saved for other entities, none matching this funder"
    if saved["status"] in ("complete", "partial"):
        return "done", None
    return "needs_review", f"research ended {saved['status']}"


def named(saved: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    """The research whose entity or canonical name is this row's, case-folded."""
    return [r for r in saved if name.casefold() in {(r["entity_name"] or "").casefold(), (r.get("canonical_name") or "").casefold()}]


def pick(saved: list[dict[str, Any]], name: str) -> dict[str, Any]:
    """This row's own research; with several researched and none named, status 'unmatched' and no CIN, never a parent's."""
    usable = [r for r in saved if r["status"] != "wrong_entity"] or saved
    own = named(usable, name)
    if own:
        return next((r for r in own if r["cin"]), own[0])
    if len({r["slug"] for r in usable}) == 1:  # one research, however many identity findings it holds
        return next((r for r in usable if r["cin"]), usable[0])
    return {**usable[0], "cin": None, "status": "unmatched"}
