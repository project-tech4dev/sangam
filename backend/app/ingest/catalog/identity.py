"""Is research whose name resembles a stored funder or NGO the same organisation? One model call, no web."""

from __future__ import annotations

import json
import logging
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agentkit.models import resolve_model
from app.core.config import get_settings
from app.db.pool import get_pool
from app.integrations.tracing import score_answer

logger = logging.getLogger(__name__)

PROMPT = """You decide whether two records describe the same Indian organisation (a CSR funder, foundation or NGO).

The first is what research found on the open web. The second is a record Sangam already holds, whose name is close.
Close names are often different organisations: Oil India and Indian Oil, ICICI Bank and HDFC Bank, a company and its
foundation, two trusts of one family. A renamed organisation is the same one.

- SAME: the same legal entity. Needs a shared identifier (CIN, registration number, PAN) or the same website domain,
  or one record naming the other as its former name.
- DIFFERENT: a clear sign they are separate: different CINs or registration numbers, different website domains, or
  one is the other's parent, subsidiary or foundation.
- UNSURE: anything else, including when either record lacks the fields to tell. UNSURE is always safe.

Never decide on the names alone. Give one sentence of reason naming the fields you compared."""


class Verdict(BaseModel):
    decision: Literal["SAME", "DIFFERENT", "UNSURE"]
    reason: str = Field(description="one sentence naming the fields compared")


UNSURE = Verdict(decision="UNSURE", reason="the identity check is off.")
GONE = Verdict(decision="UNSURE", reason="the close record is no longer in Sangam.")
# Fields the model compares; anything else in a record is noise to it.
FIELDS = ("name", "cin", "website", "registered_address", "parent_name", "aliases", "identifiers")


STORED = {
    "funders": "SELECT f.name, f.cin, f.website, f.registered_address, f.aliases, p.name AS parent_name "
               "FROM funders f LEFT JOIN funders p ON p.id = f.parent_id WHERE f.id = %s",
    "orgs": "SELECT o.name, o.website, o.registered_address, o.aliases, p.name AS parent_name, "
            "(SELECT jsonb_object_agg(i.id_type, i.id_value) FROM org_identifiers i WHERE i.org_id = o.id) AS identifiers "
            "FROM orgs o LEFT JOIN orgs p ON p.id = o.parent_id WHERE o.id = %s",
}


async def stored(conn: Any, table: str, entity_id: int) -> dict[str, Any] | None:
    """The fields decide() compares, for one funder or NGO Sangam holds."""
    found = await (await conn.execute(STORED[table], (entity_id,))).fetchone()
    return dict(found) if found else None


async def against_all(research: dict[str, Any], table: str, ids: list[int],
                     pool: Any = None) -> tuple[Verdict, dict[str, Any] | None]:
    """SAME as the first candidate it matches, DIFFERENT only from every one, else UNSURE; no connection is held
    while the model answers."""
    async with (pool or get_pool()).connection() as conn:
        held = [(i, await stored(conn, table, i)) for i in ids]
    verdicts = []
    for entity_id, record in held:
        verdict = await decide(research, record) if record else GONE
        if verdict.decision == "SAME":
            return verdict, {"id": entity_id, "name": record["name"]}
        verdicts.append(verdict)
    if verdicts and all(v.decision == "DIFFERENT" for v in verdicts):
        return Verdict(decision="DIFFERENT", reason=" ".join(v.reason for v in verdicts)), None
    return next((v for v in verdicts if v.decision == "UNSURE"), GONE), None


def _card(record: dict[str, Any]) -> str:
    return json.dumps({k: v for k, v in record.items() if k in FIELDS and v not in (None, "", [], {})},
                      default=str, ensure_ascii=False)


async def decide(research: dict[str, Any], stored: dict[str, Any]) -> Verdict:
    """SAME, DIFFERENT or UNSURE; a failed call or an `off` setting is UNSURE, so the name waits for a person."""
    spec = get_settings().identity_model
    if not spec:
        return UNSURE
    try:
        model = resolve_model(spec).with_structured_output(Verdict, method="json_schema")
        verdict = await model.ainvoke([
            ("system", PROMPT),
            ("user", f"Research found:\n{_card(research)}\n\nSangam holds:\n{_card(stored)}"),
        ])
    except Exception:  # an unanswered check holds the save rather than stopping the run
        logger.exception("identity check failed for %s", research.get("name"))
        return Verdict(decision="UNSURE", reason="the identity check failed.")
    score_answer("identity_verdict", {"SAME": 1.0, "DIFFERENT": 0.0, "UNSURE": 0.5}[verdict.decision],
                 comment=f"{research.get('name')} vs {stored.get('name')}: {verdict.reason}")
    return verdict


NAME_PROMPT = """You check whether an Indian company name from a CSR spending list refers to one of the funders \
already in a catalog. Only the name is known about the listed company.

Answer one of:
- "same": the same legal entity: identical name up to punctuation, "Limited"/"Ltd"/"Pvt" or abbreviations.
  Give its candidate_id.
- "related": not provably the same entity, but plausibly tied to one candidate: a foundation, trust or society
  bearing the company's or its promoters' name; a parent, subsidiary or sister company in the same group; a possible
  rename, merger or acquisition. Give that candidate_id.
- "different": no candidate is the same or related. Sharing a common word ("India", "Finance", "Steel", "Pharma")
  is not a tie.
- "unsure": you cannot tell.
confidence is 0 to 1. Give one sentence of reason."""

# Only a confident "different" rejects: at 0.9 the spike rejected no name already known to be linked.
NAME_ONLY_REJECT = 0.9

NGO_NAME_PROMPT = """You check whether an Indian NGO named in funders' CSR or grant lists is one of the NGOs \
already in a catalog. The list gives its name and sometimes its state, address or CSR-1 number.

Namesakes are common: many unrelated trusts and societies share a name and differ by state and address. CSR-1, \
12A and FCRA numbers tell them apart: the same number is the same NGO, different numbers are different NGOs. \
Compare numbers ignoring spaces, dashes, slashes and case: "CSR-0001" and "csr 0001" are one number.

Answer one of:
- "same": the same registered body: the same CSR-1, 12A or FCRA number, or the same name in the same place.
  Give its candidate_id.
- "related": plausibly tied to one candidate: a branch, chapter or state unit, a renamed body, or the trust behind
  a society. Give that candidate_id.
- "different": no candidate is the same or related: a different state or a different number shows it. Sharing
  common words ("Foundation", "Trust", "Society", "Seva", "Vikas") is not a tie.
- "unsure": you cannot tell, including when neither side gives a state, address or number.
confidence is 0 to 1. Give one sentence of reason."""

NAME_PROMPTS = {"funders": NAME_PROMPT, "orgs": NGO_NAME_PROMPT}

# Only public numbers reach the model: its reason is shown in Review and the queue.
CANDIDATES = {
    "funders": "SELECT id, name, aliases, cin, website, funder_type AS type FROM funders WHERE id = ANY(%s) ORDER BY id",
    "orgs": "SELECT o.id, o.name, o.aliases, o.website, "
            "coalesce(CASE WHEN l.kind = 'state' THEN l.name END, CASE WHEN s.kind = 'state' THEN s.name END) AS state, "
            "o.registered_address, (SELECT jsonb_object_agg(t, v) FROM (SELECT i.id_type AS t, "
            "string_agg(i.id_value, ', ' ORDER BY i.id_value) AS v FROM org_identifiers i WHERE i.org_id = o.id "
            "AND i.id_value IS NOT NULL AND i.is_public AND i.is_current GROUP BY i.id_type) n) AS identifiers "
            "FROM orgs o LEFT JOIN locations l ON l.id = o.registered_location_id "
            "LEFT JOIN locations s ON s.id = l.parent_id WHERE o.id = ANY(%s) ORDER BY o.id",
}


class NameVerdict(BaseModel):
    verdict: Literal["same", "related", "different", "unsure"]
    candidate_id: int | None = None
    confidence: float = 0.0
    reason: str = ""


def _line(candidate: dict[str, Any]) -> str:
    return "- " + "; ".join(f"{k}={v}" for k, v in candidate.items() if v not in (None, "", [], {}))


async def name_only(name: str, ids: list[int], pool: Any = None, table: str = "funders",
                    known: dict[str, Any] | None = None) -> NameVerdict | None:
    """One call over every candidate, on the name and any `known` list fields; None when off, failed or none is left.
    NAME_ONLY_REJECT was set on funders; for orgs it is measured on the NGO pool's first trial."""
    spec = get_settings().identity_model
    if not spec or not ids:
        return None
    async with (pool or get_pool()).connection() as conn:
        held = [dict(r) for r in await (await conn.execute(CANDIDATES[table], (ids,))).fetchall()]
    if not held:
        return None
    facts = "; ".join(f"{k}={v}" for k, v in (known or {}).items() if v not in (None, ""))
    try:
        model = resolve_model(spec).with_structured_output(NameVerdict, method="json_schema")
        verdict = await model.ainvoke([
            ("system", NAME_PROMPTS[table]),
            ("user", f"Name from the list: {name}\n" + (f"Known about it: {facts}\n" if facts else "")
                     + "\nCandidates:\n" + "\n".join(_line(c) for c in held)),
        ])
    except Exception:  # an unanswered check leaves the name with a person
        logger.exception("name-only identity check failed for %s", name)
        return None
    if not isinstance(verdict, NameVerdict):  # an unparsed answer comes back as None, not an exception
        logger.warning("name-only identity check gave no answer for %s", name)
        return None
    score_answer("identity_verdict", {"same": 1.0, "related": 0.75, "unsure": 0.5, "different": 0.0}[verdict.verdict],
                 comment=f"name only: {name}: {verdict.verdict} {verdict.candidate_id}: {verdict.reason}")
    return verdict
