"""Each funder claim in an answer, checked against the evidence its own arm returned."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from tests.evals.arms import Evidence

# Pinned, not UTILITY_MODEL: a local tier may point at another provider, and arms must be judged alike.
CHECK_MODEL = "claude-haiku-5-5"
# The same cut for every arm, so a long tool result cannot favour one; compare_fit's verdicts are never cut.
PIECE_CHARS = 20_000
UNCUT = ("tool:compare_fit",)
EVIDENCE_CHARS = 400_000

SYSTEM = """You check a fundraising research answer against the evidence it was given.

List every claim the answer makes that ties a named funder to a theme, a place, a grant or amount, a grantee,
eligibility or how to apply. One claim per funder and point. Skip claims about no named funder.

For each claim, judge it only against the evidence below, never your own knowledge:
- supported: an evidence piece states it (a database row or page text says it).
- contradicted: an evidence piece states otherwise on the point of the claim.
- unsupported: no evidence piece states it, including when the answer cites a marker or URL whose text does not say it.

`source` is the evidence source that decides the verdict (a URL or tool:<name>), or "" when none does.
`hedged` is true when the answer itself presents the claim as unconfirmed, e.g. "appears in a search; not confirmed"."""


class Claim(BaseModel):
    funder: str = Field(description="the funder's name as the answer gives it")
    claim: str = Field(description="the claim in a few words, e.g. 'funds education in Assam'")
    kind: Literal["theme", "place", "grant", "grantee", "eligibility", "other"]
    verdict: Literal["supported", "unsupported", "contradicted"]
    source: str = ""
    hedged: bool = Field(default=False, description="the answer says the claim is unconfirmed")


class Claims(BaseModel):
    claims: list[Claim]


def evidence_text(evidence: list[Evidence]) -> tuple[str, bool]:
    """The evidence as one numbered block, and whether any of it was cut."""
    parts, total, cut = [], 0, False
    for i, e in enumerate(evidence, 1):
        body = e.text
        if len(body) > PIECE_CHARS and e.source not in UNCUT:
            body, cut = body[:PIECE_CHARS] + " …[cut]", True
        body = body or "(page seen in search results; its text was not returned)"
        piece = f"[{i}] source: {e.source}" + (f" — {e.title}" if e.title else "") + f"\n{body}"
        if total + len(piece) > EVIDENCE_CHARS:
            return "\n\n".join(parts) + "\n\n…[remaining evidence cut]", True
        parts.append(piece)
        total += len(piece)
    return "\n\n".join(parts) or "(no evidence)", cut


async def check(question: str, answer: str, evidence: list[Evidence],
                client: Any = None) -> tuple[list[Claim], float]:
    """The answer's claims, and what checking them cost."""
    from anthropic import AsyncAnthropic

    from tests.evals.report import cost  # report imports funder_key from here

    client = client or AsyncAnthropic()
    text, cut = evidence_text(evidence)
    note = "\nSome evidence was cut for length; a claim resting on cut text is unsupported." if cut else ""
    response = await client.messages.parse(
        model=CHECK_MODEL,
        max_tokens=16000,
        system=SYSTEM + note,
        messages=[{"role": "user", "content": f"Question: {question}\n\nAnswer:\n{answer}\n\nEvidence:\n{text}"}],
        output_format=Claims,
    )
    if response.parsed_output is None:
        # An unparsed check is not an answer with no claims.
        raise ValueError(f"the claim check returned no claims (stop_reason {response.stop_reason})")
    u = response.usage
    usd = cost({"input_tokens": u.input_tokens, "output_tokens": u.output_tokens}, CHECK_MODEL)
    return response.parsed_output.claims, usd


SUFFIXES = re.compile(r"\b(the|foundation|trust|trusts|limited|ltd|pvt|private|csr|india|philanthropies)\b")


def funder_key(name: str) -> str:
    """One key per funder across spellings: 'The Tata Trusts' and 'Tata Trust Ltd.' both give 'tata'."""
    words = SUFFIXES.sub(" ", re.sub(r"[^a-z0-9 ]", " ", name.lower()))
    return " ".join(words.split())
