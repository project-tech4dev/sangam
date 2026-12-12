"""One pair under match-v5: the criteria from rules.py, then the card, summary and actions from templates."""

from __future__ import annotations

from datetime import UTC, date, datetime

from app.matching import rubric
from app.matching.assessment import Match, Reason
from app.matching.rules import Finding, FunderProfile, OrgProfile, Places, checks, judge

TIER_WORDS = {"strong": "A strong fit", "medium": "A medium fit", "weak": "A weak fit"}


def _card(findings: list[Finding], scored: bool) -> list[Reason]:
    if not scored:
        return [Reason(kind="gap", criterion="overlap", text="No shared place or theme earns points")]
    judged = [f for f in findings if f.criterion.points is not None]
    # Any shared place or theme is a reason to look, even when it earns only part of its points.
    fit = [f for f in judged if f.criterion.status == "met" or (f.criterion.code in rubric.OVERLAP and f.criterion.points)]
    fits = sorted(fit, key=lambda f: -f.criterion.points)[:2]
    lost = sorted((f for f in judged if f not in fit and f.criterion.status in ("partial", "fail")),
                  key=lambda f: f.criterion.points - f.criterion.max)[:2]
    gaps = [(f.criterion.code, f.gap) for f in fit if f.gap]
    gaps += [(f.criterion.code, f.line) for f in lost]
    return [*(Reason(kind="fit", criterion=f.criterion.code, text=f.line) for f in fits),
            *(Reason(kind="gap", criterion=code, text=text) for code, text in gaps[:2])]


def _summary(m: Match, org: OrgProfile) -> str:
    if m.score is None:
        return (f"Not scored. No place or theme {org.name} shares with {m.funder_name} earns points, "
                "so there was nothing to judge.")
    s = m.score
    out = [f"{TIER_WORDS[m.tier]} at {s['of_100']}/100 ({s['earned']} of {s['judged_max']} judged points)."]
    if fits := [c.label.lower() for c in m.criteria if c.status == "met"]:
        out.append(f"It fits on {', '.join(fits)}.")
    if lost := [f"{c.label.lower()} ({c.max - c.points} of {c.max})" for c in m.criteria
                if c.status in ("partial", "fail")]:
        out.append(f"Points are lost on {', '.join(lost)}.")
    if unknown := [c.label.lower() for c in m.criteria if c.status == "unknown"]:
        out.append(f"Not judged, so left out rather than scored as zero: {', '.join(unknown)}.")
    if m.checks:
        out.append(f"Checks on record: {'; '.join(c.text for c in m.checks)}; these do not change the score.")
    if rubric.held_back(s["of_100"], s["judged_max"]):
        out.append(f"Judged on {s['judged_max']} of {rubric.TOTAL} points: too little recorded to call it strong.")
    return " ".join(out)


def _unjudged(criteria) -> list[str]:
    """A line per criterion Sangam could not judge: filling the gap lets it count, either way."""
    return [f"{c.note[0].upper()}{c.note[1:]}: once recorded, {c.label.lower()} ({c.max} points) can be judged."
            for c in criteria if c.points is None]


def _look(org, funder, criteria) -> str | None:
    """Theme fits, but nothing records where an unfiled funder works: worth a person checking its site."""
    if funder.filed or funder.scanned or funder.location_ids or funder.spend_places:
        return None
    return "place_unknown" if criteria[0].status == "met" and criteria[0].code == "theme" else None


def match(org: OrgProfile, funder: FunderProfile, places: Places, *, today: date | None = None) -> Match:
    today = today or datetime.now(UTC).date()
    findings = judge(org, funder, places, today=today)
    found, bars = checks(org, funder, today=today)
    criteria = [f.criterion for f in findings]
    scored = rubric.score({c.code: c.points for c in criteria}) is not None
    not_judged = [f"{c.label}: {c.note}." for c in criteria if c.points is None]
    not_judged += [n for f in findings for n in f.not_judged] + bars
    m = Match(
        org_id=org.id, funder_id=funder.id, funder_name=funder.name, funder_type=funder.funder_type,
        criteria=criteria, card=_card(findings, scored), summary="", not_judged=not_judged,
        improve=[*(i for f in findings for i in f.improve), *_unjudged(criteria)] if scored else [],
        checks=found, look=_look(org, funder, criteria),
    )
    m.summary = _summary(m, org)
    return m
