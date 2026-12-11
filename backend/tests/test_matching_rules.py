"""Each match-v5 criterion from fixed profiles, and the pair's card and score."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.matching import rubric
from app.matching.match import match
from app.matching.rules import (
    FunderProfile,
    Identifier,
    Location,
    OrgProfile,
    PartnerLine,
    Places,
    Program,
    Themes,
    capacity,
    checks,
    funding_size,
    geography,
    judge,
    relationship,
    theme,
)
from app.repositories.matching import Taxonomy

TODAY = date(2026, 10, 10)
PLACES = Places([
    Location(1, "country", "India", None),
    Location(2, "state", "Assam", 1),
    Location(3, "district", "Udalguri", 2),
    Location(4, "district", "Baksa", 2),
    Location(5, "state", "Bihar", 1),
])


def held(status="registered", evidence="evidenced", source="registry", valid_until=None) -> Identifier:
    return Identifier(status, "X123", True, valid_until, evidence, source)


def themes(themes=(), clauses=(), domains=(), sub_themes=()) -> Themes:
    return Themes(frozenset(themes), frozenset(clauses), frozenset(domains), frozenset(sub_themes))


# A sub-theme as the repository expands it: its theme, its domain and its Schedule VII clauses.
SHG = themes({"theme-shg-empowerment"}, {"csr-education-and-livelihoods", "csr-gender-equality-and-inequality"},
             {"domain-livelihoods"}, {"sub_theme-institution-building"})
LABELS = {"sub_theme-institution-building": "Institution building", "theme-shg-empowerment": "Economic empowerment of SHGs",
          "csr-education-and-livelihoods": "Education and livelihoods", "domain-livelihoods": "Livelihoods"}


def org(**kw) -> OrgProfile:
    base = {"id": 9, "name": "KABIL", "location_ids": {3}, "themes": SHG, "labels": LABELS,
            "programs": [Program(12, "Women's collectives", SHG)]}
    return OrgProfile(**(base | kw))


def funder(**kw) -> FunderProfile:
    base = {"id": 7, "name": "HDFC Bank Parivartan", "funder_type": "csr_company", "india_csr": True,
            "location_ids": {3}, "themes": SHG}
    return FunderProfile(**(base | kw))


def points(finding):
    return finding.criterion.points, finding.criterion.status


class TestTheme:
    def test_shared_sub_theme_with_a_programme_in_it_is_full(self):
        f = theme(org(), funder())
        assert points(f) == (35, "met")
        assert f.line == "Shared sub-theme: Institution building"

    def test_shared_sub_theme_without_a_programme_is_capped_and_says_what_to_do(self):
        f = theme(org(programs=[]), funder())
        assert points(f) == (21, "partial")
        assert "up to 14 points" in f.improve[0]

    def test_both_tagged_nothing_shared_fails_and_one_side_untagged_is_unknown(self):
        health = themes({"theme-mch-nutrition"}, {"csr-hunger-poverty-health"}, {"domain-health"})
        assert points(theme(org(), funder(themes=health))) == (0, "fail")
        assert points(theme(org(themes=Themes()), funder())) == (None, "unknown")

    def test_theme_v3_shared_parent_theme_only(self):
        f = theme(org(), funder(themes=themes({"theme-shg-empowerment"}, (), {"domain-livelihoods"})))
        assert points(f) == (17, "partial")
        assert f.line == "Shared theme: Economic empowerment of SHGs"

    def test_theme_v3_shared_clause_only(self):
        f = theme(org(), funder(themes=themes((), {"csr-education-and-livelihoods"})))
        assert points(f) == (11, "partial")
        assert f.line == "Same Schedule VII clause: Education and livelihoods"

    def test_theme_v3_shared_domain_only(self):
        f = theme(org(), funder(themes=themes((), (), {"domain-livelihoods"})))
        assert points(f) == (5, "partial")
        assert f.improve == []

    def test_others_is_never_a_shared_area_and_alone_is_not_recorded(self):
        others = themes((), (), {"domain-others"})
        assert points(theme(org(themes=SHG | others), funder(themes=others))) == (None, "unknown")
        gbv = themes({"theme-gender-rights"}, (), {"domain-others"}, {"sub_theme-gender-based-violence"})
        assert points(theme(org(themes=gbv), funder(themes=others | themes({"theme-mch-nutrition"})))) == (0, "fail")

    def test_untagged_programmes_cap_a_shared_sub_theme(self):
        f = theme(org(programs=[Program(12, "Women's collectives")]), funder())
        assert points(f) == (21, "partial")
        assert "not tagged with a theme" in f.criterion.note

    def test_theme_v3_focus_by_share_of_spend(self):
        def with_share(pct):
            return funder(spend_lines=[(Decimal(pct), SHG)], tagged_spend=Decimal(100))
        f = theme(org(), with_share(10))
        assert points(f) == (21, "partial")
        assert "10% of its recorded spend" in f.criterion.note
        assert points(theme(org(), with_share(2))) == (10, "partial")

    def test_theme_v3_clause_spend_counts_toward_the_share(self):
        line = (Decimal(30), themes((), {"csr-education-and-livelihoods"}))
        assert points(theme(org(), funder(spend_lines=[line], tagged_spend=Decimal(100)))) == (35, "met")

    def test_theme_v3_spend_counts_at_the_shared_grain(self):
        # Only the clause is shared, so a line tagged with another theme under that clause still counts.
        org_side = themes({"theme-a"}, {"csr-x"}, (), {"sub_theme-a"})
        line = (Decimal(30), themes({"theme-b"}, {"csr-x"}, (), {"sub_theme-b"}))
        f = theme(org(themes=org_side, programs=[Program(1, "P", org_side)]),
                  funder(themes=themes({"theme-b"}, {"csr-x"}, (), {"sub_theme-b"}), spend_lines=[line],
                         tagged_spend=Decimal(100)))
        assert "30% of its recorded spend" in f.criterion.note

    def test_theme_v3_a_line_tagged_at_the_parent_theme_counts_for_a_shared_sub_theme(self):
        # More detail on the funder must never lower its score: the parent-theme line is spend on the sub-theme's theme.
        line = (Decimal(30), themes({"theme-shg-empowerment"}, {"csr-education-and-livelihoods"}, {"domain-livelihoods"}))
        f = theme(org(), funder(spend_lines=[line], tagged_spend=Decimal(100)))
        assert points(f) == (35, "met")
        assert "30% of its recorded spend" in f.criterion.note

    def test_theme_v3_breadth_when_nothing_is_tagged_with_spend(self):
        f = theme(org(), funder(sub_theme_count=13))
        assert points(f) == (21, "partial")
        assert "13 sub-themes" in f.criterion.note

    def test_theme_v3_spend_lines_without_tags_leave_breadth_to_decide(self):
        assert points(theme(org(), funder(sub_theme_count=3, tagged_spend=Decimal(0)))) == (35, "met")

    def test_theme_v3_no_programme_in_the_sub_theme_caps_at_21(self):
        other = themes({"theme-other"}, (), (), {"sub_theme-other"})
        f = theme(org(programs=[Program(12, "Other", other)]),
                  funder(spend_lines=[(Decimal(30), SHG)], tagged_spend=Decimal(100)))
        assert points(f) == (21, "partial")
        assert f.improve == ["Record a programme in Institution building (up to 14 points)."]


# Udalguri and Baksa in Assam, Patna in Bihar, Kochi in Kerala; Odisha has no district here.
V4 = Places([
    Location(1, "country", "India", None),
    Location(2, "state", "Assam", 1), Location(3, "district", "Udalguri", 2), Location(4, "district", "Baksa", 2),
    Location(5, "state", "Bihar", 1), Location(6, "district", "Patna", 5),
    Location(7, "state", "Odisha", 1),
    Location(8, "state", "Kerala", 1), Location(9, "district", "Kochi", 8),
])


def spent(*lines) -> FunderProfile:
    """A funder judged on spend alone: (amount, location_id, state_location_id) lines."""
    return funder(location_ids=set(), filed=True, spend_places=[(Decimal(a), loc, st) for a, loc, st in lines])


class TestGeography:
    @pytest.mark.parametrize(("pct", "pts"), [(1, 0), (5, 9), (15, 18), (40, 30)])
    def test_a_shared_district_counts_by_its_share_of_spend(self, pct, pts):
        f = geography(org(), spent((pct, 3, 2), (100 - pct, 9, 8)), V4)
        assert f.criterion.points == pts
        shown = f"{pct}%" if pts else "under 2%"
        assert f.criterion.note.startswith(f"shared district: Udalguri; {shown} of its recorded spend")

    def test_a_token_district_stays_visible_at_zero(self):
        f = geography(org(), spent((1, 3, 2), (99, 9, 8)), V4)
        assert points(f) == (0, "fail")
        assert f.line == "Both work in Udalguri; under 2% of its recorded spend"

    @pytest.mark.parametrize("share", [3, 5, 18])  # per mille: 0.3%, exactly 0.5%, 1.8% that rounds to 2%
    def test_a_share_under_the_cut_off_never_reads_at_or_over_it(self, share):
        f = geography(org(), spent((share, 3, 2), (1000 - share, 9, 8)), V4)
        assert f.criterion.note.startswith("shared district: Udalguri; under 2% of its recorded spend")

    def test_a_state_just_under_its_cut_off_reads_under_it(self):
        f = geography(org(location_ids={3, 5, 7}), spent((47, 4, 2), (953, 9, 8)), V4)
        assert f.criterion.note.startswith("shared state: Assam; under 5% of its recorded spend")

    def test_a_state_over_its_cut_off_shows_its_share_even_at_zero_points(self, monkeypatch):
        monkeypatch.setattr(rubric, "GEO_STATE_SHARE", ((0.50, 1.0), (0.20, 0.6), (0.05, 0.01)))
        f = geography(org(location_ids={3, 5, 7}), spent((6, 4, 2), (94, 9, 8)), V4)
        assert f.criterion.note.startswith("shared state: Assam; 6% of its recorded spend")

    @pytest.mark.parametrize(("cut", "words"), [(0.03, "under 3%"), (0.025, "under 2.5%")])
    def test_the_under_line_follows_the_rubric(self, monkeypatch, cut, words):
        monkeypatch.setattr(rubric, "GEO_DISTRICT_SHARE", ((0.25, 30), (0.10, 18), (cut, 9)))
        f = geography(org(), spent((2, 3, 2), (98, 9, 8)), V4)
        assert f.line == f"Both work in Udalguri; {words} of its recorded spend"

    @pytest.mark.parametrize(("pct", "pts"), [(60, 24), (30, 14), (3, 0)])
    def test_a_shared_state_counts_by_its_share_of_spend(self, pct, pts):
        three_states = org(location_ids={3, 5, 7})
        f = geography(three_states, spent((pct, 4, 2), (100 - pct, 9, 8)), V4)
        assert f.criterion.points == pts
        assert f.criterion.note.startswith("shared state: Assam")

    def test_a_district_line_counts_toward_its_state_and_the_better_wins(self):
        # 1% in Udalguri earns nothing, but 60% in Assam earns the state's points.
        f = geography(org(), spent((1, 3, 2), (59, 4, 2), (40, 9, 8)), V4)
        assert f.criterion.points == 24
        assert f.line == "Assam is one of its states"

    def test_a_stated_priority_keeps_full_points_whatever_the_spend(self):
        f = geography(org(), funder(filed=True, location_ids={3}, priority_ids={3}, spend_places=[(Decimal(100), 9, 8)]), V4)
        assert points(f) == (30, "met")
        assert f.criterion.note == "stated priority, shared district: Udalguri"

    def test_stated_places_are_not_read_once_there_is_spend(self):
        f = geography(org(), funder(filed=True, location_ids={3}, spend_places=[(Decimal(100), 9, 8)]), V4)
        assert points(f) == (0, "fail")
        assert f.line == "No shared place recorded"

    def test_a_funder_with_no_place_at_all_scores_zero(self):
        f = geography(org(), funder(location_ids=set()), V4)
        assert points(f) == (0, "fail")
        assert f.line == "Location not recorded"
        assert f.criterion.cites == ["[org:9]", "[funder:7]"]

    @pytest.mark.parametrize(("pct", "pts"), [(30, 5), (10, 0)])
    def test_pan_india_counts_only_as_a_large_share(self, pct, pts):
        f = geography(org(), spent((pct, 1, None), (100 - pct, 9, 8)), V4)
        assert f.criterion.points == pts
        if pts:
            assert f.line == "Gives across India: 30% of its recorded spend is not tied to a state"

    def test_pan_india_is_in_the_total_a_state_is_a_share_of(self):
        # 30% in Assam (one org state: 24 × 0.6) beats PAN India's 5.
        f = geography(org(), spent((30, 4, 2), (70, 1, None)), V4)
        assert f.criterion.points == 14

    def test_without_spend_stated_places_are_discounted_by_breadth(self):
        f = geography(org(), funder(location_ids={3, 6}, filed=True), V4)
        assert points(f) == (18, "partial")
        assert f.line == "Both work in Udalguri (no spend figures recorded; read from 2 stated places)"
        wide = Places([Location(1, "country", "India", None), Location(2, "state", "Assam", 1),
                       Location(3, "district", "Udalguri", 2)]
                      + [Location(10 + i, "state", f"S{i}", 1) for i in range(11)])
        assert geography(org(), funder(location_ids={3} | {10 + i for i in range(11)}, filed=True), wide).criterion.points == 5

    def test_spend_all_across_india_leaves_stated_places_read_at_the_discount(self):
        f = geography(org(), funder(filed=True, location_ids={3}, spend_places=[(Decimal(100), 1, None)]), V4)
        assert points(f) == (18, "partial")
        assert f.line == "Both work in Udalguri (no spend tied to a state; read from 1 stated place)"

    def test_breadth_counts_stated_places_not_priorities(self):
        f = geography(org(), funder(location_ids={3, 6, 9}, priority_ids={6, 9}, filed=True), V4)
        assert f.line == "Both work in Udalguri (no spend figures recorded; read from 1 stated place)"

    def test_without_spend_a_stated_state_india_and_region(self):
        assert geography(org(), funder(location_ids={4}, filed=True), V4).criterion.points == 14  # 24 × 0.6
        assert geography(org(), funder(location_ids={1}, filed=True), V4).criterion.points == 3  # 5 × 0.6
        regional = Places([Location(1, "country", "India", None), Location(2, "state", "Assam", 6),
                           Location(3, "district", "Udalguri", 2), Location(6, "region", "North East", 1)])
        assert geography(org(), funder(location_ids={6}, filed=True), regional).criterion.points == 3

    def test_the_orgs_spread_still_lowers_state_credit(self):
        many = Places([Location(1, "country", "India", None)]
                      + [Location(10 + i, "state", f"S{i}", 1) for i in range(9)]
                      + [Location(30 + i, "district", f"D{i}", 10 + i) for i in range(9)])
        five = org(location_ids={10, 11, 12, 13, 14})
        nine_by_district = org(location_ids={30 + i for i in range(9)})
        assert geography(five, spent((100, None, 10)), many).criterion.points == 18
        assert geography(nine_by_district, spent((100, None, 10)), many).criterion.points == 12

    def test_an_org_with_no_place_is_unknown(self):
        assert points(geography(org(location_ids=set()), funder(), PLACES)) == (None, "unknown")


class TestPresence:
    """A funder without filed spend is judged on where it is seen, discounted only for breadth."""

    def test_a_non_filed_funder_naming_a_shared_district_scores_full(self):
        f = geography(org(), funder(location_ids={3, 6}), V4)
        assert points(f) == (30, "met")
        assert f.criterion.note == "seen in shared district: Udalguri"

    def test_a_non_filed_funder_naming_five_states_is_discounted_for_breadth_only(self):
        five = Places([Location(1, "country", "India", None), Location(2, "state", "Assam", 1),
                       Location(3, "district", "Udalguri", 2)]
                      + [Location(10 + i, "state", f"S{i}", 1) for i in range(4)])
        f = geography(org(), funder(location_ids={2, 10, 11, 12, 13}), five)
        assert f.criterion.points == round(rubric.state_points(1) * 0.6) == 14

    def test_a_non_filed_funders_spend_line_counts_as_presence_not_share(self):
        f = geography(org(), funder(location_ids=set(), spend_places=[(Decimal(1), 3, 2), (Decimal(99), 9, 8)]), V4)
        assert points(f) == (30, "met")

    def test_a_filed_funder_with_the_same_places_scores_as_v4(self):
        assert geography(org(), funder(location_ids={3, 6}, filed=True), V4).criterion.points == 18
        lines = [(Decimal(1), 3, 2), (Decimal(99), 9, 8)]
        assert geography(org(), funder(location_ids=set(), spend_places=lines, filed=True), V4).criterion.points == 0

    def test_a_scanned_funder_scores_as_v4_since_its_filing_is_unknown(self):
        assert geography(org(), funder(location_ids={3, 6}, scanned=True), V4).criterion.points == 18

    def test_presence_never_scores_below_v4(self):
        # 60% of spend in Assam earns v4's 24; presence across eleven states alone would earn 7.
        wide = Places([Location(1, "country", "India", None), Location(2, "state", "Assam", 1),
                       Location(3, "district", "Udalguri", 2)]
                      + [Location(10 + i, "state", f"S{i}", 1) for i in range(10)])
        lines = [(Decimal(60), None, 2)] + [(Decimal(4), None, 10 + i) for i in range(10)]
        kw = {"location_ids": set(), "spend_places": lines}
        assert geography(org(), funder(**kw), wide).criterion.points == 24
        assert geography(org(), funder(filed=True, **kw), wide).criterion.points == 24

    def test_priority_only_is_full_points_once(self):
        f = geography(org(), funder(location_ids={3}, priority_ids={3}), V4)
        assert points(f) == (30, "met")
        assert f.criterion.note == "stated priority, shared district: Udalguri"

    def test_pan_india_only_scores_as_v4(self):
        for kw in ({"location_ids": {1}}, {"location_ids": set(), "spend_places": [(Decimal(30), 1, None),
                                                                                  (Decimal(70), 9, 8)]}):
            got = geography(org(), funder(**kw), V4).criterion.points
            assert got == geography(org(), funder(filed=True, **kw), V4).criterion.points


def states(o, f=None, **kw):
    found, not_judged = checks(o, f or funder(**kw), today=TODAY)
    return {c.key: c.state for c in found}, found, not_judged


class TestChecks:
    def test_a_claimed_credential_is_held_and_names_its_claimant(self):
        o = org(identifiers={"12a": [held(evidence="claimed", source="website")], "80g": [held()],
                             "csr1": [held()]}, financials=[("FY2024-25", True), ("FY2023-24", True), ("FY2022-23", True)])
        st, found, _ = states(o)
        assert set(st.values()) == {"held"}
        assert "claimed by website" in found[0].note and found[0].action is None

    def test_a_held_12a_with_nothing_else_recorded(self):
        st, found, _ = states(org(identifiers={"12a": [held()]}))
        assert st == {"12a": "held", "80g": "not_recorded", "audits": "not_recorded", "csr1": "not_recorded"}
        assert found[1].action == "Record the 80G registration"

    def test_lapsed_applied_not_found_and_part_audited_are_short(self):
        o = org(identifiers={"12a": [held(valid_until=date(2025, 3, 31))], "80g": [Identifier("applied", None, True, None, None, None)],
                             "csr1": [Identifier("not_found", None, True, None, None, None)]},
                financials=[("FY2024-25", True)])
        st, found, _ = states(o)
        assert set(st.values()) == {"short"}
        assert "lapsed" in found[0].note

    def test_an_unreadable_registry_is_unreadable(self):
        o = org(identifiers={"12a": [Identifier("check_blocked", None, True, None, None, None)],
                             "80g": [held(), held(status="cancelled")]})
        st, _, _ = states(o, funder_type="private_foundation", india_csr=False)
        assert st == {"12a": "unreadable", "80g": "unreadable", "audits": "not_recorded"}

    def test_fcra_is_checked_only_for_foreign_or_mixed_money(self):
        o = org(identifiers={"fcra": [held()]})
        assert states(o, money_origin="foreign")[0]["fcra"] == "held"
        assert states(o, money_origin="mixed")[0]["fcra"] == "held"
        assert "fcra" not in states(o, money_origin="domestic")[0]

    def test_a_restricted_org_gets_no_checks_and_a_note_instead_of_not_on_record(self):
        st, _, not_judged = states(org(restricted=True), money_origin="foreign")
        assert st == {}
        assert any("private to its members" in n for n in not_judged)

    def test_unknown_money_origin_says_fcra_is_not_judged(self):
        line = "FCRA: whether this funder's money is foreign isn't recorded."
        assert line in states(org(), money_origin="unknown")[2]
        assert line not in states(org(), money_origin="domestic")[2]
        assert line not in states(org(), money_origin="foreign")[2]

    def test_unknown_indian_csr_has_no_csr1_check_and_says_so(self):
        st, _, not_judged = states(org(), funder_type="csr_foundation", india_csr=None)
        assert "csr1" not in st
        assert "CSR Form 1: whether this funder's money counts as Indian CSR isn't recorded." in not_judged

    @pytest.mark.parametrize("funder_type", ["government", "hni", "private_foundation", "international_agency"])
    def test_unknown_india_csr_is_not_asked_of_a_type_that_cannot_be_csr(self, funder_type):
        st, _, not_judged = states(org(), funder_type=funder_type, india_csr=None)
        assert "csr1" not in st
        assert not any("CSR Form 1" in n for n in not_judged)

    @pytest.mark.parametrize("funder_type", [None, "other"])
    def test_unknown_india_csr_is_asked_of_an_untyped_funder(self, funder_type):
        _, _, not_judged = states(org(), funder_type=funder_type, india_csr=None)
        assert any("CSR Form 1" in n for n in not_judged)

    def test_a_foreign_company_foundation_is_not_asked_for_csr1(self):
        st, _, not_judged = states(org(), funder_type="csr_foundation", india_csr=False, money_origin="foreign")
        assert "csr1" not in st and "fcra" in st
        assert not any("CSR Form 1" in n for n in not_judged)

    def test_indian_csr_money_asks_csr1_whatever_the_type(self):
        assert "csr1" in states(org(), funder_type="private_foundation", india_csr=True)[0]

    def test_the_funders_own_bars_are_not_judged(self):
        _, _, not_judged = states(org(), funder(bars=[(5, "Must have 3 years")]))
        assert any("document 5" in n for n in not_judged)


class TestFunderSide:
    def test_relationship_is_judged_alike_for_a_restricted_caller(self):
        confirmed = org(restricted=True, partner_lines=[PartnerLine(41, 7, "active")])
        unconfirmed = org(restricted=True, partner_lines=[PartnerLine(43, 7, "unconfirmed")])
        assert points(relationship(confirmed, funder())) == (10, "met")
        assert points(relationship(unconfirmed, funder())) == (5, "partial")
        assert points(relationship(org(restricted=True), funder())) == (0, "fail")

    def test_relationship_is_per_funder(self):
        o = org(partner_lines=[PartnerLine(41, 7, "concluded"), PartnerLine(42, 8, "active")])
        assert points(relationship(o, funder())) == (10, "met")
        assert points(relationship(o, funder(id=99))) == (0, "fail")
        assert points(relationship(org(partner_lines=[PartnerLine(43, 7, "unconfirmed")]), funder())) == (5, "partial")

    def test_funding_size_against_income(self):
        o = org(total_income=Decimal(5_000_000))
        assert points(funding_size(o, funder(grant_size_min=Decimal(1_000_000)))) == (15, "met")
        assert points(funding_size(o, funder(grant_size_min=Decimal(8_000_000)))) == (8, "partial")
        assert points(funding_size(o, funder(grant_size_min=Decimal(20_000_000)))) == (0, "fail")
        assert points(funding_size(o, funder())) == (None, "unknown")

    def test_capacity_counts_the_last_three_completed_years(self):
        every = funder(spend=[(1, "FY2023-24"), (2, "FY2024-25"), (3, "FY2025-26")])
        assert points(capacity(every, today=TODAY)) == (5, "met")
        assert points(capacity(funder(spend=[(1, "FY2024-25")]), today=TODAY)) == (3, "partial")
        assert points(capacity(funder(spend=[(1, "FY2019-20")]), today=TODAY)) == (None, "unknown")


# All of its recorded spend in the org's district.
IN_UDALGURI = [(Decimal(100), 3, 2)]


class TestMatch:
    def test_score_card_and_order(self):
        m = match(org(), funder(spend_places=IN_UDALGURI), PLACES, today=TODAY)
        assert m.criteria[0].code == "theme"
        assert m.score == {"earned": 65, "judged_max": 75, "of_100": 87}
        assert m.tier == "strong"
        assert [r.kind for r in m.card] == ["fit", "fit", "gap"]

    def test_judge_returns_the_six_criteria_in_order(self):
        assert [f.criterion.code for f in judge(org(), funder(), PLACES, today=TODAY)] == list(rubric.CRITERIA)

    def test_the_summary_lists_checks_and_a_thin_strong_score_is_held_back(self):
        m = match(org(identifiers={"12a": [held()]}, population={"p"}), funder(population={"p"}, spend_places=IN_UDALGURI),
                  PLACES, today=TODAY)
        assert "Checks on record: 12A held; 80G not recorded" in m.summary
        assert m.score["judged_max"] == 80 and m.tier == "strong"
        m30 = match(org(partner_lines=[PartnerLine(41, 7, "concluded")], themes=themes(), programs=[]),
                    funder(themes=themes(), spend_places=IN_UDALGURI), PLACES, today=TODAY)
        assert m30.score["judged_max"] == 40 and m30.score["of_100"] == 100
        assert m30.tier == "medium" and "Judged on 40 of 100 points" in m30.summary

    def test_each_unjudged_criterion_says_what_would_let_it_count_after_the_orgs_own_actions(self):
        m = match(org(), funder(), PLACES, today=TODAY)
        unknown = [c for c in m.criteria if c.points is None]
        assert m.improve[0].startswith("Record any contact with")  # the brief quotes the first action
        assert unknown and m.improve[-len(unknown):] == [
            f"{c.note[0].upper()}{c.note[1:]}: once recorded, {c.label.lower()} ({c.max} points) can be judged."
            for c in unknown]

    def test_a_partly_shared_theme_reads_as_a_fit_not_a_gap(self):
        parent = themes({"theme-shg-empowerment"}, {"csr-education-and-livelihoods"}, {"domain-livelihoods"})
        m = match(org(), funder(themes=parent), PLACES, today=TODAY)
        theme_line = next(r for r in m.card if r.criterion == "theme")
        assert m.criteria[0].status == "partial" and theme_line.kind == "fit"

    def test_a_shared_theme_with_no_programme_is_a_fit_line_and_a_separate_gap_line(self):
        parent = themes({"theme-shg-empowerment"}, {"csr-education-and-livelihoods"}, {"domain-livelihoods"})
        m = match(org(programs=[]), funder(themes=parent), PLACES, today=TODAY)
        fits = [r.text for r in m.card if r.kind == "fit" and r.criterion == "theme"]
        gaps = [r.text for r in m.card if r.kind == "gap" and r.criterion == "theme"]
        assert fits and not fits[0].startswith("No programme recorded")
        assert gaps and gaps[0].startswith("No programme recorded in")

    def test_nothing_in_common_is_not_scored_with_one_line(self):
        m = match(org(), funder(location_ids={5}, themes=themes({"theme-mch-nutrition"})), PLACES, today=TODAY)
        assert m.score is None and m.tier == "not_scored"
        assert [r.text for r in m.card] == ["No shared place or theme earns points"]
        assert m.improve == []

    def test_a_token_shared_district_alone_is_not_scored_and_says_so(self):
        token = funder(location_ids=set(), filed=True, themes=themes({"theme-mch-nutrition"}),
                       spend_places=[(Decimal(1), 3, 2), (Decimal(99), 9, 8)])
        m = match(org(), token, V4, today=TODAY)
        assert m.tier == "not_scored"
        assert [r.text for r in m.card] == ["No shared place or theme earns points"]
        assert "earns points" in m.summary


class TestLook:
    """A theme-fit funder without a filing or a place is pointed to, not scored up."""

    def test_flag_set_for_non_filed_no_place_theme_met(self):
        f = funder(location_ids=set())
        m = match(org(), f, V4, today=TODAY)
        assert m.look == "place_unknown"
        assert m.score == match(org(), replace(f, filed=True), V4, today=TODAY).score

    def test_no_flag_when_filed(self):
        assert match(org(), funder(location_ids=set(), filed=True), V4, today=TODAY).look is None

    def test_no_flag_when_a_place_exists(self):
        assert match(org(), funder(location_ids={6}), V4, today=TODAY).look is None
        spent_only = funder(location_ids=set(), spend_places=[(Decimal(1), 9, 8)])
        assert match(org(), spent_only, V4, today=TODAY).look is None

    def test_no_flag_when_theme_partial(self):
        partial = funder(location_ids=set(), themes=themes((), (), {"domain-livelihoods"}))
        m = match(org(), partial, V4, today=TODAY)
        assert m.criteria[0].status == "partial" and m.look is None

    def test_no_flag_when_scanned(self):
        m = match(org(), funder(location_ids=set(), scanned=True), V4, today=TODAY)
        assert m.look is None
        assert next(c for c in m.criteria if c.code == "geography").status == "unknown"


class TestTaxonomyExpansion:
    """repositories.matching.Taxonomy is pure: a tag's ancestors, and its clauses."""

    TAGS = (
        {"id": 1, "slug": "domain-livelihoods", "label": "Livelihoods", "kind": "domain", "parent_id": None},
        {"id": 2, "slug": "theme-skilling", "label": "Skilling", "kind": "theme", "parent_id": 1},
        {"id": 3, "slug": "sub_theme-apprenticeships", "label": "Apprenticeships", "kind": "sub_theme", "parent_id": 2},
        {"id": 4, "slug": "sub_theme-placement", "label": "Placement", "kind": "sub_theme", "parent_id": 2},
        {"id": 5, "slug": "csr-education-and-livelihoods", "label": "ii", "kind": "csr_sector", "parent_id": None},
        {"id": 6, "slug": "csr-rural-development", "label": "x", "kind": "csr_sector", "parent_id": None},
    )
    LINKS = ({"tag_id": 3, "clause": "csr-education-and-livelihoods"}, {"tag_id": 4, "clause": "csr-rural-development"})

    def tax(self):
        return Taxonomy(list(self.TAGS), list(self.LINKS))

    def test_a_sub_theme_brings_its_theme_domain_and_own_clauses_only(self):
        assert self.tax().themes([3]) == Themes(frozenset({"theme-skilling"}), frozenset({"csr-education-and-livelihoods"}),
                                                frozenset({"domain-livelihoods"}), frozenset({"sub_theme-apprenticeships"}))
        assert self.tax().themes([2]).sub_themes == frozenset()

    def test_a_theme_reaches_every_clause_its_sub_themes_do(self):
        got = self.tax().themes([2])
        assert got.clauses == {"csr-education-and-livelihoods", "csr-rural-development"}
        clause_only = funder(themes=themes((), {"csr-education-and-livelihoods"}))
        assert points(theme(org(themes=got, programs=[Program(12, "Skilling", got)]), clause_only)) == (11, "partial")
