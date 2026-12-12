"""match-v5 arithmetic: unknown is left out, never zero; no shared place or theme is no score."""

from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from app.matching import rubric
from app.matching.assessment import Criterion

SPEC_EXAMPLE = {"theme": 22, "geography": 12, "population": 4, "relationship": 0, "funding_size": None, "capacity": 5}


def test_maxima_and_score():
    assert {c: m for c, (_, m) in rubric.CRITERIA.items()} == {
        "theme": 35, "geography": 30, "population": 5, "relationship": 10, "funding_size": 15, "capacity": 5}
    assert rubric.TOTAL == 100 and rubric.RUBRIC_VERSION == "match-v5"
    # An unknown criterion is left out of the total, never scored zero.
    assert rubric.score(SPEC_EXAMPLE) == {"earned": 43, "judged_max": 85, "of_100": 51}
    only_theme = dict.fromkeys(rubric.CRITERIA, None) | {"theme": 35}
    assert rubric.score(only_theme) == {"earned": 35, "judged_max": 35, "of_100": 100}
    # No shared place or theme is no score.
    assert rubric.score(SPEC_EXAMPLE | {"theme": None, "geography": None}) is None
    assert rubric.score(SPEC_EXAMPLE | {"theme": 0, "geography": 0}) is None


@pytest.mark.parametrize(("of_100", "judged", "tier", "held"), [
    (75, None, "strong", False), (74, None, "medium", False), (55, None, "medium", False),
    (54, None, "weak", False), (0, None, "weak", False), (None, None, "not_scored", False),
    (88, 70, "strong", False), (88, 65, "strong", False), (88, 64, "medium", True),
    (75, 64, "medium", True), (74, 10, "medium", False), (60, 30, "medium", False), (54, 70, "weak", False),
])
def test_tier_and_held_back(of_100, judged, tier, held):
    assert rubric.tier(of_100, judged) == tier
    assert rubric.held_back(of_100, judged) is held


def test_status_and_state_points():
    assert [rubric.status_for(p, 15) for p in (15, 12, 11, 0, None)] == ["met", "met", "partial", "fail", "unknown"]
    assert [rubric.state_points(n) for n in (1, 3, 4, 8, 9)] == [24, 24, 18, 18, 12]


def test_focus():
    cases = [(0.20, 99, 1.0), (0.19, 0, 0.6), (0.05, 0, 0.6), (0.049, 0, 0.3),
             (None, 5, 1.0), (None, 6, 0.8), (None, 12, 0.8), (None, 13, 0.6), (None, 0, 1.0)]
    assert [rubric.focus(share, n)[0] for share, n, _ in cases] == [m for _, _, m in cases]
    assert rubric.focus(0.34, 0)[1] == "34% of its recorded spend"
    assert rubric.focus(0.003, 0)[1] == "under 1% of its recorded spend"
    assert rubric.focus(None, 9)[1] == "tagged with 9 sub-themes"


@pytest.mark.parametrize(("share", "words"), [(0.0, "0%"), (0.003, "under 1%"), (0.005, "under 1%"), (0.346, "35%")])
def test_pct(share, words):
    assert rubric.pct(share) == words


@pytest.mark.parametrize(("cut", "words"), [(0.02, "2%"), (0.05, "5%"), (0.025, "2.5%"), (0.004, "0.4%")])
def test_cut_pct(cut, words):
    assert rubric.cut_pct(cut) == words


def test_fiscal_years_and_capacity_window():
    assert rubric.fy_start("FY2023-24") == 2023 and rubric.fy_start(None) is None
    assert list(rubric.capacity_window(date(2026, 10, 10))) == [2023, 2024, 2025]
    assert list(rubric.capacity_window(date(2026, 3, 31))) == [2022, 2023, 2024]


def test_a_judged_criterion_must_cite_except_an_absent_relationship():
    with pytest.raises(ValidationError):
        Criterion(code="theme", points=25, note="shared", cites=[])
    assert Criterion(code="relationship", points=0, note="none recorded").status == "fail"
    with pytest.raises(ValidationError):
        Criterion(code="capacity", points=6, note="too many", cites=["[activity:1]"])


@pytest.mark.parametrize("share,points", [(0.4, 30), (0.25, 30), (0.15, 18), (0.10, 18), (0.05, 9), (0.02, 9), (0.01, 0)])
def test_a_shared_district_earns_by_its_share_of_spend(share, points):
    assert rubric.district_share_points(share) == points


@pytest.mark.parametrize("share,mult", [(0.6, 1.0), (0.5, 1.0), (0.3, 0.6), (0.05, 0.3), (0.03, 0)])
def test_a_shared_state_scales_the_org_spread_points_by_its_share(share, mult):
    assert rubric.state_share_points(share, 3) == round(rubric.state_points(3) * mult)


@pytest.mark.parametrize("n,points", [(2, 18), (3, 18), (8, 11), (12, 5)])
def test_stated_places_alone_earn_a_discount_that_grows_with_breadth(n, points):
    assert rubric.stated_only(30, n) == points
