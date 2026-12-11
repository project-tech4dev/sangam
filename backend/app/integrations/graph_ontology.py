"""The only entity and relationship types the knowledge graph holds; anything else is dropped at extraction."""

from __future__ import annotations

from pydantic import BaseModel, Field

DEFAULT_GROUP = "sangam"  # the catalog is synced here, so documents added here merge into Sangam's own records


class Organization(BaseModel):
    """A civil-society organisation that delivers work on the ground: an NGO, CSO, trust, society, Section 8
    company, cooperative, self-help group federation or community institution. Not a body whose main role is
    giving money (that is a Funder), not a government department, not a for-profit company."""

    org_kind: str | None = Field(None, description="ngo, trust, society, section8, cooperative, cbo or other")


class Funder(BaseModel):
    """A body that gives money to organisations or programmes: a company's CSR arm, a philanthropic foundation,
    a grant-making trust, a bilateral or multilateral agency, or a government grant scheme."""

    funder_kind: str | None = Field(None, description="csr, foundation, trust, government, bilateral or other")


class Location(BaseModel):
    """A place someone works in or is registered in: a country, an Indian state or union territory, a
    district, block or village. Not a street address, building, office or venue."""

    level: str | None = Field(None, description="country, state, district, block or village")
    state: str | None = Field(None, description="the Indian state it is in, for a district, block or village")


class Program(BaseModel):
    """A named programme or project an organisation or funder runs, e.g. "Read India" or "Mission Antyodaya".
    Not a one-off event, a report, or a generic activity like "training"."""

    status: str | None = Field(None, description="active, completed or planned")


class Theme(BaseModel):
    """A development sector or theme an organisation, funder or programme works on, named exactly as in
    Sangam's taxonomy (a domain, a theme or a sub-theme). Something the taxonomy does not name is not a Theme."""


class Person(BaseModel):
    """A named founder, director, CEO, trustee or programme lead of an organisation or funder. Not
    beneficiaries, authors, staff without a leadership role, or anyone named only in passing."""

    role: str | None = Field(None, description="their role, e.g. founder, CEO, trustee")


class Funds(BaseModel):
    """A funder gives money to an organisation or a programme."""

    amount_inr: float | None = Field(None, description="amount in rupees; convert lakh and crore")
    fiscal_year: str | None = Field(None, description="e.g. FY2023-24")


class WorksIn(BaseModel):
    """An organisation, funder or programme works in, operates in or is registered in a place."""


class Runs(BaseModel):
    """An organisation or funder runs a programme."""


class FocusesOn(BaseModel):
    """An organisation, funder or programme works on a theme."""


class LocatedIn(BaseModel):
    """A place lies inside a larger place: a district in a state, a state in a country."""


class PartOf(BaseModel):
    """A theme lies inside a broader one: a sub-theme in a theme, a theme in a domain."""


class PartnersWith(BaseModel):
    """Two organisations work together on a programme or as implementing partners."""


class Leads(BaseModel):
    """A person leads, founded or governs an organisation or funder."""

    role: str | None = Field(None, description="their role, e.g. founder, CEO, trustee")


ENTITY_TYPES: dict[str, type[BaseModel]] = {
    "Organization": Organization,
    "Funder": Funder,
    "Location": Location,
    "Program": Program,
    "Theme": Theme,
    "Person": Person,
}

EDGE_TYPES: dict[str, type[BaseModel]] = {
    "FUNDS": Funds,
    "WORKS_IN": WorksIn,
    "RUNS": Runs,
    "FOCUSES_ON": FocusesOn,
    "LOCATED_IN": LocatedIn,
    "PART_OF": PartOf,
    "PARTNERS_WITH": PartnersWith,
    "LEADS": Leads,
}

EDGE_TYPE_MAP: dict[tuple[str, str], list[str]] = {
    ("Funder", "Organization"): ["FUNDS"],
    ("Funder", "Program"): ["FUNDS", "RUNS"],
    ("Organization", "Location"): ["WORKS_IN"],
    ("Funder", "Location"): ["WORKS_IN"],
    ("Program", "Location"): ["WORKS_IN"],
    ("Organization", "Program"): ["RUNS"],
    ("Organization", "Theme"): ["FOCUSES_ON"],
    ("Funder", "Theme"): ["FOCUSES_ON"],
    ("Program", "Theme"): ["FOCUSES_ON"],
    ("Location", "Location"): ["LOCATED_IN"],
    ("Theme", "Theme"): ["PART_OF"],
    ("Organization", "Organization"): ["PARTNERS_WITH"],
    ("Person", "Organization"): ["LEADS"],
    ("Person", "Funder"): ["LEADS"],
}

INSTRUCTIONS = """\
Extract ONLY these kinds of entity: Organization, Funder, Location, Program, Theme, Person. Anything that
fits none of them is not an entity: skip reports, sections, tables, metrics, dates, money amounts, documents,
events, products, generic nouns ("beneficiaries", "the project", "women") and acronyms you cannot expand.
- Use each entity's full official name: "Pratham Education Foundation", not "Pratham" or "the Foundation",
  when the full name appears anywhere in the text.
- A company's CSR arm, a foundation that gives grants, or a government scheme that gives money is a Funder,
  even if it also runs programmes itself.
- Locations are countries, Indian states and union territories, districts, blocks and villages. Use current
  spellings (Odisha, not Orissa; Puducherry, not Pondicherry). Never a street address or a building.
- Money is never an entity: put an amount on the FUNDS relationship, in rupees (1 lakh = 100000,
  1 crore = 10000000).
- A Person is only a named leader (founder, director, CEO, trustee, programme lead) of an organisation or funder.
- A Theme is one of these, spelt exactly as listed, the most specific that fits: {themes}. Work that fits
  none of them is not a Theme.
Relationships may only be FUNDS, WORKS_IN, RUNS, FOCUSES_ON, LOCATED_IN, PART_OF, PARTNERS_WITH or LEADS, between the
entity kinds their descriptions name. Do not record any other kind of relationship."""


def instructions(themes: list[str]) -> str:
    return INSTRUCTIONS.replace("{themes}", ", ".join(themes) if themes else "any recognised development sector")


def entity_type(labels: list[str]) -> str | None:
    return next((label for label in labels if label in ENTITY_TYPES), None)


def edge_allowed(name: str, source_labels: list[str], target_labels: list[str]) -> bool:
    return name in EDGE_TYPE_MAP.get((entity_type(source_labels), entity_type(target_labels)), [])


def extraction_kwargs(themes: list[str]) -> dict:
    """What every add_episode call passes, so documents, episodes and the catalog share one ontology."""
    return {
        "entity_types": ENTITY_TYPES,
        "excluded_entity_types": ["Entity"],
        "edge_types": EDGE_TYPES,
        "edge_type_map": EDGE_TYPE_MAP,
        "custom_extraction_instructions": instructions(themes),
    }
