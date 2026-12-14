"""match-v5: the criteria, their points and the arithmetic. rules.py judges; this only counts.

Pure: no pool, no async, no settings, no pydantic.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date
from typing import Literal

RUBRIC_VERSION = "match-v5"

Status = Literal["met", "partial", "fail", "unknown"]
Tier = Literal["strong", "medium", "weak", "not_scored"]

# code -> (label, max points), in the order every match is read.
CRITERIA: dict[str, tuple[str, int]] = {
    "theme": ("Theme alignment", 35),
    "geography": ("Geography", 30),
    "population": ("Target population", 5),
    "relationship": ("Relationship", 10),
    "funding_size": ("Funding size", 15),
    "capacity": ("Funder capacity", 5),
}
TOTAL = sum(m for _, m in CRITERIA.values())
# Without a shared place or theme there is nothing to score on.
OVERLAP = ("theme", "geography")

MET_SHARE = 0.8
STRONG, MEDIUM = 75, 55
# Below this many judged points a score is too thinly recorded to call strong.
STRONG_MIN_JUDGED = 65

# Theme points by the finest grain shared, finest first. A clause alone is coarse: ii is all of education and livelihoods.
THEME = {"sub_theme": 35, "theme": 17, "clause": 11, "domain": 5}
THEME_NO_PROGRAMME = 21
# Focus scales theme points: (least share of tagged spend, multiplier), else FOCUS_LOW.
FOCUS = ((0.20, 1.0), (0.05, 0.6))
FOCUS_LOW = 0.3
# With no tagged spend, breadth decides: (most sub-themes, multiplier), else BREADTH_WIDE.
BREADTH = ((5, 1.0), (12, 0.8))
BREADTH_WIDE = 0.6
GEOGRAPHY = {"district": 30, "india": 5, "region": 5}
# A shared state: (most states the org works in, points), else GEOGRAPHY_STATE_WIDE.
GEOGRAPHY_STATE = ((3, 24), (8, 18))
GEOGRAPHY_STATE_WIDE = 12
# A shared place counts by its share of the funder's placed spend, so a token project earns nothing.
GEO_DISTRICT_SHARE = ((0.25, 30), (0.10, 18), (0.02, 9))
GEO_STATE_SHARE = ((0.50, 1.0), (0.20, 0.6), (0.05, 0.3))
PAN_INDIA_SHARE = 0.20
# Stated places with no spend figures: discounted, and more so the more states they name.
STATED_ONLY = 0.6
STATED_BREADTH = ((3, 1.0), (8, 0.6))
STATED_BREADTH_WIDE = 0.3
RELATIONSHIP_UNCONFIRMED = 5
FUNDING_STRETCH = 2  # a smallest grant up to this many times the org's income is partial
FUNDING_PARTIAL = 8
CAPACITY_YEARS = 3
CAPACITY_PARTIAL = 3


def maximum(code: str) -> int:
    return CRITERIA[code][1]


def pct(share: float) -> str:
    """A share in whole percent; one above 0 that rounds to "0%" reads "under 1%"."""
    words = f"{share:.0%}"
    return "under 1%" if share > 0 and words == "0%" else words


def cut_pct(cut: float) -> str:
    """A cut-off at its own precision: 0.025 reads "2.5%"."""
    return f"{cut * 100:g}%"


def focus(share: float | None, sub_themes: int) -> tuple[float, str]:
    """The theme multiplier and its words: the shared share of tagged spend, or the funder's breadth without one."""
    if share is None:
        return next((m for most, m in BREADTH if sub_themes <= most), BREADTH_WIDE), f"tagged with {sub_themes} sub-themes"
    return next((m for least, m in FOCUS if share >= least), FOCUS_LOW), f"{pct(share)} of its recorded spend"


def state_points(n_states: int) -> int:
    return next((p for most, p in GEOGRAPHY_STATE if n_states <= most), GEOGRAPHY_STATE_WIDE)


def district_share_points(share: float) -> int:
    return next((p for least, p in GEO_DISTRICT_SHARE if share >= least), 0)


def state_share_points(share: float, n_org_states: int) -> int:
    mult = next((m for least, m in GEO_STATE_SHARE if share >= least), 0)
    return round(state_points(n_org_states) * mult)


def breadth(n_states: int) -> float:
    return next((m for most, m in STATED_BREADTH if n_states <= most), STATED_BREADTH_WIDE)


def stated_only(points: int, n_states: int) -> int:
    return round(points * STATED_ONLY * breadth(n_states))


def status_for(points: int | None, max_points: int) -> Status:
    if points is None:
        return "unknown"
    if points >= MET_SHARE * max_points:
        return "met"
    return "partial" if points > 0 else "fail"


def score(points: Mapping[str, int | None]) -> dict[str, int] | None:
    """earned, judged_max and of_100; None when no place or theme is shared. Unknown is left out, never zero."""
    if not any(points.get(c) for c in OVERLAP):
        return None
    judged = {c: p for c, p in points.items() if p is not None}
    earned, judged_max = sum(judged.values()), sum(maximum(c) for c in judged)
    return {"earned": earned, "judged_max": judged_max, "of_100": round(100 * earned / judged_max)}


def held_back(of_100: int | None, judged_max: int | None) -> bool:
    """A strong score on too few judged points; judged_max None (a v2 row) is never held back."""
    return of_100 is not None and of_100 >= STRONG and judged_max is not None and judged_max < STRONG_MIN_JUDGED


def tier(of_100: int | None, judged_max: int | None = None) -> Tier:
    if of_100 is None:
        return "not_scored"
    if held_back(of_100, judged_max):
        return "medium"
    return "strong" if of_100 >= STRONG else "medium" if of_100 >= MEDIUM else "weak"


def fy_start(text: str | None) -> int | None:
    """'FY2023-24' -> 2023."""
    m = re.search(r"(\d{4})", text or "")
    return int(m.group(1)) if m else None


def current_fy(today: date) -> int:
    # India's fiscal year starts on 1 April.
    return today.year if today.month >= 4 else today.year - 1


def capacity_window(today: date) -> range:
    """The last CAPACITY_YEARS completed fiscal years, as start years."""
    now = current_fy(today)
    return range(now - CAPACITY_YEARS, now)
