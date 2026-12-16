"""compare_fit's reply: a shortlist that fits in the conversation, and full detail on request."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.ask.tools import matching_tools
from app.matching import rubric
from app.matching.assessment import Criterion, Match, Reason

# deepagents evicts a tool reply over 20k tokens (4 chars each); the shortlist's budget is 15k.
SHORTLIST_BUDGET_CHARS = 60_000
LONG = "x" * 220


def _match(funder_id: int, share: float, *, note: str = LONG) -> Match:
    criteria = [
        Criterion(code=code, points=round(top * share), note=note, cites=["[org:8]", f"[funder:{funder_id}]"])
        for code, (_, top) in rubric.CRITERIA.items()
    ]
    return Match(
        org_id=8,
        funder_id=funder_id,
        funder_name=f"Funder {funder_id}",
        funder_type="csr_company",
        criteria=criteria,
        card=[Reason(kind="fit", criterion="theme", text=f"fit line {LONG}"),
              Reason(kind="gap", criterion="eligibility", text=f"gap {funder_id}")],
        summary=f"summary {LONG}",
        not_judged=[f"bar {LONG}"] * 3,
        improve=[f"action {LONG}"] * 4,
    )


@pytest.fixture
def funders(monkeypatch):
    """compare() over prepared matches: share of each criterion's points, by funder id."""
    def use(shares: dict[int, float | None]):
        def fake_match(org, funder, places):
            share = shares[funder.id]
            if share is None:
                m = _match(funder.id, 0.0)
                return m.model_copy(update={"criteria": [c.model_copy(update={"points": None}) for c in m.criteria]})
            return _match(funder.id, share)

        monkeypatch.setattr(matching_tools, "match", fake_match)
        monkeypatch.setattr(matching_tools, "has_places_or_themes", lambda f: f.id % 2 == 0)
        return [SimpleNamespace(id=i) for i in shares]

    return use


ORG = SimpleNamespace(id=8, name="Better Life Foundation", restricted=False)


def _reply(funder_list, *, shortlist):
    return matching_tools.render(matching_tools.compare(ORG, funder_list, None, shortlist=shortlist), shortlist=shortlist)


def test_worst_case_shortlist_stays_under_the_budget(funders):
    reply = _reply(funders({i: 1.0 if i % 2 else 0.6 for i in range(1, 38)}), shortlist=True)
    assert len(reply) < SHORTLIST_BUDGET_CHARS
    # Pages cleanly when it is ever evicted: one fact per line, not one JSON line.
    assert reply.count("\n") > 50


def test_top_fits_in_full_the_rest_one_line_each(funders):
    reply = _reply(funders({i: 1.0 for i in range(1, 13)} | {20: 0.2}), shortlist=True)
    assert reply.count("to raise the score:") == matching_tools.FULL_DETAIL_MAX * 4
    assert "summary:" not in reply
    one_liners = [line for line in reply.splitlines() if line.startswith("- Funder")]
    assert len(one_liners) == 3
    assert "- Funder 20 [funder:20] · csr_company · 20/100 · weak · ! gap 20" in one_liners


def test_named_funders_carry_every_field(funders):
    reply = _reply(funders({3: 0.2, 4: 1.0}), shortlist=False)
    assert reply.count("summary:") == 2
    assert reply.count("   - ") == 2 * len(rubric.CRITERIA)
    assert "not judged:" in reply and "[funder:3]" in reply


def test_a_named_funder_with_nothing_shared_counts_as_not_scored(funders):
    reply = _reply(funders({2: None, 4: 0.6}), shortlist=False)
    assert reply.splitlines()[1] == "scored 1: 1 medium · not scored 1"
    # Its seven unknown criteria belong to no scored funder, so no unknown-across line.
    assert "unknown across" not in reply
    assert "unknown unknown" not in reply


def test_named_funders_none_shared(funders):
    reply = _reply(funders({2: None}), shortlist=False)
    assert reply.splitlines()[1] == "scored 0 · not scored 1"


def test_not_scored_keeps_unknown_apart_from_nothing_shared(funders):
    reply = _reply(funders({1: None, 2: None, 4: 0.6}), shortlist=True)
    assert "not scored, nothing in common earns points: Funder 2 [funder:2]" in reply
    assert "not scored, the funder has nothing recorded (unknown, not a poor fit): Funder 1 [funder:1]" in reply
    assert "scored 1: 1 medium · not scored 2" in reply


def test_a_funder_reply_names_its_checks_as_earning_no_points(funders):
    from app.matching.assessment import Check

    def with_checks(m):
        return m.model_copy(update={"checks": [Check(key="12a", label="12A", state="held", note="n"),
                                               Check(key="80g", label="80G", state="not_recorded", note="n")]})

    m = with_checks(_match(2, 0.5))
    entry = matching_tools._entry(m)
    assert entry["checks"] == f"12A held (n); 80G not recorded (n) [org:{m.org_id}]"
    assert f"checks (no points): {entry['checks']}" in "\n".join(matching_tools._full(1, entry, summary=False))


def test_a_held_back_medium_ranks_after_a_strong_with_a_lower_score(monkeypatch, funders):
    def thin(funder_id):
        m = _match(funder_id, 1.0)
        keep = {"theme", "relationship"}
        return m.model_copy(update={"criteria": [c if c.code in keep else c.model_copy(update={"points": None})
                                                 for c in m.criteria]})

    ids = funders({1: 0.76, 2: 1.0})
    monkeypatch.setattr(matching_tools, "match", lambda org, f, places: _match(1, 0.76) if f.id == 1 else thin(2))
    entries = matching_tools.compare(ORG, ids, None, shortlist=False)["matches"]
    assert [(e["tier"], e["score"]) for e in entries] == [("strong", 77), ("medium", 100)]
    assert entries[1]["judged"] == "45 of 100 points"


def test_a_reader_outside_the_org_is_told_once_that_private_papers_were_not_checked(funders):
    outsider = SimpleNamespace(id=8, name="Better Life Foundation", restricted=True)
    result = matching_tools.compare(outsider, funders({3: 1.0, 4: 1.0}), None, shortlist=False)
    reply = matching_tools.render(result, shortlist=False, as_caller=True)
    assert reply.count("papers private to the organisation's members") == 1
    assert reply.count("read as you:") == 1
    plain = _reply(funders({3: 1.0}), shortlist=False)
    assert "papers private" not in plain and "read as you" not in plain


def test_the_reply_opens_in_words_not_the_tool_name(funders):
    first = _reply(funders({1: 1.0, 2: 0.6}), shortlist=True).splitlines()[0]
    assert first.startswith("Funder comparison · Better Life Foundation")
