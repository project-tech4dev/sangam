"""One claimed pool row: resolve it against Sangam's funders, else research it with Scout, which saves a new one."""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from app.core.security import CallerScope
from app.ingest.catalog import identity
from app.ingest.catalog.autosave import autosave
from app.ingest.catalog.matcher import Match, resolve_funder, same_name
from app.ingest.catalog.writer_funder import cin_holder
from app.ingest.pool import queue
from app.ingest.reading.search_health import HEALTH
from app.ingest.runner import record_item
from app.repositories.ingest import REQUEUE_POOL_ROWS

SOURCE = "funder_pool"
OUTAGE = "search outage:"
log = logging.getLogger("funder_pool")
# The worker researches and saves as this staff user (0069_funder_pool_worker_user.sql).
WORKER = CallerScope(user_id=UUID("00000000-0000-0000-0000-000000000002"), is_staff=True)

Research = Callable[[dict[str, Any]], Awaitable[list[dict[str, Any]]]]

# Each slug's latest research, with the CIN its identity finding names.
IDENTITY_CIN = """
SELECT r.slug, r.entity_name, r.canonical_name, r.status, r.auto_save, r.resolved_funder_id, f->>'cin' AS cin
  FROM entity_research r LEFT JOIN LATERAL jsonb_array_elements(r.findings) f ON f->>'concept' = 'identity'
 WHERE r.slug = ANY(%s)
   AND r.researched_on = (SELECT max(researched_on) FROM entity_research WHERE slug = r.slug)
"""

# When Scout's change check finds nothing new it runs no researcher; the funder's earlier research stands.
# The same spelling first, then look-alikes; named() keeps the one spelled as this row.
EARLIER = """
SELECT slug, entity_name, canonical_name FROM entity_research
 WHERE lower(entity_name) = lower(%(name)s) OR lower(canonical_name) = lower(%(name)s)
    OR similarity(entity_name, %(name)s) >= 0.4 OR similarity(canonical_name, %(name)s) >= 0.4
 ORDER BY (lower(entity_name) = lower(%(name)s) OR lower(canonical_name) = lower(%(name)s)) IS TRUE DESC,
          researched_at DESC
 LIMIT 50
"""


# Candidates that filed an MCA CSR return for the latest year the MCA data holds, or that the pool researched from
# an MCA filer, whose spend years are not yet linked to the funder it saved.
RECENT_FILERS = """
SELECT funder_id FROM funder_csr_years
 WHERE funder_id = ANY(%s) AND lower(left(source_name, 3)) = 'mca'
   AND fiscal_year = (SELECT max(fiscal_year) FROM funder_csr_years WHERE lower(left(source_name, 3)) = 'mca')
UNION
SELECT funder_id FROM funder_pool
 WHERE funder_id = ANY(%s) AND ingest_status = 'done' AND signals->'sources' ? 'mca_csr' AND csr_spend_3y_avg_cr > 0
"""


# A row loaded to fill a stub (signals.research_existing, e.g. make foreign-load's placeholders) is researched though
# its name resolves, while that funder is still a placeholder; Scout's save then writes onto it.
PLACEHOLDER = "SELECT registry_status = 'placeholder' AS stub FROM funders WHERE id = %s"


async def fills_stub(conn: Any, row: dict[str, Any], funder_id: int | None) -> bool:
    if funder_id is None or not (row["signals"] or {}).get("research_existing"):
        return False
    found = await (await conn.execute(PLACEHOLDER, (funder_id,))).fetchone()
    return bool(found and found["stub"])


def method(match_method: str) -> str:
    """ingest_run_items.match_method has no 'website'; a website match is an identifier match there."""
    return "identifier" if match_method == "website" else match_method


async def same_or_not(pool: Any, row: dict[str, Any], match: Match) -> tuple[identity.Verdict, int | None]:
    """The model's answer for a close name; a row with no CIN or website has nothing to tell them apart by."""
    signals = row["signals"] or {}
    if not (row["cin"] or signals.get("website")):
        if await separate_filers(pool, row, match):
            return identity.Verdict(decision="DIFFERENT", reason="both file their own MCA CSR returns."), None
        return await by_name(pool, row, match), None
    pooled = {"name": row["name"], "cin": row["cin"], "website": signals.get("website"),
              "parent_name": signals.get("parent_name"), "aliases": signals.get("aliases")}
    verdict, same = await identity.against_all(pooled, "funders", [c["id"] for c in match.candidates], pool)
    return verdict, same["id"] if same else None


async def by_name(pool: Any, row: dict[str, Any], match: Match) -> identity.Verdict:
    """Names alone may only reject; "same" or "related" still waits for a person, told which candidate and why."""
    ids = [c["id"] for c in match.candidates]
    answer = await identity.name_only(row["name"], ids, pool)
    if answer is None:
        return identity.Verdict(decision="UNSURE", reason="no CIN or website to compare.")
    named = next((c for c in match.candidates if c["id"] == answer.candidate_id and answer.verdict != "different"), None)
    if named:  # the queue card asks about the first candidate, so the one the model named goes first
        match.candidates.sort(key=lambda c: c is not named)
    to = f" to {named.get('name') or 'funder ' + str(named['id'])}" if named else ""
    reason = f"(name only) {answer.verdict}{to}, confidence {answer.confidence:.2f}: {answer.reason}"
    # A confidence off the 0-1 scale is not trusted to reject.
    rejects = answer.verdict == "different" and identity.NAME_ONLY_REJECT <= answer.confidence <= 1
    return identity.Verdict(decision="DIFFERENT" if rejects else "UNSURE", reason=reason)


async def separate_filers(pool: Any, row: dict[str, Any], match: Match) -> bool:
    """A pooled MCA filer with recent spend, and every candidate filing its own latest-year return: two companies.
    A candidate with no latest-year return may be the same company renamed, so it stays with a person."""
    if "mca_csr" not in ((row["signals"] or {}).get("sources") or []) or not (row["csr_spend_3y_avg_cr"] or 0) > 0:
        return False
    ids = {c["id"] for c in match.candidates}
    async with pool.connection() as conn:
        rows = await (await conn.execute(RECENT_FILERS, (list(ids), list(ids)))).fetchall()
    filers = {r["funder_id"] for r in rows}
    return bool(ids) and ids <= filers


async def decided_by_model(conn: Any, row: dict[str, Any], status: str, funder_id: int | None, notes: str) -> None:
    await conn.execute(
        "INSERT INTO resolution_queue (raw_name, entity_kind, context, status, resolved_funder_id, notes, source) "
        "VALUES (%s, 'funder', %s::jsonb, %s, %s, %s, %s) ON CONFLICT (entity_kind, raw_name, source) "
        "DO UPDATE SET status = excluded.status, resolved_funder_id = excluded.resolved_funder_id, "
        "notes = excluded.notes",
        (row["name"], json.dumps({"pool_funder_id": row["pool_funder_id"], "category": row["category"]}),
         status, funder_id, notes, SOURCE))
    await conn.execute(REQUEUE_POOL_ROWS, (row["name"],))  # rows of this name parked behind the item go back to the worker


async def process(pool: Any, row: dict[str, Any], research: Research) -> tuple[str, str | None]:
    """(status, error) for one row; the row and its run are updated before this returns."""
    async with pool.connection() as conn:
        run_id = await queue.start_run(conn, row)
        website = (row["signals"] or {}).get("website")
        ein = (row["signals"] or {}).get("ein")
        match = await resolve_funder(conn, row["name"], cin=row["cin"], website=website,
                                     external_ids={"ein": ein} if ein else None)
        stub = match.entity_id if match.resolved and await fills_stub(conn, row, match.entity_id) else None
        if match.resolved and not stub:
            await record_item(conn, run_id, SOURCE, "funder", "matched", subject=row["name"], target_table="funders",
                              target_id=str(match.entity_id), match_method=method(match.method))
            await queue.finish(conn, row, "skipped", funder_id=match.entity_id)
            return "skipped", None
        prior = await (await conn.execute(
            "SELECT status, resolved_funder_id FROM resolution_queue "
            "WHERE entity_kind = 'funder' AND raw_name = %s AND source = %s", (row["name"], SOURCE))).fetchone()
        decided = prior["status"] if prior else "pending"
        notes = None
        if match.method == "trigram" and decided == "accepted" and prior["resolved_funder_id"]:
            await record_item(conn, run_id, SOURCE, "funder", "matched", subject=row["name"], target_table="funders",
                              target_id=str(prior["resolved_funder_id"]), match_method="trigram",
                              match_score=match.score)
            await queue.finish(conn, row, "skipped", funder_id=prior["resolved_funder_id"])
            return "skipped", None
        if match.method == "trigram" and decided == "pending" and match.candidates:
            answer, same_id = await same_or_not(pool, row, match)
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
            notes = f"identity check: {answer.reason}"
        if match.method == "trigram" and decided != "rejected":  # a rejected close name is researched as its own funder
            reason = "a close name in Sangam; a person decides whether it is the same funder"
            await record_item(conn, run_id, SOURCE, "funder", "queued", reason=reason, subject=row["name"],
                              match_method="trigram", match_score=match.score)
            await conn.execute(
                "INSERT INTO resolution_queue (raw_name, entity_kind, context, candidates, notes, source) "
                "VALUES (%s, 'funder', %s::jsonb, %s::jsonb, %s, %s) ON CONFLICT (entity_kind, raw_name, source) "
                "DO UPDATE SET notes = excluded.notes, candidates = excluded.candidates "  # only a model's answer replaces both
                "WHERE resolution_queue.status = 'pending' AND excluded.notes LIKE 'identity check: (name only)%%'",
                (row["name"], json.dumps({"pool_funder_id": row["pool_funder_id"], "category": row["category"]}),
                 json.dumps(match.candidates), notes, SOURCE))
            await queue.finish(conn, row, "needs_review", error=reason)
            return "needs_review", reason

    summaries = await research(row)
    slugs = [s["slug"] for s in summaries if s.get("slug") and s.get("saved") is not False]
    unsaved = {s["slug"] for s in summaries if s.get("saved") is False} - set(slugs)
    if not slugs and not summaries:
        async with pool.connection() as conn:
            earlier = named(await (await conn.execute(EARLIER, {"name": row["name"]})).fetchall(), row["name"])
        slugs = [earlier[0]["slug"]] if earlier else []
    if HEALTH.down and not slugs:  # researched blind and saved nothing: back to the queue
        error = f"{OUTAGE} {HEALTH.last_error}"[:1000]
        async with pool.connection() as conn:
            if (row.get("last_error") or "").startswith(OUTAGE):  # put back once already: now it counts, so it can fail
                return await queue.fail(conn, row, error), error
            await queue.finish(conn, row, "pending", error=error, refund=True)
        return "pending", error
    if summaries and not slugs:
        raise RuntimeError(f"researchers ran but saved nothing (researchers: {len(summaries)})")
    if stub:  # Scout held it as "already in Sangam"; saved here, before the transaction below locks the same rows
        await fill(pool, stub, slugs, row["name"], unsaved)
    async with pool.connection() as conn, conn.transaction():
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
        # A re-run of a funder an earlier attempt saved is held as "already in Sangam" and still names it.
        funder_id = found.get("resolved_funder_id") if status == "done" else None
        holder = await cin_holder(conn, found["cin"]) if found["cin"] and not funder_id else None
        if holder and holder["id"] == stub:  # the placeholder this row fills holds its own CIN
            holder = None
        if holder:
            status, error = "needs_review", f"CIN {found['cin']} is already on {holder['name']} [funder:{holder['id']}]"
        elif status == "done" and not funder_id:  # done always names its funder; this waits for a person's save
            status = "not_saved"
            error = (f"held for Review: {auto.get('reason')}" if auto.get("outcome") == "held"
                     else f"saved, but not as a funder: {auto.get('reason')}" if auto.get("outcome") == "saved"
                     else "research saved; not saved to Sangam")
        elif auto.get("outcome") == "held":
            error = f"held for Review: {auto.get('reason')}"
        if auto.get("outcome") == "saved" and funder_id:
            await record_item(conn, run_id, SOURCE, "funder", "added", subject=row["name"], target_table="funders",
                              target_id=str(funder_id), match_method="none")
        else:
            await record_item(conn, run_id, SOURCE, "funder", "queued",
                              reason=error or "research saved; waits for Review", subject=row["name"],
                              target_table="entity_research", target_id=found["slug"], match_method="none")
        await queue.finish(conn, row, status, funder_id=funder_id, cin=found["cin"], error=error,
                           research_slug=found["slug"] if status in ("done", "not_saved") else None)
    return status, error


async def fill(pool: Any, stub: int, slugs: list[str], name: str, unsaved: set[str]) -> None:
    """Save the row's own research onto its placeholder, only when the checks below would call it done."""
    async with pool.connection() as conn:
        saved = await (await conn.execute(IDENTITY_CIN, (slugs,))).fetchall()
    if not saved or (unsaved and not named(saved, name)):
        return
    own = pick(saved, name)
    if verdict(own)[0] != "done":
        return
    try:
        await autosave(own["slug"], WORKER, stub=stub, filed_lifts_floor=True)
    except Exception:  # the row then ends not_saved, held for Review, as before
        log.exception("filling placeholder failed funder_id=%s slug=%s", stub, own["slug"])


def verdict(saved: dict[str, Any]) -> tuple[str, str | None]:
    """Research that found the funder is done; research that did not waits for a person."""
    if saved["status"] == "unmatched":
        return "needs_review", "research saved for other entities, none matching this funder"
    if saved["status"] in ("complete", "partial"):
        return "done", None
    return "needs_review", f"research ended {saved['status']}"


def named(saved: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    """The research whose entity or canonical name is this row's; "Acme Group" or "Acme Foundation" is not "Acme Ltd"."""
    return [r for r in saved if same_name(name, r["entity_name"] or "") or same_name(name, r.get("canonical_name") or "")]


def pick(saved: list[dict[str, Any]], name: str) -> dict[str, Any]:
    """This row's own research; with several researched and none named, status 'unmatched' and no CIN, never a parent's."""
    usable = [r for r in saved if r["status"] != "wrong_entity"] or saved
    own = named(usable, name)
    if own:
        return next((r for r in own if r["cin"]), own[0])
    if len({r["slug"] for r in usable}) == 1:  # one research, however many identity findings it holds
        return next((r for r in usable if r["cin"]), usable[0])
    return {**usable[0], "cin": None, "status": "unmatched"}
