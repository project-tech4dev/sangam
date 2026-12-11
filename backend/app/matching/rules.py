"""The six match-v5 criteria, judged in code from two profiles. Pure: no pool, no async, no settings.

repositories/matching.py fills the profiles; rubric.py turns the points into a score.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal

from app.matching import rubric
from app.matching.assessment import Check, Criterion

# Spellings seen in the data. A new one is a one-line change here, not a rule change.
AUDIT_DOC_TYPES = frozenset({"audited_financials", "audit_report", "financial_statement", "financial_statements"})
# org_identifiers.status
HELD = frozenset({"registered", "provisional"})
LAPSED = frozenset({"cancelled", "expired", "suspended", "surrendered"})
INDIA = "India"
# Types whose money may be Section 135 CSR without a recorded answer; any other type with NULL india_csr is not asked.
CSR_POSSIBLE = frozenset({"csr_company", "csr_foundation", "other", "", None})
# Relief, administration and unlabelled spend land here, so sharing it says nothing about fit.
CATCH_ALL_DOMAIN = "domain-others"
# check key -> (label, what to do about it)
ITEMS = {
    "12a": ("12A", "Record the 12A registration"),
    "80g": ("80G", "Record the 80G registration"),
    "csr1": ("CSR Form 1", "Register CSR Form 1 with the MCA and record it"),
    "audits": ("Audited accounts", "Upload three years of audited accounts"),
    "fcra": ("FCRA", "Record the FCRA registration"),
}


@dataclass(frozen=True)
class Location:
    id: int
    kind: str
    name: str
    parent_id: int | None


@dataclass(frozen=True)
class Themes:
    """What a side works on, at three grains; a sub-theme brings its theme, domain and Schedule VII clauses."""

    themes: frozenset[str] = frozenset()  # theme slugs
    clauses: frozenset[str] = frozenset()  # csr_sector slugs
    domains: frozenset[str] = frozenset()
    sub_themes: frozenset[str] = frozenset()

    def __bool__(self) -> bool:
        return bool(self.sub_themes or self.themes or self.clauses or self.grain("domain"))

    def __or__(self, other: Themes) -> Themes:
        return Themes(self.themes | other.themes, self.clauses | other.clauses, self.domains | other.domains,
                      self.sub_themes | other.sub_themes)

    def grain(self, name: str) -> frozenset[str]:
        """'theme', 'clause' or 'domain': the rubric's names for the three grains."""
        found = getattr(self, f"{name}s")
        return found - {CATCH_ALL_DOMAIN} if name == "domain" else found


@dataclass(frozen=True)
class Program:
    id: int
    name: str
    themes: Themes = Themes()


@dataclass(frozen=True)
class Identifier:
    status: str
    id_value: str | None
    is_current: bool | None
    valid_until: date | None
    evidence: str | None
    source_type: str | None


@dataclass(frozen=True)
class PartnerLine:
    """A funder_activity line naming the organisation as its partner."""

    id: int
    funder_id: int
    relationship_status: str | None


@dataclass
class OrgProfile:
    id: int
    name: str
    location_ids: set[int] = field(default_factory=set)
    themes: Themes = Themes()  # its own and its programmes'
    population: set[str] = field(default_factory=set)  # its own and its programmes' population tags
    labels: dict[str, str] = field(default_factory=dict)  # tag slug -> label, for the write-up
    programs: list[Program] = field(default_factory=list)
    # id_type -> its org_identifiers rows
    identifiers: dict[str, list[Identifier]] = field(default_factory=dict)
    # (fiscal_year, is_audited), newest first
    financials: list[tuple[str, bool | None]] = field(default_factory=list)
    total_income: Decimal | None = None  # the latest year that records one, INR
    doc_types: list[str] = field(default_factory=list)
    partner_lines: list[PartnerLine] = field(default_factory=list)
    # Described in chat rather than recorded: what Sangam does not hold about it was never asked, not missing.
    described: bool = False
    # Read under RLS as a non-member: its private papers and internal partner lines are missing, not absent.
    restricted: bool = False
    # Internal partner lines are staff-only even for its members, so a missing line proves nothing.
    lines_hidden: bool = False


@dataclass
class FunderProfile:
    id: int
    name: str
    funder_type: str | None
    india_csr: bool | None
    grant_size_min: Decimal | None = None
    grant_size_max: Decimal | None = None
    location_ids: set[int] = field(default_factory=set)  # stated places, priority among them
    priority_ids: set[int] = field(default_factory=set)
    registered_ids: set[int] = field(default_factory=set)
    themes: Themes = Themes()  # its own tags and its activity lines' classifications
    population: set[str] = field(default_factory=set)
    labels: dict[str, str] = field(default_factory=dict)
    # (activity id, fiscal_year) of its spend and programme lines that carry an amount
    spend: list[tuple[int, str]] = field(default_factory=list)
    # (documents id, criterion) from the funder's 'funder_eligibility' document
    bars: list[tuple[int, str]] = field(default_factory=list)
    money_origin: str | None = None
    # (amount, where it sits in the theme tree) per spend line with a theme tag or, failing that, a clause
    spend_lines: list[tuple[Decimal, Themes]] = field(default_factory=list)
    tagged_spend: Decimal = Decimal(0)  # lines with a theme tag or a clause, each once
    sub_theme_count: int = 0  # the funder's own sub-theme tags
    scanned: bool = False  # read from the web by a quick scan: a place not found is unknown, not none
    filed: bool = False  # has MCA or IATI spend: its spend lines are complete enough to share out
    # (amount, location_id, state_location_id) per spend line with a place; India's id marks a PAN India line
    spend_places: list[tuple[Decimal, int | None, int | None]] = field(default_factory=list)

    @property
    def placed_spend(self) -> Decimal:
        return sum((amount for amount, _, _ in self.spend_places), Decimal(0))


@dataclass
class Finding:
    """A criterion plus what the write-up needs: the card line, actions and what was left out."""

    criterion: Criterion
    line: str
    improve: list[str] = field(default_factory=list)
    not_judged: list[str] = field(default_factory=list)
    gap: str = ""


class Places:
    """The locations table, small enough to walk in memory."""

    def __init__(self, rows: list[Location]):
        self.by_id = {r.id: r for r in rows}

    def kind(self, loc_id: int) -> str | None:
        loc = self.by_id.get(loc_id)
        return loc.kind if loc else None

    def name(self, loc_id: int) -> str:
        loc = self.by_id.get(loc_id)
        return loc.name if loc else str(loc_id)

    def districts(self, ids: set[int]) -> set[int]:
        return {i for i in ids if self.kind(i) == "district"}

    def states(self, ids: set[int]) -> set[int]:
        # A district's state is its parent; never take a state's parent, which is the country.
        found = {i for i in ids if self.kind(i) == "state"}
        for i in self.districts(ids):
            parent = self.by_id[i].parent_id
            if parent is not None and self.kind(parent) == "state":
                found.add(parent)
        return found

    def regions(self, ids: set[int]) -> set[int]:
        return {i for i in ids if self.kind(i) == "region"}

    def members(self, region_id: int) -> set[int]:
        return {loc.id for loc in self.by_id.values() if loc.parent_id == region_id and loc.kind == "state"}

    def pan_india(self, ids: set[int]) -> bool:
        return any(self.kind(i) == "country" and self.name(i) == INDIA for i in ids)

    def country(self, loc_id: int) -> str | None:
        seen: set[int] = set()
        cur = self.by_id.get(loc_id)
        while cur is not None and cur.id not in seen:
            if cur.kind == "country":
                return cur.name
            seen.add(cur.id)
            cur = self.by_id.get(cur.parent_id) if cur.parent_id is not None else None
        return None


def _names(places: Places, ids: set[int]) -> str:
    return ", ".join(sorted(places.name(i) for i in ids))


def _words(slugs: set[str] | frozenset[str], labels: dict[str, str]) -> str:
    return ", ".join(sorted(labels.get(s, s) for s in slugs))


def _found(code: str, points: int | None, note: str, cites: list[str], line: str = "", **extra) -> Finding:
    return Finding(Criterion(code=code, points=points, note=note, cites=cites), line or note, **extra)


def _side(org_has: bool) -> str:
    return "funder" if org_has else "organisation"


def _unrecorded(note: str, org: OrgProfile) -> str:
    return "not asked: the organisation was described, not looked up" if org.described else note


# ---- theme, geography, population: what the two have in common ----------------------------------------


def _spent_on_shared(line: Themes, grain: str, org: OrgProfile, funder: FunderProfile) -> bool:
    """A spend line counts at the shared grain, or at its own finest grain when it is tagged more coarsely."""
    grains = list(rubric.THEME)
    for g in grains[grains.index(grain):]:
        if tags := line.grain(g):
            return bool(tags & org.themes.grain(g) & funder.themes.grain(g))
    return False


def theme(org: OrgProfile, funder: FunderProfile) -> Finding:
    """The finest grain both sides share, scaled by how much of the funder's recorded work is in it."""
    cites = [f"[org:{org.id}]", f"[funder:{funder.id}]"]
    labels = org.labels | funder.labels
    for grain in rubric.THEME:
        if shared := org.themes.grain(grain) & funder.themes.grain(grain):
            break
    else:
        if org.themes and funder.themes:
            return _found("theme", 0, "no shared theme, Schedule VII clause or domain", cites,
                          "No shared theme recorded")
        return _found("theme", None, f"no themes recorded for the {_side(bool(org.themes))}", [])
    what, pts = _words(shared, labels), rubric.THEME[grain]
    shared_as = {"sub_theme": "shared sub-theme", "theme": "shared theme", "clause": "shared Schedule VII clause",
                 "domain": "shared domain only"}[grain]
    line = {"sub_theme": f"Shared sub-theme: {what}", "theme": f"Shared theme: {what}",
            "clause": f"Same Schedule VII clause: {what}", "domain": f"Same broad area: {what}"}[grain]
    share = None
    if funder.tagged_spend > 0:
        spent = sum(amount for amount, t in funder.spend_lines if _spent_on_shared(t, grain, org, funder))
        share = float(spent / funder.tagged_spend)
    mult, focus_words = rubric.focus(share, funder.sub_theme_count)
    if hits := [p for p in org.programs if p.themes.grain(grain) & shared]:
        return _found("theme", round(pts * mult), f"{shared_as}: {what}; {hits[0].name} is in it; {focus_words}",
                      cites, line)
    if org.programs and all(p.themes for p in org.programs):
        why, act = f"none of {len(org.programs)} programmes is in it", f"Record a programme in {what}"
    elif org.programs:
        why, act = "its programmes are not tagged with a theme", "Tag the organisation's programmes with themes"
    else:
        why, act = "no programmes recorded", f"Record the organisation's programmes in {what}"
    points, full = round(min(pts, rubric.THEME_NO_PROGRAMME) * mult), round(pts * mult)
    improve = [f"{act} (up to {full - points} points)."] if full > points else []
    return _found("theme", points, f"{shared_as}: {what}; {why}; {focus_words}", cites, line, improve=improve,
                  gap=f"No programme recorded in {what}")


def _by_place(org: OrgProfile, ids: set[int], places: Places) -> tuple[int, str, str] | None:
    """v3's reading of stated places: points, note and line for the finest place shared, else None."""
    pts = rubric.GEOGRAPHY
    if shared := places.districts(org.location_ids) & places.districts(ids):
        return pts["district"], f"shared district: {_names(places, shared)}", f"Both work in {_names(places, shared)}"
    org_states = places.states(org.location_ids)
    if shared := org_states & places.states(ids):
        return (rubric.state_points(len(org_states)), f"shared state, no shared district: {_names(places, shared)}",
                f"{_names(places, shared)} is one of its states")
    if places.pan_india(ids):
        return pts["india"], "the funder gives across India; no state or district named", "Gives across India"
    for r in places.regions(ids):
        if inside := places.members(r) & org_states:
            return pts["region"], f"region {places.name(r)} includes {_names(places, inside)}", f"Gives in {places.name(r)}"
    return None


def _by_spend(org: OrgProfile, funder: FunderProfile, places: Places) -> list[tuple[int, str, str]]:
    """Each shared district, shared state and PAN India, scored by its share of the funder's placed spend."""
    total = funder.placed_spend
    district: dict[int, Decimal] = defaultdict(Decimal)
    state: dict[int, Decimal] = defaultdict(Decimal)
    india = Decimal(0)
    for amount, loc, state_id in funder.spend_places:
        if loc is not None and places.pan_india({loc}):
            india += amount
            continue
        if loc is not None and places.kind(loc) == "district":
            district[loc] += amount
        for s in places.states({i for i in (loc, state_id) if i is not None}):
            state[s] += amount
    found = []
    if shared := places.districts(org.location_ids) & set(district):
        share = float(sum(district[d] for d in shared) / total)
        pts, where = rubric.district_share_points(share), _names(places, shared)
        cut = rubric.GEO_DISTRICT_SHARE[-1][0]
        shown = rubric.pct(share) if share >= cut else f"under {rubric.cut_pct(cut)}"
        line = f"Both work in {where}" if share >= cut else f"Both work in {where}; {shown} of its recorded spend"
        found.append((pts, f"shared district: {where}; {shown} of its recorded spend", line))
    org_states = places.states(org.location_ids)
    if shared := org_states & set(state):
        share = float(sum(state[s] for s in shared) / total)
        pts, where = rubric.state_share_points(share, len(org_states)), _names(places, shared)
        cut = rubric.GEO_STATE_SHARE[-1][0]
        shown = rubric.pct(share) if share >= cut else f"under {rubric.cut_pct(cut)}"
        line = f"{where} is one of its states" + ("" if share >= cut else f"; {shown} of its recorded spend")
        found.append((pts, f"shared state: {where}; {shown} of its recorded spend", line))
    if org.location_ids and india and (share := float(india / total)) >= rubric.PAN_INDIA_SHARE:
        found.append((rubric.GEOGRAPHY["india"], f"gives across India: {rubric.pct(share)} of its recorded spend",
                      f"Gives across India: {rubric.pct(share)} of its recorded spend is not tied to a state"))
    return found


def geography(org: OrgProfile, funder: FunderProfile, places: Places) -> Finding:
    """Where the funder spent, by share; its stated priorities at full points; other stated places only without spend."""
    cites = [f"[org:{org.id}]", f"[funder:{funder.id}]"]
    if not org.location_ids:
        return _found("geography", None, _unrecorded("no places recorded for the organisation", org), [])
    found = []
    if hit := _by_place(org, funder.priority_ids, places):
        found.append((hit[0], f"stated priority, {hit[1]}", hit[2]))
    spent_in = {i for _, loc, st in funder.spend_places for i in (loc, st) if i is not None}
    if funder.placed_spend > 0:
        found += _by_spend(org, funder, places)
    if not funder.filed and not funder.scanned:
        # Research lines are not a funder's whole spend: a place it names or spent in counts as presence.
        # A scanned funder's filing is unknown, not absent, so it keeps v4's discount.
        seen = {i for i in funder.location_ids | spent_in if not places.pan_india({i})}
        if hit := _by_place(org, seen, places):
            pts = round(hit[0] * rubric.breadth(len(places.states(seen - funder.priority_ids))))
            found.append((pts, f"seen in {hit[1]}", hit[2]))
    # Spend that is all PAN India names no state, so stated places still say where the funder works.
    if any(not places.pan_india({i}) for i in spent_in):
        read = funder.priority_ids | spent_in
    else:
        read = funder.location_ids | spent_in
        stated = funder.location_ids - funder.priority_ids
        if hit := _by_place(org, stated, places):
            n = len(stated)
            why = "no spend tied to a state" if spent_in else "no spend figures recorded"
            why += f"; read from {n} stated place{'s' if n != 1 else ''}"
            found.append((rubric.stated_only(hit[0], len(places.states(stated))), f"{hit[1]}; {why}",
                          f"{hit[2]} ({why})"))
    if found:
        pts, note, line = max(found, key=lambda f: f[0])
        return _found("geography", pts, note, cites, line)
    if not read and funder.scanned:
        return _found("geography", None, "the quick scan found no place the funder names", [])
    if not read:
        return _found("geography", 0, "the funder has no recorded place", cites, "Location not recorded")
    if regions := [r for r in places.regions(read) if not places.members(r)]:
        # A region whose member states are not recorded can neither match nor rule out.
        return _found("geography", None,
                      f"the funder gives in {_names(places, set(regions))}; its member states are not recorded", [])
    return _found("geography", 0, f"no shared place among {len(read)} recorded funder places", cites,
                  "No shared place recorded")


def population(org: OrgProfile, funder: FunderProfile) -> Finding:
    cites = [f"[org:{org.id}]", f"[funder:{funder.id}]"]
    labels = org.labels | funder.labels
    if shared := org.population & funder.population:
        return _found("population", rubric.maximum("population"), f"both serve {_words(shared, labels)}", cites,
                      f"Both serve {_words(shared, labels)}")
    if org.population and funder.population:
        return _found("population", 0,
                      f"{_words(org.population, labels)} against {_words(funder.population, labels)}", cites,
                      "Serves a different population")
    note = f"no population recorded for the {_side(bool(org.population))}"
    return _found("population", None, _unrecorded(note, org), [])


# ---- checks: the organisation's papers against what this funder needs; they earn no points -------------


def _credential(key: str, org: OrgProfile, today: date) -> tuple[str, str]:
    """(held | short | not_recorded | unreadable, note) for one org_identifiers id_type."""
    rows = [r for r in org.identifiers.get(key, []) if r.is_current is not False]
    lapsed = [r for r in rows if r.status in LAPSED or (r.status in HELD and r.valid_until and r.valid_until < today)]
    held = [r for r in rows if r.status in HELD and r.id_value and r not in lapsed]
    label = ITEMS[key][0]
    if held and lapsed:
        return "unreadable", f"{label}: conflicting rows ({', '.join(sorted({r.status for r in rows}))})"
    if lapsed:
        r = lapsed[0]
        return "short", (f"{label} lapsed on {r.valid_until}" if r.status in HELD else f"{label} {r.status}")
    if held:
        r = held[0]
        if r.evidence == "claimed":
            return "held", f"{label} claimed by {r.source_type or 'an unnamed source'}, not evidenced"
        return "held", f"{label} {r.status}" + (" (time-limited)" if r.status == "provisional" else "")
    statuses = {r.status for r in rows}
    if "check_blocked" in statuses:
        return "unreadable", f"{label}: the registry could not be read"
    if "applied" in statuses:
        return "short", f"{label} applied for, not yet granted"
    if "not_found" in statuses:
        return "short", f"{label} searched for and not found"
    return "not_recorded", f"{label} not on record"


def _audits(org: OrgProfile) -> tuple[str, str]:
    audited = {y for y, a in org.financials if a is True}
    docs = sum(t in AUDIT_DOC_TYPES for t in org.doc_types)
    if len(audited) >= 3:
        return "held", f"{len(audited)} audited years"
    if docs >= 3:
        return "held", f"{docs} audit documents on file"
    years = max(len(audited), docs)
    return ("short" if years else "not_recorded"), f"{years} of 3 audited years on record"


def checks(org: OrgProfile, funder: FunderProfile, *, today: date) -> tuple[list[Check], list[str]]:
    """The checks this funder's type calls for, and the lines left unjudged."""
    not_judged = [f"The funder's own bar (document {doc_id}) [funder:{funder.id}]: {text}"
                  for doc_id, text in funder.bars]
    if org.described:
        return [], not_judged
    if org.restricted:
        note = ("Credentials and audits: some of this organisation's papers are private to its members, "
                "so they were not checked for this reader.")
        return [], [*not_judged, note]
    states = {"12a": _credential("12a", org, today), "80g": _credential("80g", org, today), "audits": _audits(org)}
    # CSR-1 follows the money, not the type: a foreign company's foundation is typed csr_foundation too.
    if funder.india_csr:
        states["csr1"] = _credential("csr1", org, today)
    elif funder.india_csr is None and funder.funder_type in CSR_POSSIBLE:
        not_judged.append("CSR Form 1: whether this funder's money counts as Indian CSR isn't recorded.")
    if funder.money_origin in ("foreign", "mixed"):
        states["fcra"] = _credential("fcra", org, today)
    elif funder.money_origin in (None, "unknown"):
        not_judged.append("FCRA: whether this funder's money is foreign isn't recorded.")
    found = [Check(key=k, label=ITEMS[k][0], state=state, note=note, action=None if state == "held" else ITEMS[k][1])
             for k, (state, note) in states.items()]
    return found, not_judged


# ---- relationship, funding size, capacity: about this funder -------------------------------------------


def relationship(org: OrgProfile, funder: FunderProfile) -> Finding:
    if org.described:
        return _found("relationship", None, "not asked: the organisation was described, not looked up", [])
    if org.restricted or org.lines_hidden:
        return _found("relationship", None, "not asked: partner lines may be private to the organisation's members", [])
    lines = [p for p in org.partner_lines if p.funder_id == funder.id]
    confirmed = [p for p in lines if p.relationship_status != "unconfirmed"]
    if confirmed:
        statuses = ", ".join(sorted({p.relationship_status or "unstated" for p in confirmed}))
        return _found("relationship", rubric.maximum("relationship"),
                      f"{len(confirmed)} partner line(s) from this funder ({statuses})",
                      [f"[activity:{p.id}]" for p in confirmed], "Has funded it before")
    if lines:
        gain = rubric.maximum("relationship") - rubric.RELATIONSHIP_UNCONFIRMED
        return _found("relationship", rubric.RELATIONSHIP_UNCONFIRMED, "a partner line exists but is unconfirmed",
                      [f"[activity:{p.id}]" for p in lines], "A past grant is unconfirmed",
                      improve=[f"Confirm the partner line with {funder.name} (up to {gain} points)."])
    return _found("relationship", 0, "no past grant, programme or contact between them is recorded", [],
                  "No past grant or contact recorded",
                  improve=[(f"Record any contact with {funder.name}; a warm introduction counts "
                            f"(up to {rubric.maximum('relationship')} points).")])


def _inr(amount: Decimal) -> str:
    return f"₹{amount / 100_000:,.1f} lakh" if amount < 10_000_000 else f"₹{amount / 10_000_000:,.1f} crore"


def funding_size(org: OrgProfile, funder: FunderProfile) -> Finding:
    if funder.grant_size_min is None and funder.grant_size_max is None:
        return _found("funding_size", None, "the funder publishes no grant range", [])
    if org.total_income is None:
        return _found("funding_size", None, _unrecorded("no annual income recorded for the organisation", org), [])
    cites = [f"[org:{org.id}]", f"[funder:{funder.id}]"]
    smallest = funder.grant_size_min or Decimal(0)
    band = " to ".join(_inr(a) for a in (funder.grant_size_min, funder.grant_size_max) if a is not None)
    note = f"grants of {band} against an annual income of {_inr(org.total_income)}"
    if smallest <= org.total_income:
        return _found("funding_size", rubric.maximum("funding_size"), note, cites, f"Grant size fits: {band}")
    if smallest <= rubric.FUNDING_STRETCH * org.total_income:
        return _found("funding_size", rubric.FUNDING_PARTIAL, note, cites, "Its smallest grant is a stretch")
    return _found("funding_size", 0, note, cites, "Its smallest grant is far above the organisation's income")


def _fy(start: int) -> str:
    return f"FY{start}-{(start + 1) % 100:02d}"


def capacity(funder: FunderProfile, *, today: date) -> Finding:
    window = rubric.capacity_window(today)
    recent = [(a, fy) for a, fy in funder.spend if rubric.fy_start(fy) in window]
    years = {rubric.fy_start(fy) for _, fy in recent}
    span = f"{_fy(window[0])} to {_fy(window[-1])}"
    if not years:
        return _found("capacity", None, f"no spend recorded from {span}", [])
    cites = list(dict.fromkeys(f"[activity:{a}]" for a, _ in recent))[:3]
    note = f"spend recorded in {len(years)} of the {rubric.CAPACITY_YEARS} years {span}"
    if len(years) >= rubric.CAPACITY_YEARS:
        return _found("capacity", rubric.maximum("capacity"), note, cites, "Spends every year")
    return _found("capacity", rubric.CAPACITY_PARTIAL, note, cites, "Spend recorded in some recent years")


def judge(org: OrgProfile, funder: FunderProfile, places: Places, *, today: date | None = None) -> list[Finding]:
    """Every criterion, in the rubric's order."""
    today = today or datetime.now(UTC).date()
    return [
        theme(org, funder),
        geography(org, funder, places),
        population(org, funder),
        relationship(org, funder),
        funding_size(org, funder),
        capacity(funder, today=today),
    ]


def has_places_or_themes(funder: FunderProfile) -> bool:
    return bool(funder.location_ids or funder.spend_places or funder.themes)
