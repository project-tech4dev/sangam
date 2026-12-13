"""The rare-word name score and the link-or-propose decision, on made-up names."""

from __future__ import annotations

from collections import Counter

import pytest

from app.ingest.catalog import matcher, promote
from app.ingest.catalog.matcher import (
    Match,
    WordWeights,
    cin_key,
    name_score,
    name_words,
    non_latin,
    other_company,
    pick,
    same_name,
)
from app.ingest.catalog.rows import OrgRecord

# "ACME" and "ZENITH" are rare; "INTERNATIONAL" and "FOUNDATION" are on many names.
W = WordWeights(Counter({"ACME": 2, "ZENITH": 1, "INTERNATIONAL": 400, "FOUNDATION": 900, "ENGINEERING": 60}), 4000)


def test_name_words_spell_out_abbreviations_and_drop_legal_words():
    assert name_words("M/s. Acme Engg Corpn Pvt. Ltd.") == ["ACME", "ENGINEERING"]
    assert name_words("A B C Industries") == ["ABC", "INDUSTRIES"]


def test_the_same_company_written_differently_scores_one():
    assert name_score("Acme Engg Corpn Ltd", "Acme Engineering Corporation Limited", W) == 1.0


def test_a_shared_common_word_is_not_a_match():
    assert name_score("Acme International", "Zenith International", W) < 0.4


def test_a_foundation_never_matches_its_company_nor_one_number_another():
    assert name_score("Acme Foundation", "Acme Limited", W) == 0.0
    assert name_score("Acme 2 Million", "Acme 1 Million", W) == 0.0


def test_a_misspelt_long_word_matches_but_not_a_different_first_letter():
    assert name_score("Zenith Gramothan", "Zenith Gramotthan", W) == 1.0
    assert name_score("Arpan", "Darpan", W) == 0.0


def test_pick_links_a_clear_leader_and_proposes_a_tie_or_a_blocked_one():
    one = [{"id": 1, "name": "a", "score": 1.0}, {"id": 2, "name": "b", "score": 0.5}]
    assert (pick(one).method, pick(one).entity_id) == ("boilerplate", 1)
    tie = [{"id": 1, "name": "a", "score": 1.0}, {"id": 2, "name": "b", "score": 0.95}]
    assert pick(tie).entity_id is None and [c["id"] for c in pick(tie).candidates] == [1, 2]
    assert pick(one, blocked={1}).method == "trigram"
    assert pick([{"id": 3, "name": "c", "score": 0.3}]).method == "none"


def test_cin_key_survives_a_move_of_state_and_listing_but_not_another_company():
    assert cin_key("U65920MH1994PTC000100") == cin_key("L65920DL1994PLC000200")
    assert cin_key("L65920MH1994PLC000100") != cin_key("L24110MH1994PLC000100")
    assert cin_key("not a cin") is None


def test_a_short_word_that_is_also_a_name_is_not_spelt_out():
    assert name_score("Dev Foundation", "Development Foundation", W) < 0.85


def test_a_lead_of_exactly_the_margin_links():
    assert pick([{"id": 1, "score": 1.0}, {"id": 2, "score": 0.92}]).entity_id == 1


def test_an_org_and_its_society_are_proposed_but_a_company_and_its_foundation_are_not():
    assert 0.4 <= name_score("Zenith Acme", "Zenith Acme Society", W, "propose") < 0.85
    assert name_score("Zenith Acme", "Zenith Acme Society", W) == 0.0


def test_a_foundation_spelt_fdn_is_still_a_foundation():
    assert name_score("Acme Fdn", "Acme Limited", W) == 0.0
    assert name_score("Acme Fdn", "Acme Foundation", W) == 1.0


def test_dotted_initials_join_and_a_lone_m_or_s_is_kept():
    assert name_words("K. K. Birla") == name_words("K.K. Birla") == name_words("KK Birla") == ["KK", "BIRLA"]
    assert name_words("S. M. Zenith Foundation") == ["SM", "ZENITH", "FOUNDATION"]
    assert name_score("S. M. Zenith Foundation", "Zenith Foundation", W) < 0.85


def test_a_trust_and_a_foundation_of_one_name_are_kept_apart():
    assert name_score("Acme Trusts", "Acme Foundation", W) == 0.0
    assert name_score("Acme Trusts", "Acme Foundation", W, "propose") < 0.85
    assert name_score("Acme Charitable Trust", "Acme Trust", W) > 0.0


def test_a_name_with_letters_outside_the_latin_script_is_flagged():
    assert non_latin("Acme \u0938\u0947\u0935\u093e Trust")
    assert not non_latin("Fondation Soci\u00e9t\u00e9 Acm\u00e9")
    assert not non_latin("Acme Trust")
    assert not non_latin("Zz Østerq Æblek Straße Łąka")


def test_a_sibling_cin_in_the_same_state_is_another_company_but_a_moved_or_listed_one_is_not():
    assert other_company("L34102MH1985PLC099999", "L34102MH1985PLC012345")
    assert other_company("L34102MH1985PLC099999", "L24110MH1985PLC099999")
    assert not other_company("L34102MH1985PLC099999", "L34102GJ1985PLC000001")
    assert not other_company("U34102MH1985PTC099999", "L34102MH1985PLC099999")
    assert not other_company(None, "L34102MH1985PLC099999")


async def test_a_fuzzy_name_link_does_not_make_the_spelling_an_alias(monkeypatch):

    async def no_holders(conn, wanted, entity_id):
        return {}

    monkeypatch.setattr(promote, "org_alias_holders", no_holders)
    record = OrgRecord(name="Acme Seva", source_type="org_document", evidence_tier="claimed",
                       source_url="https://example.org/a", source_name="example", fetched_at="2026-12-11T00:00:00Z")
    report = {"held": []}
    fuzzy = await promote._reconcile_org_aliases(None, record, Match("boilerplate", 1, 0.9), report)
    exact = await promote._reconcile_org_aliases(None, record, Match("alias", 1), report)
    assert fuzzy.aliases == [] and exact.aliases == ["Acme Seva"]


class TestSameName:
    @pytest.mark.parametrize("a,b", [
        ("Acme Ltd", "Acme Limited"), ("Acme Ltd", "M/s Acme Pvt. Ltd."), ("Acme Ltd", "Acme Ltd (Mumbai)"),
        ("Acme Petroleum Corpn. Limited", "Acme Petroleum Corporation Ltd"), ("अक्मे फाउंडेशन", "अक्मे फाउंडेशन"),
    ])
    def test_one_name_spelled_two_ways(self, a, b):
        assert same_name(a, b) and same_name(b, a)

    @pytest.mark.parametrize("a,b", [
        ("Acme Ltd", "Acme Group"), ("Acme Ltd", "Acme India Ltd"), ("Acme Ltd", "Acme Inc"), ("Acme Ltd", "Acme LLP"),
        ("Acme Ltd", "Acme Foundation (Acme Ltd)"), ("Acme Ltd (Pune)", "Acme Ltd (Mumbai)"),
        ("बीटा Foundation", "अक्मे Foundation"), ("Acme Ltd", ""),
    ])
    def test_another_entity_is_never_the_same_name(self, a, b):
        assert not same_name(a, b) and not same_name(b, a)


class TestLinkNames:
    """Many names against many held entities at once, scored as by_name scores one."""

    @pytest.fixture(autouse=True)
    def even_words(self, monkeypatch):
        async def weights(_conn):
            return lambda _w: 1.0
        monkeypatch.setattr(matcher, "word_weights", weights)

    async def test_a_clear_leader_links_and_a_stranger_does_not(self):
        held = {1: ["Acme Widgets Ltd"], 2: ["Beta Gears Ltd"]}
        links = await matcher.link_names(None, held, ["ACME WIDGETS PVT LTD", "GAMMA TOOLS LTD"])
        assert {n: (m.entity_id, m.score) for n, m in links.items()} == {"ACME WIDGETS PVT LTD": (1, 1.0)}

    async def test_one_shared_word_links_only_where_the_caller_allows_it(self):
        held = {1: ["Zenith Foundation India"], 2: ["Beta Gears Ltd"]}
        assert await matcher.link_names(None, held, ["ZENITH INDIA FOUNDATION"]) == {}
        links = await matcher.link_names(None, held, ["ZENITH INDIA FOUNDATION"], one_word_links=True)
        assert {n: m.entity_id for n, m in links.items()} == {"ZENITH INDIA FOUNDATION": 1}

    async def test_a_word_too_many_entities_share_picks_none(self):
        held = {i: [f"Widgets {i} Ltd"] for i in range(matcher.CROWDED + 1)}
        assert await matcher.link_names(None, held, ["WIDGETS"]) == {}

    async def test_a_name_with_non_latin_letters_is_never_linked(self):
        held = {1: ["Acme अक्मे Ltd"], 2: ["Beta Ltd"]}
        assert await matcher.link_names(None, held, ["ACME अक्मे LTD"]) == {}


def test_a_pre_filter_searches_the_name_without_legal_words_and_each_abbreviation_both_ways():
    assert matcher.search_names("GE BE Private Limited") == {"GE BE", "G E B E"}
    assert matcher.search_names("Acme Pharma & Co. Ltd.") == {"ACME PHARMA", "ACME PHARMACEUTICALS"}
    assert matcher.search_names("Acme Pharmaceuticals Ltd") == {"ACME PHARMA", "ACME PHARMACEUTICALS"}
    assert matcher.search_names("M/S M R F Limited") == {"MRF", "M R F"}
    assert matcher.search_names("D.B. Corp Ltd") == matcher.search_names("DB Corp") == {"DB", "D B"}
    assert matcher.search_names("Acmé Corp") == {"ACME"}
    assert matcher.search_names("Private Limited") == set()


def test_one_shared_word_beyond_the_generic_ones_only_proposes():
    # The order is not a difference, so a name whose only own word is one cannot be told from another of that word.
    assert matcher.LINK_SCORE - 0.1 < name_score("Zenith India Foundation", "Zenith Foundation India", W) < matcher.LINK_SCORE
    assert name_score("Zenithh Foundation", "Zenith Foundation", W) < matcher.LINK_SCORE
    assert name_score("Gramothan Zenith Trust", "Gramotthan Zenith Trust", W) == 1.0


def test_a_plural_generic_word_is_still_the_same_words_in_order():
    assert name_score("Zenith Trusts", "Zenith Trust", W) == 1.0
    assert name_score("Zenith Foundations", "Zenith Foundation", W) == 1.0
