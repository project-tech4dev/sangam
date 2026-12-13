"""One claimed NGO pool row: link it to the Registry org it names, else research it with Scout, which saves a new one."""

from __future__ import annotations

import json
from typing import Any

from app.ingest.catalog import identity, undo
from app.ingest.catalog.link import link_csr1, link_lines, resolve_partner
from app.ingest.catalog.matcher import Match, csr1_key, csr1_key_sql, resolve_org
from app.ingest.ngo_pool.spec import NGO
from app.ingest.pool import queue
from app.ingest.pool.job import OUTAGE, Research, method, named, pick, verdict
from app.ingest.reading.search_health import HEALTH
from app.ingest.runner import record_item
from app.repositories.ingest import REQUEUE_NGO_ROWS

SOURCE = "ngo_pool"
CLOSE = "a close name in Sangam; a person decides whether it is the same NGO"
OTHER_CSR1 = "the Registry org of this name holds another CSR-1; a person decides whether it is the same NGO"
NO_CSR1 = "the Registry org of this name holds none of this NGO's CSR-1; a person decides whether it is the same NGO"
WAITING = "a close name in Sangam is answered for another NGO of this name; this one waits its turn"
NOT_THE_NAMESAKE = "a person said this is not the Registry org of its name; saving it as a new org needs a person"

# Each slug's latest research of an org; pick() reads a cin, which an NGO's research has none of.
LATEST = """
SELECT r.slug, r.entity_name, r.canonical_name, r.status, r.auto_save, r.resolved_org_id, NULL AS cin
  FROM entity_research r
 WHERE r.slug = ANY(%s) AND r.entity_kind = 'org'
   AND r.researched_on = (SELECT max(researched_on) FROM entity_research WHERE slug = r.slug
                                                                    AND entity_kind = 'org')
"""

# The funder pool's EARLIER, over org research only, so a namesake funder's research is never taken for the NGO.
EARLIER = """
SELECT slug, entity_name, canonical_name FROM entity_research
 WHERE entity_kind = 'org'
   AND (lower(entity_name) = lower(%(name)s) OR lower(canonical_name) = lower(%(name)s)
        OR similarity(entity_name, %(name)s) >= 0.4 OR similarity(canonical_name, %(name)s) >= 0.4)
 ORDER BY (lower(entity_name) = lower(%(name)s) OR lower(canonical_name) = lower(%(name)s)) IS TRUE DESC,
          researched_at DESC
 LIMIT 50
"""

OLD_KEY = csr1_key_sql("resolution_queue.context->>'csr1'")
QUEUE_ITEM = (
    "INSERT INTO resolution_queue (raw_name, entity_kind, context, candidates, notes, source) "
    "VALUES (%s, 'org', %s::jsonb, %s::jsonb, %s, %s) ON CONFLICT (entity_kind, raw_name, source) "
    "DO UPDATE SET notes = excluded.notes, candidates = excluded.candidates, "
    # the CSR-1s a person answered stay in the context across a reopen, so the next row of the name still sees them
    "context = excluded.context || jsonb_build_object('answered', coalesce(resolution_queue.context->'answered', "
    "'[]'::jsonb) || CASE WHEN resolution_queue.reviewed_at IS NOT NULL AND resolution_queue.context->>'csr1' "
    f"IS NOT NULL THEN to_jsonb({OLD_KEY}) ELSE '[]'::jsonb END), "
    "status = 'pending', resolved_org_id = NULL, reviewed_by = NULL, reviewed_at = NULL "
    # open again a card the name check rejected alone, or a person answered for another NGO or kind of card
    "WHERE (resolution_queue.status = 'pending' OR resolution_queue.reviewed_at IS NULL "
    "OR resolution_queue.context->>'csr1' IS DISTINCT FROM excluded.context->>'csr1' "
    "OR resolution_queue.context->>'card' IS DISTINCT FROM excluded.context->>'card') "
    "AND excluded.notes IS NOT NULL")
POOL_KEY = csr1_key_sql("coalesce(csr1, '')")  # an NGO with no CSR-1 is the key ''
SIBLING = ("SELECT 1 FROM ngo_pool WHERE name = %s AND id <> %s AND ingest_status IN ('pending', 'running') "
           f"AND {POOL_KEY} = %s LIMIT 1")
# The rows parked behind an answered sibling go back once it will not come to a card again.
RELEASE = ("UPDATE ngo_pool SET last_error = NULL, ingest_status = 'pending', attempts = greatest(attempts - 1, 0), "
           "updated_at = now() WHERE name = %s AND ingest_status = 'needs_review' AND last_error = %s")
PARKED = (CLOSE, OTHER_CSR1, NO_CSR1, WAITING)  # an exit on a card or a turn: no sibling is freed by it


def _context(row: dict[str, Any], card: str) -> str:
    """The card's CSR-1 and kind: an answer covers the NGO of that CSR-1, and a rejection only its own kind."""
    return json.dumps({"pool_ngo_id": row["pool_ngo_id"], "category": row["category"], "csr1": row["csr1"] or "",
                       "card": card})


async def linked(conn: Any, row: dict[str, Any], run_id: int, org_id: int, how: str,
                 score: float | None = None, csr1: str | None = None) -> tuple[str, None]:
    """The NGO is in the Registry: link the funder lines that name it, undoable as one write, and skip the row.
    csr1, when a person said the row is org_id: lines carrying it, which the matcher declines on another CSR-1."""
    async with conn.transaction():
        promotion = await undo.start(conn, None, "link-partners", None)
        await link_lines(conn, [org_id], apply=True)
        if csr1_key(csr1):
            await link_csr1(conn, org_id, csr1)
        await undo.finish(conn, promotion)
    await record_item(conn, run_id, SOURCE, "org", "matched", subject=row["name"], target_table="orgs",
                      target_id=str(org_id), match_method=method(how), match_score=score)
    await queue.finish(conn, row, "skipped", org_id=org_id, spec=NGO)
    return "skipped", None


async def by_name(pool: Any, row: dict[str, Any], match: Match) -> tuple[bool, str]:
    """(rejected, reason): names alone may only reject; anything else waits for a person, its candidate first."""
    known = {"state": row["state"], "csr1": row["csr1"], "address": (row["signals"] or {}).get("address")}
    answer = await identity.name_only(row["name"], [c["id"] for c in match.candidates], pool, "orgs", known)
    if answer is None:
        return False, "identity check: no answer on the name"
    named_one = next((c for c in match.candidates
                      if c["id"] == answer.candidate_id and answer.verdict != "different"), None)
    if named_one:
        match.candidates.sort(key=lambda c: c is not named_one)
    reason = f"identity check: (name only) {answer.verdict}, confidence {answer.confidence:.2f}: {answer.reason}"
    return answer.verdict == "different" and identity.NAME_ONLY_REJECT <= answer.confidence <= 1, reason


async def other_csr1(conn: Any, row: dict[str, Any], run_id: int, reason: str = OTHER_CSR1) -> tuple[str, str]:
    """The org of this name does not hold this CSR-1: a person decides, on a queue card naming that org."""
    match = await resolve_org(conn, row["name"])
    org = await (await conn.execute("SELECT id, name FROM orgs WHERE id = %s", (match.entity_id,))).fetchone()
    await record_item(conn, run_id, SOURCE, "org", "queued", reason=reason, subject=row["name"])
    await conn.execute(QUEUE_ITEM, (row["name"], _context(row, "other_csr1"), json.dumps([dict(org)] if org else []),
                                    f"{reason} (the list gives {row['csr1'] or 'no CSR-1'})", SOURCE))
    await queue.finish(conn, row, "needs_review", error=reason, spec=NGO)
    return "needs_review", reason


async def close_name(pool: Any, conn: Any, row: dict[str, Any], run_id: int) -> tuple[str, str | None] | None:
    """A close name only: the name check, or a person; None when the row is to be researched."""
    match = await resolve_org(conn, row["name"])
    if match.method != "trigram":
        return None
    notes = None
    if match.candidates:
        rejected, notes = await by_name(pool, row, match)
        if rejected:
            await conn.execute(
                "INSERT INTO resolution_queue (raw_name, entity_kind, context, status, notes, source) "
                "VALUES (%s, 'org', %s::jsonb, 'rejected', %s, %s) ON CONFLICT (entity_kind, raw_name, source) "
                "DO UPDATE SET status = excluded.status, notes = excluded.notes",
                (row["name"], _context(row, "close"), notes, SOURCE))
            await conn.execute(REQUEUE_NGO_ROWS, (row["name"],))  # rows of this name parked behind it go back too
            return None
    await record_item(conn, run_id, SOURCE, "org", "queued", reason=CLOSE, subject=row["name"],
                      match_method="trigram", match_score=match.score)
    await conn.execute(QUEUE_ITEM, (row["name"], _context(row, "close"), json.dumps(match.candidates), notes, SOURCE))
    await queue.finish(conn, row, "needs_review", error=CLOSE, spec=NGO)
    return "needs_review", CLOSE


async def process(pool: Any, row: dict[str, Any], research: Research) -> tuple[str, str | None]:
    """(status, error) for one row; the row and its run are updated before this returns."""
    try:
        status, error = await _process(pool, row, research)
    except Exception as exc:  # noqa: BLE001 - as the worker would, so the rows waiting on this one can be released
        error = f"{type(exc).__name__}: {exc}"
        async with pool.connection() as conn:
            status = await queue.fail(conn, row, error, spec=NGO)
    if status != "pending" and error not in PARKED:
        async with pool.connection() as conn:
            await conn.execute(RELEASE, (row["name"], WAITING))
    return status, error


async def _process(pool: Any, row: dict[str, Any], research: Research) -> tuple[str, str | None]:
    async with pool.connection() as conn:
        run_id = await queue.start_run(conn, row, spec=NGO)
        prior = await (await conn.execute(
            "SELECT status, resolved_org_id, context, reviewed_at FROM resolution_queue "
            "WHERE entity_kind = 'org' AND raw_name = %s AND source = %s", (row["name"], SOURCE))).fetchone()
        decided = prior["status"] if prior else "pending"
        ctx = (prior.get("context") or {}) if prior else {}
        key = csr1_key(row["csr1"])
        answered = {csr1_key(k) for k in ctx.get("answered") or []}  # the CSR-1s a person answered for this name
        if prior and prior.get("reviewed_at") and ctx.get("csr1") is not None:
            answered.add(csr1_key(ctx["csr1"]))
            if csr1_key(ctx["csr1"]) != key:  # the card's answer is for another NGO of the name
                if await (await conn.execute(SIBLING, (row["name"], row["id"], csr1_key(ctx["csr1"])))).fetchone():
                    await queue.finish(conn, row, "needs_review", error=WAITING, spec=NGO)
                    return "needs_review", WAITING
                decided = "pending"
        other = bool(answered - {key})  # '' is the answer for an NGO with no CSR-1
        org_id, why = await resolve_partner(conn, row["name"], row["csr1"])
        if org_id and why == "identifier":  # a CSR-1 one org holds outranks a person's answer on the name
            return await linked(conn, row, run_id, org_id, why)
        if decided == "accepted" and prior["resolved_org_id"]:  # a person's answer, kept as an alias
            return await linked(conn, row, run_id, prior["resolved_org_id"], "alias", csr1=row["csr1"])
        if decided == "rejected" and prior.get("reviewed_at") and ctx.get("card") == "other_csr1" \
                and (org_id or why == "org's csr1 differs"):
            await queue.finish(conn, row, "needs_review", error=NOT_THE_NAMESAKE, spec=NGO)  # Scout would merge it
            return "needs_review", NOT_THE_NAMESAKE
        if org_id and other:  # a person answered for another NGO of this name: this one gets its own card
            return await other_csr1(conn, row, run_id, NO_CSR1)
        if org_id:
            return await linked(conn, row, run_id, org_id, why)
        if why == "org's csr1 differs":
            return await other_csr1(conn, row, run_id)
        if decided != "rejected" and why == "proposed only" and (done := await close_name(pool, conn, row, run_id)):
            return done

    summaries = await research(row)
    slugs = [s["slug"] for s in summaries if s.get("slug") and s.get("saved") is not False]
    unsaved = {s["slug"] for s in summaries if s.get("saved") is False} - set(slugs)
    if not slugs and not summaries:  # Scout's change check found nothing new; the earlier research stands
        async with pool.connection() as conn:
            earlier = named(await (await conn.execute(EARLIER, {"name": row["name"]})).fetchall(), row["name"])
        slugs = [earlier[0]["slug"]] if earlier else []
    if HEALTH.down and not slugs:  # researched blind and saved nothing: back to the queue
        error = f"{OUTAGE} {HEALTH.last_error}"[:1000]
        async with pool.connection() as conn:
            if (row.get("last_error") or "").startswith(OUTAGE):
                return await queue.fail(conn, row, error, spec=NGO), error
            await queue.finish(conn, row, "pending", error=error, refund=True, spec=NGO)
        return "pending", error
    if summaries and not slugs:
        raise RuntimeError(f"researchers ran but saved nothing (researchers: {len(summaries)})")
    async with pool.connection() as conn, conn.transaction():
        saved = await (await conn.execute(LATEST, (slugs,))).fetchall()
        if not saved:
            raise RuntimeError(f"research saved no NGO (researchers: {len(summaries)})")
        if unsaved and not named(saved, row["name"]):
            raise RuntimeError(f"{len(unsaved)} researcher(s) saved nothing and none saved is this NGO's")
        await conn.execute(
            "UPDATE entity_research SET run_id = %s "
            "WHERE slug = ANY(%s) AND researched_on = current_date AND run_id IS NULL", (run_id, slugs))
        found = pick(saved, row["name"])
        status, error = verdict(found)
        auto = (found.get("auto_save") or {}) if status == "done" else {}
        org_id = found.get("resolved_org_id") if status == "done" else None
        if status == "done" and not org_id:  # done always names its org; this waits for a person's save
            status = "not_saved"
            error = (f"held for Review: {auto.get('reason')}" if auto.get("outcome") == "held"
                     else f"saved, but not as an NGO: {auto.get('reason')}" if auto.get("outcome") == "saved"
                     else "research saved; not saved to Sangam")
        elif auto.get("outcome") == "held":
            error = f"held for Review: {auto.get('reason')}"
        if auto.get("outcome") == "saved" and org_id:
            await record_item(conn, run_id, SOURCE, "org", "added", subject=row["name"], target_table="orgs",
                              target_id=str(org_id), match_method="none")
        else:
            await record_item(conn, run_id, SOURCE, "org", "queued",
                              reason=error or "research saved; waits for Review", subject=row["name"],
                              target_table="entity_research", target_id=found["slug"], match_method="none")
        await queue.finish(conn, row, status, org_id=org_id, error=error, spec=NGO,
                           research_slug=found["slug"] if status in ("done", "not_saved") else None)
    return status, error
