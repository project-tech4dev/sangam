"""Scout's automatic save: a new organisation is saved once researched; anything a person must judge waits for Review."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from app.core.config import get_settings
from app.core.security import CallerScope
from app.db.pool import get_pool
from app.ingest.catalog import identity
from app.ingest.catalog.promote import org_match, promote
from app.ingest.catalog.promote_records import MERGEABLE, funder_from, org_from
from app.ingest.catalog.save import SaveRefused, research_rows, save_to_catalog, saved_since_research
from app.ingest.catalog.writer import UNWRITTEN, Gate


@dataclass(frozen=True)
class Outcome:
    outcome: Literal["saved", "held"]
    reason: str

    def line(self) -> str:
        """What the supervisor is told, so its report says what happened."""
        return "Saved to Sangam automatically." if self.outcome == "saved" else f"Held for Review: {self.reason}"


STORED = {
    "funders": "SELECT f.name, f.cin, f.website, f.registered_address, f.aliases, p.name AS parent_name "
               "FROM funders f LEFT JOIN funders p ON p.id = f.parent_id WHERE f.id = %s",
    "orgs": "SELECT o.name, o.website, o.registered_address, o.aliases, p.name AS parent_name, "
            "(SELECT jsonb_object_agg(i.id_type, i.id_value) FROM org_identifiers i WHERE i.org_id = o.id) AS identifiers "
            "FROM orgs o LEFT JOIN orgs p ON p.id = o.parent_id WHERE o.id = %s",
}


def _close_name(asking: Gate, table: str) -> dict[str, Any] | None:
    """The unanswered "is this the same organisation?" item a save would stop on."""
    return next((i for i in asking.asked() if i["case"] == 4 and i["table"] == table and i.get("row")), None)


async def _same_or_not(conn: Any, row: dict[str, Any], table: str, item: dict[str, Any]) -> tuple[str | None, dict]:
    """The model's answer to a close name: DIFFERENT saves as new; SAME or UNSURE waits for a person."""
    findings = row["findings"] if isinstance(row.get("findings"), list) else []
    record = (funder_from if table == "funders" else org_from)(row, findings)
    stored_id = int(item["row"].rsplit(":", 1)[1].rstrip("]"))
    stored = await (await conn.execute(STORED[table], (stored_id,))).fetchone()
    if record is None or stored is None:
        return f"might be {item['stored_name']} {item['row']}; a person decides.", {}
    verdict = await identity.decide(record.model_dump(), dict(stored))
    if verdict.decision == "DIFFERENT":
        return None, {item["id"]: "new"}
    if verdict.decision == "SAME":
        return f"same as {item['stored_name']} {item['row']}, already in Sangam: {verdict.reason}", {}
    return f"might be {item['stored_name']} {item['row']}; a person decides. {verdict.reason}", {}


async def _plan(row: dict[str, Any]) -> tuple[str | None, dict[str, str]]:
    """Why a person must look at this research first, or None and the answers its save needs."""
    kind = row.get("entity_kind")
    if kind not in ("funder", "org"):
        return "not recorded as a funder or an NGO.", {}
    asking = Gate(plan=True)
    async with get_pool().connection() as conn:
        if kind == "funder":
            plan = await promote(conn, row, gate=asking)
            entity = plan.get("entity")
            if entity is not None:
                held = entity.get("id") != UNWRITTEN
                return (f"already in Sangam as {entity['name']} [funder:{entity['id']}]." if held else None), {}
            if item := _close_name(asking, "funders"):
                return await _same_or_not(conn, row, "funders", item)
            return " ".join(plan.get("reasons") or ["Sangam could not place this funder."]), {}
        match = await org_match(conn, row, asking)
        if match is not None:
            return (f"already in Sangam [org:{match.entity_id}]." if match.method in MERGEABLE else None), {}
        if item := _close_name(asking, "orgs"):
            return await _same_or_not(conn, row, "orgs", item)
    return "Sangam could not place this NGO.", {}


async def _record(row_id: int, outcome: Outcome) -> None:
    async with get_pool().connection() as conn:
        await conn.execute(
            "UPDATE entity_research SET auto_save = jsonb_build_object('outcome', %s::text, 'reason', %s::text, "
            "'at', now()) WHERE id = %s",
            (outcome.outcome, outcome.reason, row_id),
        )


async def autosave(slug: str, caller: CallerScope) -> Outcome | None:
    """Save one researched organisation if it is new and fills enough of its profile; None when off or nothing to do."""
    settings = get_settings()
    if not settings.scout_auto_save or caller.user_id is None:
        return None
    rows = await research_rows(get_pool(), slug, caller, vault=True)
    if not rows or (rows[0].get("saved_at") and saved_since_research(rows[0])):
        return None  # this research is already saved, by a person or an earlier pass
    row = rows[0]
    reason, decisions = await _plan(row)
    if reason:
        outcome = Outcome("held", reason)
    else:
        try:
            report = (await save_to_catalog(slug, caller, decisions, floor=settings.auto_save_floor))[0]
            outcome = (Outcome("saved", f"saved as {report['entity']['name']}.") if report.get("entity")
                       else Outcome("held", " ".join(report.get("reasons") or ["nothing was written."])))
        except SaveRefused as exc:
            outcome = Outcome("held", str(exc))
    await _record(row["id"], outcome)
    return outcome

