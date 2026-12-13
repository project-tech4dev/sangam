"""What a staff member would type into Scout for one pooled NGO; a new one saves itself (AutoSave)."""

from __future__ import annotations

from typing import Any

MAX_FUNDERS = 10


def request(row: dict[str, Any]) -> str:
    signals = row["signals"] or {}
    lines = [f"Research the NGO {row['name']}, an Indian organisation funders name as a partner or grantee."]
    if funders := signals.get("funders"):
        more = f", and {len(funders) - MAX_FUNDERS} more" if len(funders) > MAX_FUNDERS else ""
        lines.append(f"Funders that name it: {', '.join(funders[:MAX_FUNDERS])}{more}.")
    if n := signals.get("partner_lines"):
        amount = signals.get("partner_amount_inr_cr")
        lines.append(f"Sangam holds {n} funder lines naming it" + (f", totalling ₹{amount} crore." if amount else "."))
    first, last = signals.get("first_year"), signals.get("last_year")
    if first or last:
        lines.append(f"They run from {first or last} to {last or first}.")
    if row.get("state") or signals.get("address"):
        lines.append(f"Funders give its place as: {', '.join(v for v in (signals.get('address'), row.get('state')) if v)}.")
    if row.get("csr1"):
        lines.append(f"Its CSR-1 registration is {row['csr1']}.")
    if spellings := [s for s in signals.get("spellings") or [] if s != row["name"]]:
        lines.append(f"Funders also spell it: {'; '.join(spellings[:MAX_FUNDERS])}.")
    lines.append("No staff files are chosen for this run: do not call read_source_rows, and a staff file is never a gap.")
    lines.append("Research this one organisation only and report back.")
    return " ".join(lines)
