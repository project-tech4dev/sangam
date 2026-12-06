"""What an adapter or a sub-agent may propose. The writer accepts nothing else."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from typing import Any, ClassVar, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core import fx
from app.ingest.research.expectations import activity_kind

FISCAL_YEAR = re.compile(r"^FY\d{4}-\d{2}$")
# What an inferred domain and theme rest on (funder_activity.classified_by).
ClassifiedBy = Literal["filed_sector", "project_name", "partner", "report"]
ImplementationMode = Literal["direct", "implementing_agency", "own_trust_or_section8", "not_stated"]
# A company's Corporate Identity Number: listing status, industry code, state, year, type, serial.
CIN_FORMAT = re.compile(r"[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}")

# The evidence tier (C7), 0033's CHECK values. Research may not claim 'manual_check' (a staff member's
# registry check) or 'seed' (seed.py's), so findings take the narrower FindingSourceType.
SOURCE_TYPES: tuple[str, ...] = ("registry", "org_document", "funder", "staff_dataset", "manual_check",
                                 "prior_research", "aggregator", "seed")
SourceType = Literal["registry", "org_document", "funder", "staff_dataset", "manual_check",
                     "prior_research", "aggregator", "seed"]
FindingSourceType = Literal["registry", "org_document", "funder", "staff_dataset", "prior_research",
                            "aggregator"]
EvidenceTier = Literal["evidenced", "claimed"]
# Never evidence on their own; the tables CHECK the same rule.
ALWAYS_CLAIMED = frozenset({"aggregator", "prior_research"})


def check_tier(source_type: str | None, evidence_tier: str | None) -> None:
    """Both or neither, and an unverifiable source is only ever claimed: a CheckViolation would abort the promotion."""
    if (source_type is None) != (evidence_tier is None):
        raise ValueError("source_type and evidence_tier come together: name both or neither")
    if source_type in ALWAYS_CLAIMED and evidence_tier != "claimed":
        raise ValueError(f"a {source_type} value is always 'claimed', never 'evidenced'")


# org_identifiers.status (0033). 'applied' is not a registration and 'check_blocked' never means valid.
IDENTIFIER_STATUSES: tuple[str, ...] = (
    "applied", "provisional", "registered", "expired", "suspended", "cancelled", "surrendered",
    "not_available", "not_found", "check_blocked",
)
IdentifierStatus = Literal["applied", "provisional", "registered", "expired", "suspended", "cancelled",
                           "surrendered", "not_available", "not_found", "check_blocked"]
# A status about a number cannot be recorded without one.
NEEDS_A_NUMBER = frozenset({"provisional", "registered", "expired", "suspended", "cancelled", "surrendered"})


def check_registration(
    id_value: str | None, application_ref: str | None, status: str, evidence_tier: str | None = None
) -> None:
    # "We are 80G registered" with no number is a claim worth keeping; the dossier counts it current only with one.
    claimed = status == "registered" and evidence_tier == "claimed"
    if status in NEEDS_A_NUMBER and not id_value and not claimed:
        raise ValueError(f"status {status!r} needs the registration's number, unless it is 'claimed'; "
                         "an application is 'applied'")
    if status == "applied" and not (id_value or application_ref):
        raise ValueError("an application needs its number or its acknowledgement (application_ref)")


def http_url(v: str | None) -> str | None:
    """A website is rendered as a link, so anything but an http(s) URL (javascript:, data:) is refused."""
    if v is None or not v.strip():
        return None
    v = v.strip()
    if not re.match(r"https?://[^\s/]", v, re.IGNORECASE):
        raise ValueError(f"website must be an http(s) URL, got {v!r}")
    return v


def distinct_names(v: list[str]) -> list[str]:
    """Each spelling once, case-insensitively, in the order found; blanks dropped."""
    out: list[str] = []
    seen: set[str] = set()
    for name in (n.strip() for n in v):
        if name and name.lower() not in seen:
            seen.add(name.lower())
            out.append(name)
    return out


# A foreign funder's registry numbers, the keys 0071's CHECK allows; funders_ein_key makes an EIN unique.
EXTERNAL_ID_KEYS = ("ein", "uk_charity_no", "oscr_no", "rsin", "iati_org_id", "oecd_donor_code")
ExternalIdKey = Literal[*EXTERNAL_ID_KEYS]
EIN_FORMAT = re.compile(r"^(\d{2})-?(\d{7})$")


def normalise_external_ids(ids: dict[str, str]) -> dict[str, str]:
    """One spelling per number, so a re-run matches: an EIN is NN-NNNNNNN, and a bad one is refused."""
    out = {}
    for key, value in ids.items():
        v = value.strip()
        if key == "ein":
            m = EIN_FORMAT.fullmatch(v)
            if not m:
                raise ValueError(f"{value!r} is not an EIN: nine digits, e.g. '13-1684331'. Never guess one")
            v = f"{m.group(1)}-{m.group(2)}"
        if v:
            out[key] = v
    return out


def normalise_cin(v: str) -> str:
    """One spelling per CIN: upper case, no spaces. The MCA prints it both ways."""
    return re.sub(r"\s+", "", v).upper()


class Provenance(BaseModel):
    """Every fact row carries its source. A record without one is never written."""

    model_config = ConfigDict(extra="forbid")

    source_url: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    fetched_at: datetime
    as_of: str | None = None
    archive_url: str | None = None
    # Only the baseline tables have these two columns; the writers that target
    # a table without them simply do not pass them.
    content_hash: str | None = None
    extractor_version: str | None = None
    # 1 official, 2 own, 3 third party (#512); None for a record no finding classed.
    source_class: Literal[1, 2, 3] | None = None

    @field_validator("source_url")
    @classmethod
    def _http_only(cls, v: str) -> str:
        if not v.startswith(("http://", "https://")):
            raise ValueError(f"source_url must be an http(s) URL, got {v!r}")
        return v


class Tiered(BaseModel):
    """The evidence tier, optional; the org-only records redeclare it as required."""

    source_type: SourceType | None = None
    evidence_tier: EvidenceTier | None = None

    @model_validator(mode="after")
    def _a_whole_tier(self) -> Tiered:
        check_tier(self.source_type, self.evidence_tier)
        return self


# An article's subject is often a market, not an organisation. "NSE-listed
# companies spent Rs 22,212 crore" is a real sentence with a real number and no
# funder in it, and writing it as one puts a fictional entity in the catalog.
_AGGREGATE = re.compile(
    r"\b(companies|corporates|firms|enterprises|psus|organisations|organizations"
    r"|conglomerates|entities|listed|india inc|corporate india|sector|industry"
    r"|top\s+\d+|nifty|sensex|bse|nse)\b",
    re.IGNORECASE,
)


def reject_if_aggregate(name: str) -> str:
    """A class of companies is not a funder. Raises so no path can write one."""
    if _AGGREGATE.search(name):
        raise ValueError(
            f"{name!r} names a group of companies, not one organisation. A market total "
            f"is not a funder's spend; report it, do not record it as an entity."
        )
    return name


# A researcher's note in a name becomes the funder's name and its URL: "X (CSR arm; separate trust)".
_NOTE = re.compile(r";|\b(trading as|formerly|now known|erstwhile|merger with|merged with|w\.e\.f)\b", re.IGNORECASE)
# Case-sensitive, so a branch, a unit or an acronym in brackets stays a name: "(Delhi Branch)", "(CSR)".
_NOTE_IN_BRACKETS = re.compile(
    r"\([^()]*(:|\boffice,|\b(renamed|separate|operations|merger|effective|registered as|now|parent|giving|entity|filer"
    r"|related|distinct|(arm|wing|unit|division) of|CSR (arm|wing|division|unit))\b)[^()]*\)"
    # A note may open with a capital: "(Now Y Limited)", "(CSR Arm of Y)". Only as the first word, never all caps.
    r"|\(\s*(CSR )?(Now|Renamed|Separate|Merger|Registered [Aa]s|(Arm|Wing|Unit|Division) [Oo]f)\b"
)
NOTE_IN_NAME = ("is a name with a note in it. Give the name alone, as the source prints it; a former or trading "
                "name goes in aliases on its own, and the note goes in the summary.")


def note_in_name(name: str | None) -> bool:
    return bool(name and (_NOTE.search(name) or _NOTE_IN_BRACKETS.search(name)))


def _fiscal_year(v: str) -> str:
    if not FISCAL_YEAR.match(v):
        raise ValueError(f"fiscal_year must look like 'FY2023-24', got {v!r}")
    return v


def fiscal_year_of(d: date) -> str:
    """The Indian fiscal year (April to March) a date falls in, by 0034's rule: 2019-03-31 is 'FY2018-19'."""
    y = d.year if d.month >= 4 else d.year - 1
    return f"FY{y}-{(y + 1) % 100:02d}"


PERIOD_SHAPES = "'FY2024-25', 'CY2025', 'cumulative to 2025-03-31' or 'as of 2025-03-31'"
_PERIOD_FY = re.compile(r"^fy ?(\d{4})-(\d{2}|\d{4})$")
_PERIOD_CY = re.compile(r"^(?:cy|calendar year) ?(\d{4})(?: \((.*)\))?$")
_PERIOD_TO = re.compile(r"^(cumulative to|as of|as on) (.+)$")
_DASH = re.compile(r" ?[-–—] ?")


def _period_fy(text: str) -> str | None:
    if not (m := _PERIOD_FY.match(text)):
        return None
    start, end = int(m[1]), int(m[2])
    if end != (start + 1 if end >= 1000 else (start + 1) % 100):
        return None
    return f"FY{start}-{(start + 1) % 100:02d}"


def _period_date(text: str) -> date | None:
    """2025-03-31, 31 March 2025, or March 2025 as its last day; FY2022-23 ends on 2023-03-31."""
    if fy := _period_fy(text):
        return date(int(fy[2:6]) + 1, 3, 31)
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %Y", "%b %Y"):
        try:
            d = datetime.strptime(text, fmt).replace(tzinfo=UTC).date()
        except ValueError:
            continue
        if "%d" in fmt:
            return d
        return date(d.year + d.month // 12, d.month % 12 + 1, 1) - timedelta(days=1)
    return None


def shape_period(value: str) -> str | None:
    """A metric period in one of PERIOD_SHAPES, or None when the text cannot be rewritten exactly."""
    # Reports print "FY 2024–25" and "FY 2024 - 25" as often as FY2024-25.
    text = _DASH.sub("-", " ".join(value.split()).lower())
    if fy := _period_fy(text):
        return fy
    if m := _PERIOD_CY.match(text):
        # "calendar year 2025 (Geschäftsjahr 2025)": the aside may only repeat the year.
        if m[2] is not None and set(re.findall(r"\d+", m[2])) - {m[1]}:
            return None
        return f"CY{m[1]}"
    if (m := _PERIOD_TO.match(text)) and (d := _period_date(m[2])):
        return f"{'as of' if m[1] == 'as on' else m[1]} {d.isoformat()}"
    return None


FunderType = Literal["csr_company", "csr_foundation", "private_foundation", "hni", "intermediary",
                     "international_agency", "bilateral_multilateral", "government", "other"]
# Briefs saved before 0064 still carry the old values; promote reads them as the new ones.
LEGACY_FUNDER_TYPES = {"corporate_csr": "csr_company", "corporate_foundation": "csr_foundation",
                       "family_trust": "private_foundation", "family_trust_network": "private_foundation"}


def current_funder_type(v: Any) -> str | None:
    """An old or unknown label as one of the nine, the way 0064 mapped stored rows."""
    if not isinstance(v, str) or not v.strip():
        return None
    v = LEGACY_FUNDER_TYPES.get(v, v)
    return v if v in get_args(FunderType) else "other"


def legacy_india_csr(funder_type: Any, bound: bool | None) -> bool | None:
    """An old brief's section_135_bound as india_csr: a corporate funder's false is unknown again, as in 0070."""
    if bound is False and current_funder_type(funder_type) in ("csr_company", "csr_foundation"):
        return None
    return bound


def new_funder_india_csr(funder_type: Any, india_csr: bool | None, money_origin: Any = None) -> bool | None:
    """A new Indian corporate funder with no finding is assumed Section 135 money; foreign money never is."""
    if india_csr is None and current_funder_type(funder_type) in ("csr_company", "csr_foundation") \
            and money_origin != "foreign":
        return True
    return india_csr


class Tags(BaseModel):
    """Taxonomy codes the research gave, already checked against the vocabulary; the writer resolves them."""

    themes: list[str] = Field(default_factory=list)
    populations: list[str] = Field(default_factory=list)
    lenses: list[str] = Field(default_factory=list)
    tag_note: str | None = None


class FunderRecord(Provenance, Tags):
    kind: Literal["funder"] = "funder"
    name: str = Field(min_length=2)
    funder_type: FunderType | None = None
    website: str | None = None
    india_csr: bool | None = None
    money_origin: Literal["domestic", "foreign", "mixed", "unknown"] | None = None
    money_origin_source: str | None = None
    parent_name: str | None = None
    """The company a foundation belongs to. Resolved to funders.parent_id by the
    caller, which reports it rather than inventing a row when it will not
    resolve: Axis Bank Foundation and Axis Bank Limited are two rows and a link,
    never one row, and a placeholder parent is a fact nobody sourced."""
    external_ids: dict[ExternalIdKey, str] = Field(default_factory=dict)
    match_ids: dict[ExternalIdKey, str] = Field(default_factory=dict)
    """Registry numbers only a third party gave: they find or rule out a funder, and are never written."""
    cin: str | None = None
    """Corporate funders only. Normalised here and refused on the finding, so a malformed CIN costs
    one field at save time rather than the whole funder at promotion."""
    aliases: list[str] = Field(default_factory=list)
    intake_mode: Literal["open", "rolling", "invitation_only", "rfp_only", "closed", "unknown"] | None = None
    funds_external: bool | None = None
    typical_duration_months: int | None = Field(default=None, gt=0)
    grant_size_min: float | None = Field(default=None, ge=0, description="INR")
    grant_size_max: float | None = Field(default=None, ge=0, description="INR")
    legal_form: str | None = None
    founded_year: int | None = None
    registered_address: str | None = None
    claimed_fields: dict[str, str] = Field(default_factory=dict)
    """Each identity field only a third party gave, with that source's host (funders.claimed_fields)."""

    @field_validator("cin")
    @classmethod
    def _one_spelling(cls, v: str | None) -> str | None:
        return normalise_cin(v) if v else None

    @field_validator("external_ids", "match_ids")
    @classmethod
    def _one_id_spelling(cls, v: dict[str, str]) -> dict[str, str]:
        return normalise_external_ids(v)

    @field_validator("funder_type", mode="before")
    @classmethod
    def _current_type(cls, v: str | None) -> str | None:
        return current_funder_type(v)

    @field_validator("aliases")
    @classmethod
    def _distinct(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for alias in (a.strip() for a in v):
            if alias and alias.lower() not in seen:
                seen.add(alias.lower())
                out.append(alias)
        return out

    @field_validator("name")
    @classmethod
    def _one_organisation(cls, v: str) -> str:
        return reject_if_aggregate(v)


class FunderCsrYearRecord(Provenance):
    """Amounts are INR, not crore. funder_csr_years declares INR, and an article
    printing "Rs 530.11 crore" is 5_301_100_000 — the conversion happens once,
    in the extractor."""

    kind: Literal["funder_csr_year"] = "funder_csr_year"
    funder_name: str = Field(min_length=2)
    fiscal_year: str
    prescribed_csr: float | None = None
    total_spent: float | None = None
    average_net_profit: float | None = None
    unspent_transferred: float | None = None
    # Items 6(a)-(c) and 6(f) of the statutory annexure. The researcher has
    # always collected these; until now the writer dropped them silently.
    spent_on_projects: float | None = None
    admin_overheads: float | None = None
    impact_assessment_cost: float | None = None
    excess_spent: float | None = None
    local_area_spent: float | None = None
    impact_assessment_done: bool | None = None
    section_135_applicable: bool | None = None
    notes: str | None = None

    @field_validator("funder_name")
    @classmethod
    def _one_organisation(cls, v: str) -> str:
        return reject_if_aggregate(v)

    @field_validator("fiscal_year")
    @classmethod
    def _format(cls, v: str) -> str:
        if not FISCAL_YEAR.match(v):
            raise ValueError(f"fiscal_year must look like 'FY2023-24', got {v!r}")
        return v

    @field_validator(
        "prescribed_csr", "total_spent", "average_net_profit", "unspent_transferred",
        "spent_on_projects", "admin_overheads", "impact_assessment_cost", "excess_spent",
        "local_area_spent",
    )
    @classmethod
    def _non_negative(cls, v: float | None) -> float | None:
        if v is not None and v < 0:
            raise ValueError("CSR amounts cannot be negative")
        return v


class Original(BaseModel):
    """A foreign amount as the source printed it; `amount` beside it is always INR."""

    amount_original: float | None = Field(default=None, ge=0)
    currency: Literal[fx.CURRENCIES] | None = None


class FunderCsrSpendRecord(Provenance, Original):
    """One spend line: a project, or an aggregate of several. Never both, and never divided."""

    kind: Literal["funder_csr_spend"] = "funder_csr_spend"
    activity_kind: ClassVar[str] = activity_kind("csr_spend")
    funder_name: str = Field(min_length=2)
    fiscal_year: str
    amount: float = Field(ge=0, description="INR")
    outlay: float | None = Field(default=None, ge=0, description="INR")
    project_name: str | None = None
    project_count: int | None = None
    state: str | None = None
    district: str | None = None
    program_name: str | None = None
    designation: str | None = None
    implementation_mode: ImplementationMode | None = None
    partner_name: str | None = None
    partner_csr1: str | None = None
    is_ongoing: bool | None = None
    notes: str | None = None
    domain: str
    theme: str | None = None
    classified_by: ClassifiedBy
    classification_note: str | None = None

    _fy = field_validator("fiscal_year")(lambda v: _fiscal_year(v))
    _org = field_validator("funder_name")(lambda v: reject_if_aggregate(v))


class FunderFootprintRecord(Provenance):
    """Where a theme actually ran. A line needs a place, so a place that will not resolve is a line
    that cannot be written — say so, do not guess."""

    kind: Literal["funder_footprint"] = "funder_footprint"
    activity_kind: ClassVar[str] = activity_kind("footprint")
    funder_name: str = Field(min_length=2)
    fiscal_year: str
    state: str = Field(min_length=2)
    district: str | None = None
    program_name: str | None = None
    name_as_printed: str | None = None
    notes: str | None = None

    _fy = field_validator("fiscal_year")(lambda v: _fiscal_year(v))
    _org = field_validator("funder_name")(lambda v: reject_if_aggregate(v))


class FunderLocationRecord(Provenance):
    """A STATED priority. Not evidence that money went there."""

    kind: Literal["funder_location"] = "funder_location"
    funder_name: str = Field(min_length=2)
    state: str = Field(min_length=2)
    district: str | None = None
    role: Literal["registered", "operates", "funds", "priority"] = "priority"
    note: str | None = None

    _org = field_validator("funder_name")(lambda v: reject_if_aggregate(v))


class FunderPartnerRecord(Provenance, Tiered, Original):
    """A named partner and, with an amount, a grant: what the partner received (INR). Without one, NOT proof
    that money changed hands. A multi-year grant is one line: the whole amount, with both dates."""

    kind: Literal["funder_partner"] = "funder_partner"
    activity_kind: ClassVar[str] = activity_kind("partner")
    funder_name: str = Field(min_length=2)
    fiscal_year: str
    partner_name: str = Field(min_length=2)
    partner_canonical: str | None = None
    partner_kind: str | None = None
    partner_csr1: str | None = None
    project_name: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    relationship_status: Literal["active", "concluded", "unconfirmed", "dormant"] | None = None
    outlay: float | None = Field(default=None, ge=0, description="INR")
    amount: float | None = Field(default=None, ge=0, description="INR")
    program_name: str | None = None
    notes: str | None = None

    _fy = field_validator("fiscal_year")(lambda v: _fiscal_year(v))
    _org = field_validator("funder_name")(lambda v: reject_if_aggregate(v))


class FunderProgrammeSpendRecord(Provenance, Original):
    """The funder's own programme total for a year (D12)."""

    kind: Literal["funder_programme_spend"] = "funder_programme_spend"
    activity_kind: ClassVar[str] = activity_kind("programme_spend")
    funder_name: str = Field(min_length=2)
    fiscal_year: str
    program_name: str = Field(min_length=2)
    amount: float = Field(ge=0, description="INR")
    domain: str
    theme: str | None = None
    classified_by: ClassifiedBy
    classification_note: str | None = None
    notes: str | None = None

    _fy = field_validator("fiscal_year")(lambda v: _fiscal_year(v))
    _org = field_validator("funder_name")(lambda v: reject_if_aggregate(v))


class ProgramRecord(Provenance, Tiered, Tags):
    kind: Literal["program"] = "program"
    entity_name: str = Field(min_length=2)
    name: str = Field(min_length=2)
    program_kind: Literal["theme", "programme", "component", "phase", "project"] = "programme"
    parent_name: str | None = None
    description: str | None = None
    status: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_enabler: bool | None = None

    _org = field_validator("entity_name")(lambda v: reject_if_aggregate(v))


class MetricRecord(Provenance, Tiered):
    kind: Literal["metric"] = "metric"
    entity_name: str = Field(min_length=2)
    name: str = Field(min_length=2)
    value: float | None = None
    target: float | None = None
    unit: str | None = None
    period: str | None = None
    stage: str | None = None
    method: str | None = None
    is_self_reported: bool = True
    baseline: float | None = None
    comparison_value: float | None = None
    chain_key: str | None = None
    sequence: int | None = None
    program_name: str | None = None
    state: str | None = None
    district: str | None = None
    notes: str | None = None

    _org = field_validator("entity_name")(lambda v: reject_if_aggregate(v))


class ContactRecord(Provenance, Tiered):
    """Publicly disclosed roles, and a shared mailbox when one is published.

    Phone is still deliberately absent, and `email` reaches this record only
    after ContactFinding refused anything that reads as an individual's
    address. The SQL catalog still omits both columns, so Ask Sangam cannot
    select them.
    """

    kind: Literal["contact"] = "contact"
    entity_name: str = Field(min_length=2)
    name: str = Field(min_length=2)
    contact_kind: Literal["office_bearer", "programme", "grants", "other"] = "other"
    role: str | None = None
    email: str | None = None
    is_role_mailbox: bool = False
    notes: str | None = None

    _org = field_validator("entity_name")(lambda v: reject_if_aggregate(v))


# The headings an eligibility document's text sits under. Matched BY HAND to 0031, which writes the
# same three when it moves funder_eligibility rows into documents, plus "## Notes" for migrated rows only.
ELIGIBILITY_SECTIONS = (
    ("statutory_restatement", "Statutory restatement"),
    ("own_bar", "Its own bar"),
    ("disqualifiers", "Disqualifiers"),
)
NOT_STATED = "Not stated. The page was read and sets out no eligibility for applicants."


class EligibilityGuidelineRecord(Provenance):
    """One funder_eligibility documents row: the guideline text, verbatim."""

    kind: Literal["eligibility_guideline"] = "eligibility_guideline"
    doc_type: ClassVar[str] = "funder_eligibility"
    funder_name: str = Field(min_length=2)
    title: str = Field(min_length=4)
    statutory_restatement: str | None = None
    own_bar: str | None = None
    disqualifiers: str | None = None
    not_stated: bool = False

    _org = field_validator("funder_name")(lambda v: reject_if_aggregate(v))

    def content_md(self) -> str:
        if self.not_stated:
            return NOT_STATED
        return "\n\n".join(
            f"## {heading}\n\n{text.strip()}"
            for field, heading in ELIGIBILITY_SECTIONS
            if (text := getattr(self, field))
        )


class RfpRecord(Provenance):
    """An open call for proposals. The one concept an NGO can act on today."""

    kind: Literal["rfp"] = "rfp"
    funder_name: str = Field(min_length=2)
    title: str = Field(min_length=4)
    status: Literal["open", "closed", "removed"] = "open"
    url: str | None = None
    deadline: date | None = None
    amount_min: float | None = Field(default=None, ge=0, description="INR")
    amount_max: float | None = Field(default=None, ge=0, description="INR")
    eligibility: list[str] = Field(default_factory=list)
    state: str | None = None
    district: str | None = None
    sector: str | None = None

    _org = field_validator("funder_name")(lambda v: reject_if_aggregate(v))

    @model_validator(mode="after")
    def _band_is_the_right_way_round(self) -> RfpRecord:
        both = self.amount_min is not None and self.amount_max is not None
        if both and self.amount_max < self.amount_min:
            raise ValueError(
                f"grant band is inverted: min {self.amount_min} above max {self.amount_max}"
            )
        return self


# --- The org side ------------------------------------------------------------
#
# An organisation that RECEIVES money. Same writer discipline as the funder
# records: typed, provenance-carrying, and refusing anything the writer cannot
# turn into a column.

ORG_ID_TYPES = frozenset({"pan", "12a", "80g", "fcra", "csr1", "darpan", "cin", "reg_no"})


class OrgRecord(Provenance, Tiered, Tags):
    """An NGO. `identifiers` is only the type-to-number map the matcher resolves on."""

    kind: Literal["org"] = "org"
    name: str = Field(min_length=2)
    org_kind: Literal["cso", "intermediary", "government"] | None = None
    """None, not "cso". orgs.org_kind is NOT NULL DEFAULT 'cso', so a default
    here would reach write_org as a stated finding and contradict every
    intermediary and government row the cohort holds."""
    legal_form: str | None = None
    registration_date: date | None = None
    registered_address: str | None = None
    parent_name: str | None = None
    website: str | None = None
    description: str | None = None
    aliases: list[str] = Field(default_factory=list)
    staff_count: int | None = Field(default=None, ge=0)
    staff_count_note: str | None = None
    identifiers: dict[str, str] = Field(default_factory=dict)
    """12A, 80G and FCRA; a funder has no room for them."""
    source_type: SourceType
    evidence_tier: EvidenceTier

    _names = field_validator("aliases")(lambda v: distinct_names(v))
    _site = field_validator("website")(lambda v: http_url(v))

    @field_validator("name")
    @classmethod
    def _one_organisation(cls, v: str) -> str:
        return reject_if_aggregate(v)

    @field_validator("identifiers")
    @classmethod
    def _known_types(cls, v: dict[str, str]) -> dict[str, str]:
        unknown = sorted(set(v) - ORG_ID_TYPES)
        if unknown:
            raise ValueError(
                f"unknown identifier types: {unknown}; allowed: {sorted(ORG_ID_TYPES)}"
            )
        return v


class OrgFinancialsRecord(Provenance, Tiered):
    """Amounts are INR, like every other record here. The org analogue of
    FunderCsrYearRecord: one row per fiscal year, keyed on (org_id, fiscal_year)."""

    kind: Literal["org_financials"] = "org_financials"
    entity_name: str = Field(min_length=2)
    fiscal_year: str
    total_income: float | None = None
    program_spend: float | None = None
    non_program_spend: float | None = None
    foreign_contribution: float | None = None
    foreign_unspent: float | None = None
    is_audited: bool | None = None
    notes: str | None = None
    source_type: SourceType
    evidence_tier: EvidenceTier

    _fy = field_validator("fiscal_year")(lambda v: _fiscal_year(v))
    _one = field_validator("entity_name")(lambda v: reject_if_aggregate(v))


class OrgLocationRecord(Provenance, Tiered):
    """Where an NGO is registered or works. org_locations.role has no
    'priority' value, unlike the funder side — an NGO states where it works,
    not where it would like to fund."""

    kind: Literal["org_location"] = "org_location"
    entity_name: str = Field(min_length=2)
    state: str = Field(min_length=2)
    district: str | None = None
    role: Literal["registered", "operates", "funds"] = "operates"
    program_name: str | None = None
    note: str | None = None
    source_type: SourceType
    evidence_tier: EvidenceTier

    _one = field_validator("entity_name")(lambda v: reject_if_aggregate(v))


class OrgIdentifierRecord(Provenance, Tiered):
    """One registration of an NGO and what is known of it; an application has no number yet."""

    kind: Literal["org_identifier"] = "org_identifier"
    entity_name: str = Field(min_length=2)
    id_type: Literal["pan", "12a", "80g", "fcra", "csr1", "darpan", "cin", "reg_no"]
    id_value: str | None = None
    status: IdentifierStatus
    valid_from: date | None = None
    valid_until: date | None = None
    check_method: Literal["document", "registry", "manual_check", "aggregator"] | None = None
    application_ref: str | None = None
    notes: str | None = None
    source_type: SourceType
    evidence_tier: EvidenceTier

    @field_validator("id_value")
    @classmethod
    def _stripped(cls, v: str | None) -> str | None:
        return (v.strip() or None) if v else None

    @model_validator(mode="after")
    def _a_status_has_what_it_needs(self) -> OrgIdentifierRecord:
        check_registration(self.id_value, self.application_ref, self.status, self.evidence_tier)
        return self


Record = (
    FunderRecord | OrgRecord | OrgIdentifierRecord | OrgFinancialsRecord | OrgLocationRecord
    | FunderCsrYearRecord | FunderCsrSpendRecord
    | FunderFootprintRecord | FunderLocationRecord | FunderPartnerRecord | FunderProgrammeSpendRecord
    | ProgramRecord
    | MetricRecord | ContactRecord | RfpRecord | EligibilityGuidelineRecord
)
