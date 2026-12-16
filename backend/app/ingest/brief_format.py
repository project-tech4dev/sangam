"""How a brief prints a finding's money, place and parts, and which copy of a fact is strongest."""

from __future__ import annotations

from typing import Any

from app.ingest.research.finding_types import to_inr


def crore(value: Any) -> str:
    """INR is what we store; crore is what a reader thinks in."""
    try:
        n = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"₹{n / 10_000_000:,.2f} cr" if n >= 10_000_000 else f"₹{n:,.0f}"


def foreign_text(m: dict[str, Any] | None) -> str | None:
    """A foreign Money as the source printed it with its currency; None for anything else."""
    if not m or m.get("currency", "INR") == "INR" or not m.get("text"):
        return None
    return f"{m['text']} ({m['currency']})"


def money(m: dict[str, Any] | None) -> str | None:
    """A Money finding, printed as the source wrote it and as INR."""
    inr = to_inr(m)
    if inr is None:
        return foreign_text(m)
    return f"{crore(inr)} ({m['text']})"


def place(f: dict[str, Any]) -> str | None:
    bits = [b for b in (f.get("district"), f.get("state")) if b]
    return ", ".join(bits) or None


def join(*bits: Any) -> str:
    return " · ".join(str(b) for b in bits if b)


_TIER = {"evidenced": 2, "claimed": 1}
_CONFIDENCE = {"high": 3, "medium": 2, "low": 1}


def strength(group: list[dict[str, Any]]) -> tuple[bool, int, int]:
    # A filing or the funder's own word beats a third party's, whatever either claims for itself.
    return max((f.get("source_class") != 3, _TIER.get(f.get("evidence_tier"), 1), _CONFIDENCE.get(f.get("confidence"), 0))
               for f in group)


def strongest_source(copies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_source: dict[Any, list[dict[str, Any]]] = {}
    for f in copies:
        by_source.setdefault(f.get("source_url"), []).append(f)
    return max(by_source.values(), key=strength)
