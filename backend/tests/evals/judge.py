"""The rubric judge: five 0–5 scores and a critical-failure flag per answer, blind to which arm wrote it."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from tests.evals.arms import Evidence
from tests.evals.claims import Claim, evidence_text
from tests.evals.report import DIMENSIONS, cost

# Pinned, like the claim checker: arms must be judged by the same model whatever the local tiers say.
JUDGE_MODEL = "claude-sonnet-5-5"
JUDGE_EFFORT = "medium"
PROMPT = (Path(__file__).parent / "judge_prompt.md").read_text()
# One pass over the template, so a page that contains "{answer}" is not filled in a second time.
FIELD = re.compile(r"\{(question|persona|intent|success_criteria|reference_facts|evidence|claim_check|answer)\}")

# A private row is a critical failure only for someone who may not read it.
PERSONA_READS = {
    "staff": "staff: may read every row, private ones included",
    "steward": "steward of {org}: may read public rows and {org}'s own private rows",
    "no_org": "signed in with no organisation: may read public rows only",
}

Score = Field(ge=0, le=5)


class Reasoning(BaseModel):
    correctness: str
    groundedness: str
    completeness: str
    relevance: str
    usefulness: str


class Rubric(BaseModel):
    correctness_score: int = Score
    groundedness_score: int = Score
    completeness_score: int = Score
    relevance_score: int = Score
    usefulness_score: int = Score
    unsupported_claims: list[str]
    missing_information: list[str]
    misleading_inferences: list[str]
    critical_failure: bool
    critical_failure_reason: str | None
    reasoning: Reasoning
    suggested_improvements: list[str]

    def scores(self) -> dict[str, int]:
        return {d: getattr(self, f"{d}_score") for d in DIMENSIONS}


def prompt(case: dict[str, Any], answer: str, evidence: list[Evidence], claims: list[Claim]) -> str:
    """The template filled for one answer; it never names the arm or its model."""
    checked = [f"- {c.funder}: {c.claim} ({c.kind}) → {c.verdict}" for c in claims]
    fields = {
        "question": case["question"],
        "persona": PERSONA_READS[case.get("persona", "staff")].format(org=case.get("org", "their organisation")),
        "intent": case.get("intent", "discover"),
        "success_criteria": "\n".join(f"- {s}" for s in case.get("success_criteria", [])) or "(none given)",
        "reference_facts": json.dumps(case["reference_facts"], ensure_ascii=False)
        if case.get("reference_facts") else "(none)",
        "evidence": evidence_text(evidence)[0],
        "claim_check": "\n".join(checked) or "(no funder claims)",
        "answer": answer,
    }
    return FIELD.sub(lambda m: fields[m.group(1)], PROMPT)


async def judge(case: dict[str, Any], answer: str, evidence: list[Evidence], claims: list[Claim],
                client: Any = None) -> tuple[Rubric, float]:
    """The rubric and what the judging cost, in USD."""
    from anthropic import AsyncAnthropic

    client = client or AsyncAnthropic()
    response = await client.messages.parse(
        model=JUDGE_MODEL,
        max_tokens=16000,
        messages=[{"role": "user", "content": prompt(case, answer, evidence, claims)}],
        output_config={"effort": JUDGE_EFFORT},
        output_format=Rubric,
    )
    if response.parsed_output is None:
        raise ValueError(f"the judge returned no rubric (stop_reason {response.stop_reason})")
    u = response.usage
    usd = cost({"input_tokens": u.input_tokens, "output_tokens": u.output_tokens}, JUDGE_MODEL)
    return response.parsed_output, usd
