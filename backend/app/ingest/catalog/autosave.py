"""Scout's automatic save: a new organisation is saved once researched; anything a person must judge waits for Review."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from app.core.config import get_settings
from app.core.security import CallerScope
from app.db.pool import get_pool
from app.ingest.caller import without_private
from app.ingest.catalog import identity
from app.ingest.catalog.matcher import resolve_org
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


def _close_name(asking: Gate, table: str) -> dict[str, Any] | None:
    """The unanswered "is this the same organisation?" item a save would stop on."""
    return next((i for i in asking.asked() if i["case"] == 4 and i["table"] == table and i.get("row")), None)


def _record_of(row: dict[str, Any], table: str) -> Any:
    """The research as the catalog would store it, from public findings only: the model's reason is shown to anyone."""
    public = without_private(row)
    findings = public["findings"] if isinstance(public.get("findings"), list) else []
    return (funder_from if table == "funders" else org_from)(public, findings)


async def _same_or_not(row: dict[str, Any], table: str, item: dict[str, Any]) -> tuple[str | None, dict]:
    """The model's answer to a close name: DIFFERENT from every candidate saves as new; SAME or UNSURE waits."""
    record = _record_of(row, table)
    if record is None:
        return f"might be {item['stored_name']} {item['row']}; a person decides.", {}
    ids = item.get("candidates") or [int(item["row"].rsplit(":", 1)[1].rstrip("]"))]
    verdict, same = await identity.against_all(record.model_dump(), table, ids)
    if verdict.decision == "DIFFERENT":
        return None, {item["id"]: "new"}
    marker = "funder" if table == "funders" else "org"
    if same is not None:
        return f"same as {same['name']} [{marker}:{same['id']}], already in Sangam: {verdict.reason}", {}
    return f"might be {item['stored_name']} {item['row']}; a person decides. {verdict.reason}", {}


def _unsure_parent(held: list[str]) -> str | None:
    """A parent close to a stored name waits for a person; one Sangam lacks is saved without the link (most never arrive)."""
    line = next((h for h in held if h.startswith("parent ") and "decides which" in h), None)
    return f"its parent might be in Sangam under another name; a person decides. ({line})" if line else None


def _unlinked(report: dict[str, Any]) -> str:
    """Says a parent link was skipped, so a saved organisation without one can be found later."""
    held = report.get("held") or []
    return (" Its parent is not in Sangam, so it is saved without the link."
            if any(h.startswith("parent ") and "Research the parent" in h for h in held) else "")


async def _plan(row: dict[str, Any], stub: int | None = None) -> tuple[str | None, dict[str, str], dict[str, Any] | None]:
    """Why a person must look first, else the answers its save needs, else the close-name item the model checks."""
    kind = row.get("entity_kind")
    if kind not in ("funder", "org"):
        return "not recorded as a funder or an NGO.", {}, None
    asking = Gate(plan=True)
    async with get_pool().connection() as conn:
        if kind == "funder":
            plan = await promote(conn, row, gate=asking)
            entity = plan.get("entity")
            if entity is not None and entity.get("id") not in (UNWRITTEN, stub):
                return f"already in Sangam as {entity['name']} [funder:{entity['id']}].", {}, None
            if parent := _unsure_parent(plan.get("held") or []):
                return parent, {}, None
            if entity is not None:
                return None, {}, None
            if item := _close_name(asking, "funders"):
                return None, {}, item
            return " ".join(plan.get("reasons") or ["Sangam could not place this funder."]), {}, None
        match = await org_match(conn, row, asking)
        if match is not None and match.method in MERGEABLE:
            return f"already in Sangam [org:{match.entity_id}].", {}, None
        record = _record_of(row, "orgs")
        parent = record.parent_name if record is not None else None
        if parent and (await resolve_org(conn, parent)).method == "trigram":  # one Sangam lacks saves unlinked
            return f"its parent {parent} might be in Sangam under another name; a person decides.", {}, None
        if match is not None:
            return None, {}, None
        if item := _close_name(asking, "orgs"):
            return None, {}, item
    return "Sangam could not place this NGO.", {}, None


async def _record(row_id: int, outcome: Outcome) -> None:
    async with get_pool().connection() as conn:
        await conn.execute(
            "UPDATE entity_research SET auto_save = jsonb_build_object('outcome', %s::text, 'reason', %s::text, "
            "'at', now()) WHERE id = %s",
            (outcome.outcome, outcome.reason, row_id),
        )


async def autosave(slug: str, caller: CallerScope, *, stub: int | None = None,
                   filed_lifts_floor: bool = False) -> Outcome | None:
    """Save one researched organisation if it is new and fills enough of its profile; None when off or nothing to do.
    `stub` is the placeholder funder a pool row was loaded to fill; `filed_lifts_floor` is the pool's alone."""
    settings = get_settings()
    if not settings.scout_auto_save or caller.user_id is None:
        return None
    rows = await research_rows(get_pool(), slug, caller, vault=True)
    if not rows or (rows[0].get("saved_at") and saved_since_research(rows[0])):
        return None  # this research is already saved, by a person or an earlier pass
    row = rows[0]
    reason, decisions, close = await _plan(row, stub)
    if close is not None:  # asked with no connection held: the model takes seconds
        reason, decisions = await _same_or_not(row, close["table"], close)
    if reason:
        outcome = Outcome("held", reason)
    else:
        try:
            report = (await save_to_catalog(slug, caller, decisions, floor=settings.auto_save_floor,
                                            filed_lifts_floor=filed_lifts_floor))[0]
            outcome = (Outcome("saved", f"saved as {report['entity']['name']}.{_unlinked(report)}") if report.get("entity")
                       else Outcome("held", " ".join(report.get("reasons") or ["nothing was written."])))
        except SaveRefused as exc:
            outcome = Outcome("held", str(exc))
    await _record(row["id"], outcome)
    return outcome

