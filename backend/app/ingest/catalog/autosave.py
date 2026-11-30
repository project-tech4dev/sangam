"""Scout's automatic save: a new organisation is saved once researched; anything a person must judge waits for Review."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from app.core.config import get_settings
from app.core.security import CallerScope
from app.db.pool import get_pool
from app.ingest.catalog.promote import org_match, promote
from app.ingest.catalog.promote_records import MERGEABLE
from app.ingest.catalog.save import SaveRefused, research_rows, save_to_catalog, saved_since_research
from app.ingest.catalog.writer import UNWRITTEN, Gate


@dataclass(frozen=True)
class Outcome:
    outcome: Literal["saved", "held"]
    reason: str

    def line(self) -> str:
        """What the supervisor is told, so its report says what happened."""
        return "Saved to Sangam automatically." if self.outcome == "saved" else f"Held for Review: {self.reason}"


async def _held_by(row: dict[str, Any]) -> str | None:
    """Why a person must look at this research before it is saved, or None for a new organisation."""
    kind = row.get("entity_kind")
    if kind not in ("funder", "org"):
        return "not recorded as a funder or an NGO."
    async with get_pool().connection() as conn:
        if kind == "funder":
            plan = await promote(conn, row, gate=Gate(plan=True))
            entity = plan.get("entity")
            if entity is None:
                return " ".join(plan.get("reasons") or ["Sangam could not place this funder."])
            return None if entity.get("id") == UNWRITTEN else f"already in Sangam as {entity['name']} [funder:{entity['id']}]."
        asking = Gate(plan=True)
        match = await org_match(conn, row, asking)
    if match is None:
        close = ", ".join(i["stored_name"] for i in asking.asked() if i.get("stored_name"))
        return f"might be {close}; a person decides." if close else "Sangam could not place this NGO."
    return f"already in Sangam [org:{match.entity_id}]." if match.method in MERGEABLE else None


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
    if reason := await _held_by(row):
        outcome = Outcome("held", reason)
    else:
        try:
            report = (await save_to_catalog(slug, caller, {}, floor=settings.auto_save_floor))[0]
            outcome = (Outcome("saved", f"saved as {report['entity']['name']}.") if report.get("entity")
                       else Outcome("held", " ".join(report.get("reasons") or ["nothing was written."])))
        except SaveRefused as exc:
            outcome = Outcome("held", str(exc))
    await _record(row["id"], outcome)
    return outcome

