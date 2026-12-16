"""The tables and columns the SQL tool may read — the allowlist, as data."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any


@dataclass(frozen=True, slots=True)
class Column:
    name: str
    type: str
    """As Postgres reports it, e.g. 'timestamp with time zone'."""
    note: str = ""
    """Meaning or gotcha, shown to the model by db_describe_table."""
    values: tuple[str, ...] = ()
    """The column's CHECK-constraint enum, verbatim. Free, exact, no row sampling."""
    cites: str | None = None
    """Citation kind this column's value yields: 'org' | 'funder' | 'activity' | 'score'."""
    heavy: bool = False
    """Large payload: selectable by name, but excluded from `SELECT *` expansion."""


@dataclass(frozen=True, slots=True)
class ForeignKey:
    column: str
    references: str
    """'table.column'."""


@dataclass(frozen=True, slots=True)
class Table:
    name: str
    description: str
    """One line; the model reads this in db_list_tables."""
    primary_key: tuple[str, ...]
    columns: tuple[Column, ...] = ()
    foreign_keys: tuple[ForeignKey, ...] = ()
    defects: tuple[str, ...] = ()
    """Known problems with the DATA in this table. See the module docstring."""


# The evidence tier on every CSO table Import writes; values are 0033's CHECK enums, verbatim.
_SOURCE_TYPES = ('registry', 'org_document', 'funder', 'staff_dataset', 'manual_check', 'prior_research',
                 'aggregator', 'seed')
_TIER = (
    Column("source_type", "text", note="the kind of source the row's values came from. Strongest first: registry = manual_check > org_document > funder > staff_dataset > prior_research > aggregator > seed. NULL = not ranked: entered by a person, or written before tiers", values=_SOURCE_TYPES),
    Column("evidence", "text", note="'evidenced' only when a document itself states the fact (a certificate, an audited statement, a dated return); 'claimed' otherwise. aggregator and prior_research rows are always 'claimed'", values=('evidenced', 'claimed')),
)
_TIER_DEFECT = (
    "source_type and evidence describe the ROW: they name the strongest source that has stated anything on "
    "it, NOT the source of every column. Other columns of the same row may have been filled by weaker "
    "sources and are not labelled separately. A row whose evidence is 'claimed' - every "
    "aggregator and prior_research row among them - is never presented as fact: say 'claimed by "
    "<source_type>' beside it, and never let it settle an eligibility question."
)

_TABLES: tuple[Table, ...] = (
    Table(
        name="chunks",
        description="Document text split for retrieval. Currently EMPTY.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("document_id", "documents.id"),),
        columns=(
            Column("id", "bigint"),
            Column("document_id", "bigint"),
            Column("chunk_index", "integer"),
            Column("content", "text", heavy=True, note="table is currently EMPTY - no rows to return"),
        ),
        defects=(
            "Table is empty (0 rows): no document has been chunked for retrieval yet, so nothing can be returned from it and joins through it drop every row.",
        ),
    ),
    Table(
        name="contacts",
        description="People at an org or a funder — exactly one owner.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("funder_id", "funders.id"), ForeignKey("org_id", "orgs.id")),
        columns=(
            Column("id", "bigint"),
            Column("org_id", "bigint", cites="org", note="exactly one of org_id / funder_id is set (enforced by CHECK)"),
            Column("funder_id", "bigint", cites="funder", note="exactly one of org_id / funder_id is set (enforced by CHECK)"),
            Column("name", "text"),
            Column("role", "text"),
            Column("kind", "text", values=('office_bearer', 'programme', 'grants', 'other')),
            Column("verified", "boolean"),
            Column("notes", "text"),
            Column("source_url", "text"),
            Column("source_class", "smallint", note="how far the source can be trusted: 1 an official record, 2 the funder's own word, 3 a third party (news, aggregator, Wikipedia). 3 is UNVERIFIED: say only a third party states it. NULL is a row from before classes"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("content_hash", "text"),
            Column("extractor_version", "text"),
            Column("is_public", "boolean"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
            *_TIER,
        ),
        defects=(_TIER_DEFECT,),
    ),
    Table(
        name="documents",
        description="Source documents held for an org or a funder.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("funder_id", "funders.id"), ForeignKey("org_id", "orgs.id")),
        columns=(
            Column("id", "bigint"),
            Column("org_id", "bigint", cites="org"),
            Column("funder_id", "bigint", cites="funder"),
            Column("title", "text"),
            Column("doc_type", "text", note="Import's research writes one of: annual_report, csr_annexure, brsr, csr_policy, csr_impact_report, impact_assessment, programme_report, audit_report, financial_statements, fcra_return, registration_certificate, trust_deed, exemption_order, exemption_application, csr1_approval, fcra_certificate, policy, press_release, news_article, grant_list, registry_record, research, web_page (a page read and archived as text), other. Rows written before 0047 and Doc Vault uploads may carry other free text. Three values are written by their own path written by their own path: 'funder_eligibility' (a funder's standing eligibility, verbatim in content_md), 'proposal_template' (a funder's application form), 'source_dataset' (a staff-only file with no content_md). A CSO's own: trust_deed, registration_certificate, exemption_order (12AB/80G: Forms 10AC/10AD), exemption_application (a Form 10AB acknowledgement), csr1_approval, fcra_certificate, fcra_return, audit_report, annual_report, policy, manual_check_evidence (a screenshot or archive of a registry check)"),
            Column("content_md", "text", heavy=True),
            Column("source_url", "text"),
            Column("source_class", "smallint", note="how far the source can be trusted: 1 an official record, 2 the funder's own word, 3 a third party (news, aggregator, Wikipedia). 3 is UNVERIFIED: say only a third party states it. NULL is a row from before classes"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("content_hash", "text"),
            Column("extractor_version", "text"),
            Column("is_public", "boolean", note="false = a private vault upload, a hidden funder's eligibility document, or a staff dataset (doc_type 'source_dataset') - all staff or owner only"),
            Column("status", "text", values=('requested', 'received', 'read', 'scored', 'verified')),
            Column("storage_path", "text"),
            Column("uploaded_by", "uuid"),
            Column("is_ai_generated", "boolean"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("archive_url", "text"),
            Column("created_at", "timestamp with time zone"),
        ),
        defects=(
            "53 of 96 rows have neither org_id nor funder_id set, so ownership filters silently under-count. There is no CHECK enforcing exactly-one-owner on this table.",
            "Row security filters this table to the caller: a row with is_public = false (a private Doc Vault upload, a hidden funder's eligibility document, a staff dataset) is returned only to staff or to members of the organisation that owns it. So a count or an empty result covers only the documents this caller may read - say 'none you can see', never 'none exist'.",
            "doc_type 'source_dataset' rows are staff-only workbooks with no content_md; their contents are read only by Sangam Import. Facts promoted from them cite a non-resolving https://staff-sources.sangam.invalid/ URL by design - never present that URL as a link.",
            "doc_type 'funder_eligibility' is sparse: filled from promoted research one funder at a time, so no eligibility document means nobody has read that funder's policy - never that it sets no conditions.",
            "doc_type 'funder_eligibility' is a funder's STANDING policy only. A requirement printed in one open call lives in rfps.eligibility, and the same sentence can legitimately appear in both. Counting across the two double-counts.",
            "doc_type 'funder_eligibility' states a bar; it does not apply it: these are the funder's published conditions, and nothing here judges whether any organisation meets them.",
        ),
    ),
    Table(
        name="document_links",
        description="What a document backs: one row per document, owner, programme and fiscal year, with the pages facts were read from. Written by Import's promotion.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("document_id", "documents.id"), ForeignKey("org_id", "orgs.id"), ForeignKey("funder_id", "funders.id"), ForeignKey("program_id", "programs.id")),
        columns=(
            Column("id", "bigint"),
            Column("document_id", "bigint"),
            Column("org_id", "bigint", cites="org", note="exactly one of org_id / funder_id is set"),
            Column("funder_id", "bigint", cites="funder", note="exactly one of org_id / funder_id is set"),
            Column("program_id", "bigint", note="NULL when the facts it backs name no programme"),
            Column("fiscal_year", "text", note="'FYyyyy-yy'; NULL when the facts it backs name no year"),
            Column("pages", "text[]", note="where in the document facts were read from, as each cites it: 'p.33', 'Annexure 4'; empty when none was recorded"),
            Column("created_at", "timestamp with time zone"),
        ),
        defects=(
            "Sparse: links exist only for documents behind facts Import promoted since 0047. No link means not recorded, never that the document covers nothing.",
        ),
    ),
    Table(
        name="extraction_log",
        description="Audit trail of what was extracted from which document.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("document_id", "documents.id"),),
        columns=(
            Column("id", "bigint"),
            Column("document_id", "bigint"),
            Column("target_table", "text"),
            Column("target_pk", "text"),
            Column("extractor_version", "text"),
            Column("model", "text"),
            Column("confidence", "numeric"),
            Column("extracted_at", "timestamp with time zone"),
        ),
        defects=(
            "Table is empty (0 rows): nothing has been recorded about which document a field was extracted from.",
        ),
    ),
    Table(
        name="fit_score_items",
        description="Per-criterion scores making up a fit_score. Join table.",
        primary_key=('fit_score_id', 'criterion_id'),
        foreign_keys=(ForeignKey("criterion_id", "rubric_criteria.id"), ForeignKey("fit_score_id", "fit_scores.id")),
        columns=(
            Column("fit_score_id", "bigint", cites="score"),
            Column("criterion_id", "bigint"),
            Column("score", "integer"),
            Column("justification", "text"),
        ),
    ),
    Table(
        name="fit_scores",
        description="One rubric assessment of how well an org fits a funder.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("funder_id", "funders.id"), ForeignKey("org_id", "orgs.id"), ForeignKey("rubric_id", "rubrics.id")),
        columns=(
            Column("id", "bigint", cites="score"),
            Column("org_id", "bigint", cites="org"),
            Column("funder_id", "bigint", cites="funder"),
            Column("rubric_id", "bigint"),
            Column("total_score", "integer", note="out of max_score, on the rubric named by rubric_id"),
            Column("max_score", "integer"),
            Column("scored_by", "text", note="who produced the assessment; 'manual' for hand-scoring"),
            Column("scored_at", "timestamp with time zone"),
            Column("notes", "text"),
            Column("valid_from", "timestamp with time zone"),
            Column("valid_to", "timestamp with time zone"),
        ),
    ),
    Table(
        name="funder_filings",
        description="A foreign funder's yearly totals as an official filing states them: a US foundation's IRS Form 990-PF today. One row per funder, fiscal year and filing regime.",
        primary_key=('funder_id', 'fiscal_year', 'regime'),
        foreign_keys=(ForeignKey("funder_id", "funders.id"),),
        columns=(
            Column("funder_id", "bigint", cites="funder"),
            Column("fiscal_year", "text", note="the Indian fiscal year the tax period ENDS in, 'FYyyyy-yy'"),
            Column("regime", "text", values=('irs_990pf', 'iati_org', 'uk_cc', 'annual_report')),
            Column("period_end", "date"),
            Column("currency", "text", note="every amount on the row is in it, usually USD; never INR"),
            Column("total_grants", "numeric", note="grants paid in the period, every country, the US included"),
            Column("grants_to_india", "numeric"),
            Column("grants_to_india_count", "integer"),
            Column("grants_other_countries", "numeric", note="outside India and the filer's own country"),
            Column("countries_count", "integer", note="other countries it gave in, India and the US not counted"),
            Column("assets", "numeric"),
            Column("figures", "jsonb", note="the regime's own figures; for irs_990pf, by_country: {ISO code: [grants, amount]}, XX for a grant whose country the filing does not name"),
            Column("notes", "text"),
            Column("source_url", "text"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text"),
        ),
        defects=(
            "A filing's totals cover the whole world. Never add total_grants or grants_other_countries to India money; for money given in India use grants_to_india, or funder_activity.",
            "The US grants the 990-PF lists at home are partial in this extract: figures.by_country's US entry is not the funder's US giving.",
        ),
    ),
    Table(
        name="funder_csr_years",
        description="A funder's statutory CSR obligation and spend, one row per fiscal year, following the annual CSR return.",
        primary_key=('funder_id', 'fiscal_year'),
        foreign_keys=(ForeignKey("funder_id", "funders.id"), ForeignKey("document_id", "documents.id")),
        columns=(
            Column("funder_id", "bigint", cites="funder"),
            Column("fiscal_year", "text", note="period label, always 'FYyyyy-yy'"),
            Column("section_135_applicable", "boolean"),
            Column("average_net_profit", "numeric"),
            Column("prescribed_csr", "numeric"),
            Column("spent_on_projects", "numeric"),
            Column("admin_overheads", "numeric"),
            Column("impact_assessment_cost", "numeric"),
            Column("total_spent", "numeric"),
            Column("unspent_transferred", "numeric"),
            Column("excess_spent", "numeric"),
            Column(
                "local_area_spent", "numeric",
                note="spent in the local area of the company's operations, INR, as the MCA return reports it",
            ),
            Column("impact_assessment_done", "boolean"),
            Column("notes", "text"),
            Column("source_url", "text"),
            Column("source_class", "smallint", note="how far the source can be trusted: 1 an official record, 2 the funder's own word, 3 a third party (news, aggregator, Wikipedia). 3 is UNVERIFIED: say only a third party states it. NULL is a row from before classes"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
        ),
        defects=(
            "Sparse: filled a funder and a year at a time from promoted research, so a missing year means nobody has researched it, not that the funder filed nothing.",
        ),
    ),
    Table(
        name="mca_csr_lines",
        description="The MCA CSR filings as published (CSRAnalytics): one row per company, fiscal year and CSR project, for every company that filed, not only the funders Sangam holds. Read a held funder's lines in funder_activity instead; use this for a company Sangam does not hold.",
        primary_key=('id',),
        foreign_keys=(),
        columns=(
            Column("id", "bigint", cites="mca"),
            Column("fiscal_year", "text", note="period label, always 'FYyyyy-yy'"),
            Column("company", "text", note="the company's name as filed; match on lower(company) or with similarity(), never on equality alone"),
            Column("company_class", "text"),
            Column("registered_state", "text", note="where the company is registered, not where it spent"),
            Column("company_type", "text"),
            Column("listing_status", "text"),
            Column("average_net_profit", "numeric", note="INR, the company's figure for the year, repeated on each of its project rows"),
            Column("prescribed_csr", "numeric", note="INR, the 2% obligation, repeated on each project row"),
            Column("csr_spent", "numeric", note="INR, the company's total CSR spend for the year, repeated on each project row"),
            Column("local_area_spent", "numeric", note="INR, repeated on each project row"),
            Column("project", "text"),
            Column("development_sector", "text", note="the Schedule VII sector as filed"),
            Column("state", "text", note="where the project ran; 'PAN India' and blanks are common"),
            Column("district", "text"),
            Column("outlay", "numeric", note="INR approved for the project"),
            Column("amount_spent", "numeric", note="INR spent on this project in the year"),
            Column("mode", "text", note="Mode_of_Implementation as printed"),
            Column("source_name", "text"),
            Column("source_url", "text"),
            Column("fetched_at", "timestamp with time zone"),
        ),
        defects=(
            "The company figures (average_net_profit, prescribed_csr, csr_spent, local_area_spent) repeat on every project row: take them once per company and year, never sum them across rows.",
            "Cite a row as [mca:N] and name the company and fiscal year beside it.",
        ),
    ),
    Table(
        name="funder_activity",
        description="One line of a funder's CSR filing, annual report or partner list per fiscal year: a spend line, a place the work ran, a named partner, or the funder's own programme figure. `kind` says which. A grant to an organisation is a 'partner' line with partner_org_id set; there is no grants table.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("funder_id", "funders.id"), ForeignKey("program_id", "programs.id"), ForeignKey("domain_tag_id", "tags.id"), ForeignKey("theme_tag_id", "tags.id"), ForeignKey("csr_sector_id", "tags.id"), ForeignKey("state_location_id", "locations.id"), ForeignKey("location_id", "locations.id"), ForeignKey("partner_org_id", "orgs.id"), ForeignKey("partner_funder_id", "funders.id"), ForeignKey("document_id", "documents.id")),
        columns=(
            Column("id", "bigint", cites="activity"),
            Column("funder_id", "bigint", cites="funder", note="for a statutory filing, the corporate parent that filed it; a foundation is its child through funders.parent_id"),
            Column("kind", "text", note="'spend' a filing line with an amount; 'footprint' a place the work ran; 'partner' a named partner; 'programme' the funder's OWN total for one programme component. Always filter on kind", values=('spend', 'footprint', 'partner', 'programme')),
            Column("fiscal_year", "text", note="period label, always 'FYyyyy-yy'"),
            Column("program_id", "bigint", note="the funder's programs row; required on kind 'programme'"),
            Column("domain_tag_id", "bigint", note="tags row of kind 'domain' (livelihoods, health, education, environment, others). Set by the Import writer on spend and programme lines, and by the activity classifier (a line it could place only in a domain has no theme_tag_id and a classification_note containing 'activity classifier: domain only'; filter with LIKE); NULL on spend lines 0031 copied from the old table. INFERRED unless classification_confirmed"),
            Column("theme_tag_id", "bigint", note="tags row of kind 'theme' or 'sub_theme', at the most specific level the evidence supports; NULL means the line gave nothing to go on, not 'no theme'"),
            Column("classified_by", "text", note="what the domain and theme rest on", values=('filed_sector', 'project_name', 'partner', 'report')),
            Column("classification_note", "text", note="the evidence for the classification in a few words"),
            Column("classification_confirmed", "boolean", note="true only after a person vetted the domain and theme; report totals as 'confirmed' or 'including inferred'"),
            Column("csr_sector_id", "bigint", note="the Schedule VII sector AS FILED (tags kind 'csr_sector'); filings misfile often, so prefer domain_tag_id for 'what was this spent on'"),
            Column("state_location_id", "bigint"),
            Column("location_id", "bigint", note="the most specific place below the state, usually a district; India itself (state NULL) on an MCA line filed as PAN India"),
            Column("name_as_printed", "text", note="the place name as the source spelled it"),
            Column("project_name", "text", note="NULL on an aggregate spend line; set on a single project; on a partner line, the grant's title"),
            Column("designation", "text", note="the total covers only places with this designation, e.g. 'aspirational_district'"),
            Column("implementation_mode", "text", values=('direct', 'implementing_agency', 'own_trust_or_section8', 'not_stated')),
            Column("partner_name", "text", note="the implementing agency or named partner, as printed"),
            Column("partner_canonical", "text", note="one spelling per partner; count renewals on this, not partner_name"),
            Column("partner_org_id", "bigint", cites="org"),
            Column("partner_funder_id", "bigint", cites="funder"),
            Column("partner_csr1", "text", note="the PARTNER's CSR-1 registration, when filed"),
            Column("partner_kind", "text", values=('ngo', 'foundation', 'university', 'research', 'government', 'armed_forces', 'hospital', 'network', 'company', 'other')),
            Column("outlay", "numeric", note="INR approved or budgeted for the line, when filed beside the spend"),
            Column("amount", "numeric", note="INR"),
            Column("amount_original", "numeric", note="a foreign amount as the source printed it; amount is always the INR conversion, the rate in notes"),
            Column("currency", "text", note="the ISO 4217 code of amount_original, e.g. USD, EUR, SEK; NULL means the line was in rupees"),
            Column("project_count", "integer", note="set on an aggregate: how many projects the amount covers"),
            Column("is_ongoing", "boolean"),
            Column("start_date", "date", note="kind 'partner': when the grant or partnership began, as a source states it"),
            Column("end_date", "date", note="kind 'partner': when it ended or is due to end"),
            Column("relationship_status", "text", note="kind 'partner': whether it is running, as a source says; NULL means no source said", values=('active', 'concluded', 'unconfirmed', 'dormant')),
            Column("notes", "text"),
            Column("is_public", "boolean", note="false for a line a person marked internal (D14): staff may read it, it is never shown publicly. Every line a writer produces is true"),
            Column("source_key", "text", note="where the line came from: 'irs990pf' (a 990-PF grant), 'iati_d_portal' (an IATI project), 'research' (saved from research), a registry key such as 'mca_csr'; NULL on lines older imports wrote"),
            Column("source_url", "text"),
            Column("source_class", "smallint", note="how far the source can be trusted: 1 an official record, 2 the funder's own word, 3 a third party (news, aggregator, Wikipedia). 3 is UNVERIFIED: say only a third party states it. NULL is a row from before classes"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
            Column("external_ref", "text", note="the source's own ID: an IATI activity ID, or a 990-PF return and grant number"),
            Column("flow_type", "text", note="only 'grant' and 'unknown' are money given; NULL on older lines, which are grants", values=('grant', 'loan', 'equity', 'guarantee', 'unknown')),
            Column("amount_basis", "text", note="how much of the amount is India's; 'share_unknown' lines carry no amount, 'worldwide' is a total across every country", values=('india_only', 'india_share', 'share_unknown', 'worldwide')),
            Column("india_share", "numeric", note="India's fraction of the project when amount_basis is 'india_share'"),
            Column("recipient_country", "text", note="ISO code of where the grantee is; 'XX' when the source names none; NULL on older lines, which are India's"),
            Column("recipient_address", "text", note="the grantee's address as the source prints it"),
            Column("duplicate_of", "bigint", note="the filed grant (a 990-PF line) this line repeats: it is shown, never counted"),
            Column(_TIER[0].name, "text", note="kind 'partner' only: " + _TIER[0].note, values=_SOURCE_TYPES),
            Column(_TIER[1].name, "text", note="kind 'partner' only: " + _TIER[1].note, values=('evidenced', 'claimed')),
        ),
        defects=(
            "Sparse: lines arrive one funder at a time from promoted research, so a missing year or kind means 'not recorded', never 'spent nothing' or 'no partners'.",
            "Rows of kind 'programme' are the funder's own programme totals: never sum them with 'spend' lines and never spread them across them; report the two side by side.",
            "domain_tag_id and theme_tag_id are inferences unless classification_confirmed is true, so a total by domain or theme must say whether it is confirmed or includes inferred lines.",
            "Spend lines copied by migration 0031 from the old spend table carry no domain_tag_id. A NULL domain is unclassified, not 'Others' and not absent: never report 'no <domain> spend' for a funder that has spend lines with a NULL domain - say those lines are unclassified.",
            "A 'partner' line never has location_id set, so a place filter on location_id misses every grant. For a question about a place, also find partner lines whose partner_org_id is an organisation in that place (org_locations) or whose project_name names it. Report each as a recorded partnership there, with the amount 'not recorded' when it is NULL; say whether the place comes from the project name or only from where the partner works.",
            "A 'partner' line is a named relationship. Only when its amount is set does it say money changed hands: the amount (INR) is what the source, usually the recipient's own record, says the partner received from this funder - in that fiscal_year, or, when start_date and end_date span more than one fiscal year, over the whole grant. A partner line with no amount is not evidence of a grant.",
            "A multi-year grant is ONE partner line: the whole grant amount sits on the fiscal_year it started, with start_date and end_date set. Never read it as that year's spend and never divide it across years yourself; say it is a multi-year total.",
            "There is no grants table: grants moved here in 0034 as 'partner' lines with partner_org_id set. Their notes end 'Moved from grants #N by 0034.', which is how a citation of an old grant number is traced.",
            "Only partner lines carry source_type and evidence, and only those written since 0046; older lines an organisation's research added say their tier in notes ('From the organisation's research: <source_type>, <tier>.'). The tier is the strongest source that has written the line, not of every column on it; a 'claimed' partner line is never presented as a confirmed grant.",
            "A partner line whose notes say 'fiscal_year is the year the source was read' (or 'the year the row was recorded') had no stated date: it is NOT dated to that fiscal year, so never count it as that year's grant.",
            "Row security filters this table to the caller: lines with is_public = false are internal and are returned to staff only, so a non-staff total silently excludes them. When an internal line appears in an answer, say it is internal and must not be shown publicly; do not filter it out.",
            "Money given in India is a line with (recipient_country IS NULL OR recipient_country = 'IN'), duplicate_of IS NULL, (flow_type IS NULL OR flow_type = 'grant') and (amount_basis IS NULL OR amount_basis IN ('india_only', 'india_share')); write these as IS NULL OR, not coalesce(), which Postgres misestimates into an 8 s plan. Lines with source_key 'irs990pf' include a US foundation's grants in every other country: filter on recipient_country before any India total.",
            "Never add sources together for a year: a US foundation's 990-PF grants ('irs990pf') and its IATI projects ('iati_d_portal') report the same money, an Indian company's MCA filing lines ('mca_csr') can repeat what research saved from its annual report, and research lines that repeat a filed grant carry duplicate_of. Report each source separately.",
            "Lines with source_key 'iati_d_portal' are whole IATI projects, one line each: the amount is the project's lifetime total disbursed (or spent), times India's share when the record gives one, filed under the fiscal year the project started (its end year when it started before FY2015-16). Never read it as that year's spend or sum it into a yearly series; say it is a project total. Notes say 'Finance: grant', 'Finance: loan' (money lent, mostly to the Government of India) or 'Finance type not given'; only 'Finance: grant' is a grant. Never count a loan, or a line whose type is not given (every World Bank line), as a grant an NGO could get.",
        ),
    ),
    Table(
        name="funder_locations",
        description="Geographies a funder gives in. Join table.",
        primary_key=('funder_id', 'location_id'),
        foreign_keys=(ForeignKey("funder_id", "funders.id"), ForeignKey("location_id", "locations.id")),
        columns=(
            Column("funder_id", "bigint", cites="funder"),
            Column("location_id", "bigint"),
            Column("role", "text", note="'priority' is a STATED focus, not evidence of funding - see funder_activity (kind 'footprint' and 'partner') for where a funder actually gave", values=('registered', 'operates', 'funds', 'priority')),
            Column("valid_from", "date"),
            Column("valid_to", "date"),
            Column("note", "text"),
            Column("source_url", "text"),
            Column("source_class", "smallint", note="how far the source can be trusted: 1 an official record, 2 the funder's own word, 3 a third party (news, aggregator, Wikipedia). 3 is UNVERIFIED: say only a third party states it. NULL is a row from before classes"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
        ),
    ),
    Table(
        name="funder_tags",
        description="A funder's focus sectors/themes. Join table.",
        primary_key=('funder_id', 'tag_id'),
        foreign_keys=(ForeignKey("funder_id", "funders.id"), ForeignKey("tag_id", "tags.id")),
        columns=(
            Column("funder_id", "bigint", cites="funder"),
            Column("tag_id", "bigint"),
            Column("role", "text", values=('primary', 'secondary', 'stated'),
                   note="'stated': the funder says it works here but its filed spend does not show it; not a focus."),
            Column("is_inferred", "boolean"),
            Column("tagged_by", "text"),
            Column("note", "text"),
        ),
        defects=(
            "Themes are tags of kind 'domain', 'theme' or 'sub_theme' (the /resources/taxonomy tree, parent_id upward); kind='csr_sector' (Schedule VII) rows come from CSR filings. A funder's spend and programme lines carry their own domain_tag_id/theme_tag_id in funder_activity, so read both for what it funds. kind='sector' rows are legacy NGO Darpan labels that compare_fit no longer reads. A funder with no rows of a kind has not been researched for it, so a zero overlap from that side is 'not recorded', never 'no focus'.",
        ),
    ),
    Table(
        name="funders",
        description="Funders: corporate CSR arms, private and family foundations, intermediaries, international agencies.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("registered_location_id", "locations.id"),),
        columns=(
            Column("id", "bigint", cites="funder"),
            Column("slug", "text"),
            Column("name", "text", note="trigram-indexed; use similarity() for fuzzy matching"),
            Column("funder_type", "text", note="what kind of funder; NULL means not researched. A family trust's older label is in profile->>'source_funder_type'", values=('csr_company', 'csr_foundation', 'private_foundation', 'hni', 'intermediary', 'international_agency', 'bilateral_multilateral', 'government', 'other')),
            Column("funder_group", "text", note="the five-way roll-up of funder_type: corporate, hni, philanthropy, govt, other; NULL when funder_type is", values=('corporate', 'hni', 'philanthropy', 'govt', 'other')),
            Column("money_origin", "text", note="whether the money an NGO gets counts as foreign under FCRA. 'unknown' is not 'domestic'; the source is profile->>'money_origin_source'", values=('domestic', 'foreign', 'mixed', 'unknown')),
            Column("india_csr", "boolean", note="true: the money counts as Section 135 CSR spend, so the NGO needs CSR-1. NULL means unknown, not false"),
            Column("website", "text"),
            Column("profile", "jsonb", heavy=True),
            Column("external_ids", "jsonb", heavy=True, note="foreign registry numbers: ein, uk_charity_no, oscr_no, rsin, iati_org_id, oecd_donor_code; e.g. external_ids->>'ein'"),
            Column("source_url", "text"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("content_hash", "text"),
            Column("extractor_version", "text"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("archive_url", "text"),
            Column("registry_status", "text", note="'hidden' rows are staff-only; 'placeholder' is a stub, not a profile", values=('placeholder', 'in_vetting', 'full_profile', 'hidden')),
            Column("parent_id", "bigint", note="the company a foundation belongs to, e.g. Axis Bank Foundation -> Axis Bank Limited"),
            Column("intake_mode", "text", note="how an NGO can approach the funder at all, as it says so", values=('open', 'rolling', 'invitation_only', 'rfp_only', 'closed', 'unknown')),
            Column("funds_external", "boolean", note="what the funder SAYS about funding other organisations; funder_activity.implementation_mode is what it did. Report both, never reconcile them"),
            Column("typical_duration_months", "integer", note="a stated typical grant duration"),
            Column("grant_size_min", "numeric", note="a stated grant band, INR: the funder's posture across all its giving, not one call's (that is rfps.amount_min)"),
            Column("grant_size_max", "numeric", note="the top of the stated grant band, INR"),
            Column("cin", "text", note="Corporate Identity Number of a company funder, 21 characters; a trust or society has none. One CIN, one row"),
            Column("aliases", "text[]", note="other names the funder files or is reported under; match names against these too"),
            Column("legal_form", "text", note="FREE TEXT as printed, e.g. 'Section 8 Company', 'Public Charitable Trust'. Profile it before filtering"),
            Column("founded_year", "integer", note="the year the funder says it was founded or incorporated"),
            Column("registered_address", "text", note="the registered office as printed"),
            Column("registered_location_id", "bigint", note="-> locations.id of the registered office, usually a district"),
            Column("claimed_fields", "jsonb", note="each field only a third party states, with its source's host, e.g. {\"founded_year\": \"finanvo.in\"}. Such a value is UNVERIFIED: say so when you report it"),
        ),
    ),
    Table(
        name="location_designations",
        description="Designations that funders prioritise: aspirational_district, north_east.",
        primary_key=('location_id', 'designation'),
        foreign_keys=(ForeignKey("location_id", "locations.id"), ForeignKey("document_id", "documents.id")),
        columns=(
            Column("location_id", "bigint"),
            Column("designation", "text"),
            Column("programme", "text"),
            Column("list_rank", "integer"),
            Column("name_as_listed", "text"),
            Column("valid_from", "date"),
            Column("valid_to", "date"),
            Column("notes", "text"),
            Column("source_url", "text"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
        ),
        defects=(
            "Table is empty (0 rows): no designation has been loaded, so no place can be shown as prioritised and a filter on this returns nothing.",
        ),
    ),
    Table(
        name="locations",
        description="Place hierarchy: country > state > district, with every Indian state and district from the Local Government Directory. Self-referencing via parent_id. One region row, 'Northeast India', is a label: the states are not parented to it.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("parent_id", "locations.id"),),
        columns=(
            Column("id", "bigint"),
            Column("kind", "text", values=('country', 'region', 'state', 'district', 'block', 'village')),
            Column("name", "text", note="stored UPPER CASE, e.g. 'DIMAPUR'. Compare case-insensitively (ILIKE)"),
            Column("parent_id", "bigint", note="-> locations.id. district -> state -> country"),
            Column("lgd_code", "text", note="Local Government Directory code, unique within a kind"),
            Column("aliases", "text[]", note="other spellings of the same place; match against these too"),
        ),
    ),
    Table(
        name="metrics",
        description="Impact and reach figures for an org OR a funder. Rows sharing chain_key form one results chain.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("org_id", "orgs.id"), ForeignKey("funder_id", "funders.id"), ForeignKey("program_id", "programs.id"), ForeignKey("activity_id", "funder_activity.id"), ForeignKey("location_id", "locations.id"), ForeignKey("document_id", "documents.id")),
        columns=(
            Column("id", "bigint"),
            Column("org_id", "bigint", cites="org"),
            Column("funder_id", "bigint", cites="funder"),
            Column("program_id", "bigint"),
            Column("activity_id", "bigint", cites="activity", note="the funder_activity line (usually a partner line, i.e. a grant) this figure reports on"),
            Column("location_id", "bigint"),
            Column("name", "text"),
            Column("value", "numeric"),
            Column("target", "numeric"),
            Column("unit", "text"),
            Column("period", "text"),
            Column("stage", "text", values=('input', 'output', 'adoption', 'outcome', 'sustained_outcome', 'impact', 'sroi')),
            Column("chain_key", "text", note="rows sharing this form one results chain, ordered by sequence"),
            Column("sequence", "integer"),
            Column("baseline", "numeric"),
            Column("comparison_value", "numeric"),
            Column("method", "text", values=('self_reported', 'monitoring_data', 'survey', 'comparison_study', 'third_party_evaluation', 'estimate')),
            Column("is_self_reported", "boolean", note="true by default; check method before quoting a figure as evidence"),
            Column("notes", "text"),
            Column("source_url", "text"),
            Column("source_class", "smallint", note="how far the source can be trusted: 1 an official record, 2 the funder's own word, 3 a third party (news, aggregator, Wikipedia). 3 is UNVERIFIED: say only a third party states it. NULL is a row from before classes"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
            *_TIER,
        ),
        defects=(
            _TIER_DEFECT,
            "Sparse: figures arrive from promoted research and are mostly self-reported — check `method` before quoting one as evidence. outcomes of the grants moved in 0034 sit as text in funder_activity.notes; a zero here is not evidence an organisation measures nothing.",
        ),
    ),
    Table(
        name="news_stories",
        description="Media & Signals: one story per event, its copies folded in as news_links. Cite [news:N].",
        primary_key=('id',),
        foreign_keys=(ForeignKey("main_link_id", "news_links.id"),),
        columns=(
            Column("id", "bigint", cites="news"),
            Column("headline", "text"),
            Column("headline_generated", "boolean", note="true: Sangam wrote it from a social post"),
            Column("summary", "text"),
            Column("published_on", "date"),
            Column("content_kind", "text", values=('news', 'opinion', 'press_release', 'social_post', 'event', 'background', 'other')),
            Column("is_news", "boolean"),
            Column("scope", "text", values=('district', 'state', 'north_east', 'national', 'international')),
            Column("topic", "text", values=('fcra', 'csr_funding', 'ngo_news', 'programme', 'governance', 'other')),
            Column("feed", "text", note="set on a topic story (fcra, csr_trends, ngo_north_east); NULL on an entity story"),
            Column("visibility", "text", note="topic stories only", values=('listed', 'hidden')),
            Column("sentiment", "text", values=('positive', 'neutral', 'negative')),
            Column("place_names", "text[]", note="named places that matched no locations row"),
            Column("main_link_id", "bigint"),
            Column("main_host", "text"),
            Column("first_seen_at", "timestamp with time zone"),
            Column("last_seen_at", "timestamp with time zone"),
            Column("source_url", "text"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
        ),
        defects=(
            "A topic story names no organisation; zero stories for an org does not mean nothing was said about its area. News is pulled from the last 90 days at most, so an older event may be missing.",
            "A topic story with visibility = 'hidden' fell below the listing bar: leave it out unless asked for everything.",
        ),
    ),
    Table(
        name="news_links",
        description="Every copy of a story: one row per URL, the outlet and its date.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("story_id", "news_stories.id"),),
        columns=(
            Column("id", "bigint"),
            Column("url", "text"),
            Column("host", "text"),
            Column("source_type", "text"),
            Column("original_title", "text"),
            Column("snippet", "text"),
            Column("published_on", "date"),
            Column("story_id", "bigint", cites="news"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
        ),
    ),
    Table(
        name="news_story_entities",
        description="Which organisation or funder a story is about, with Sangam's match and confidence (0-1).",
        primary_key=('id',),
        foreign_keys=(ForeignKey("story_id", "news_stories.id"), ForeignKey("org_id", "orgs.id"), ForeignKey("funder_id", "funders.id")),
        columns=(
            Column("id", "bigint"),
            Column("story_id", "bigint", cites="news"),
            Column("org_id", "bigint", cites="org", note="exactly one of org_id / funder_id is set"),
            Column("funder_id", "bigint", cites="funder", note="exactly one of org_id / funder_id is set"),
            Column("match", "real", note="say High from 0.8, Medium from 0.6, else Low; never quote the number"),
            Column("confidence", "real", note="say High from 0.9, Medium from 0.8, else Low; never quote the number"),
            Column("stance", "text", note="the story's stance toward this entity", values=('positive', 'neutral', 'negative')),
            Column("visibility", "text", note="public: on the Registry profile; hidden: staff marked it a wrong match", values=('public', 'listed', 'hidden')),
        ),
        defects=(
            "Leave out visibility = 'hidden': staff marked those a wrong match.",
        ),
    ),
    Table(
        name="news_story_locations",
        description="The states and districts a story is about.",
        primary_key=('story_id', 'location_id'),
        foreign_keys=(ForeignKey("story_id", "news_stories.id"), ForeignKey("location_id", "locations.id")),
        columns=(
            Column("story_id", "bigint", cites="news"),
            Column("location_id", "bigint"),
        ),
    ),
    Table(
        name="news_story_tags",
        description="The sector tags a story is about.",
        primary_key=('story_id', 'tag_id'),
        foreign_keys=(ForeignKey("story_id", "news_stories.id"), ForeignKey("tag_id", "tags.id")),
        columns=(
            Column("story_id", "bigint", cites="news"),
            Column("tag_id", "bigint"),
        ),
    ),
    Table(
        name="org_financials",
        description="An organisation's income and spend, one row per fiscal year.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("org_id", "orgs.id"), ForeignKey("document_id", "documents.id")),
        columns=(
            Column("id", "bigint"),
            Column("org_id", "bigint", cites="org"),
            Column("fiscal_year", "text", note="period label, always 'FYyyyy-yy'"),
            Column("total_income", "numeric"),
            Column("program_spend", "numeric"),
            Column("non_program_spend", "numeric"),
            Column("foreign_contribution", "numeric"),
            Column("is_audited", "boolean"),
            Column("notes", "text"),
            Column("source_url", "text"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
            Column("foreign_unspent", "numeric", note="INR: foreign contribution left unutilised at year end, from the FCRA return"),
            *_TIER,
        ),
        defects=(
            _TIER_DEFECT,
            "Table is empty (0 rows): no accounts have been loaded, so income and spend questions cannot be answered and eligibility gates on revenue cannot be evaluated.",
        ),
    ),
    Table(
        name="org_identifiers",
        description="Statutory registrations of an org (PAN, 12A, 80G, FCRA, Darpan...), one row each, with a status. A row may have no number yet (an application).",
        primary_key=('id',),
        foreign_keys=(ForeignKey("org_id", "orgs.id"),),
        columns=(
            Column("id", "bigint"),
            Column("org_id", "bigint", cites="org"),
            Column("id_type", "text", values=('pan', '12a', '80g', 'fcra', 'csr1', 'darpan', 'cin', 'reg_no')),
            Column("id_value", "text", note="NULL while only applied for: see status and application_ref"),
            Column("verified", "boolean", note="legacy flag from the seed; read status instead"),
            Column("source_url", "text"),
            Column("is_current", "boolean", note="false = superseded, e.g. an old 12A after re-registration"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
            Column("is_public", "boolean", note="false means the number is on file but not published"),
            Column("notes", "text"),
            *_TIER,
            Column("status", "text", note="'applied' is NOT a registration; 'check_blocked' means nobody could read the registry, NEVER that it is valid; 'not_found' means a working source did not list it", values=('applied', 'provisional', 'registered', 'expired', 'suspended', 'cancelled', 'surrendered', 'not_available', 'not_found', 'check_blocked')),
            Column("valid_from", "date"),
            Column("valid_until", "date", note="an FCRA or 12AB/80G approval's end date, when stated"),
            Column("checked_at", "timestamp with time zone", note="when a person or a registry read last confirmed the status"),
            Column("check_method", "text", note="manual_check = a staff member checked by hand; checked_at is when, and it may sit on a registry-tier row", values=('document', 'registry', 'manual_check', 'aggregator')),
            Column("application_ref", "text", note="e.g. a Form 10AB acknowledgement number"),
        ),
        defects=(
            (
                "Only a row with status IN ('registered', 'provisional'), an id_value and is_current is a current "
                "registration. "
                "'applied' is an application, 'check_blocked' means the registry could not be read (never "
                "'valid'), and 'not_found' means a working source did not list it. Filter on status, never on "
                "the row existing."
            ),
            _TIER_DEFECT,
        ),
    ),
    Table(
        name="org_locations",
        description="Where an org is registered or operates. Join table.",
        primary_key=('org_id', 'location_id'),
        foreign_keys=(ForeignKey("location_id", "locations.id"), ForeignKey("org_id", "orgs.id"), ForeignKey("program_id", "programs.id")),
        columns=(
            Column("org_id", "bigint", cites="org"),
            Column("location_id", "bigint"),
            Column("role", "text", values=('registered', 'operates', 'funds')),
            Column("program_id", "bigint", note="the org's programme that runs in this place, when a source says so; NULL means not stated"),
            Column("valid_from", "date"),
            Column("valid_to", "date"),
            Column("note", "text"),
            Column("source_url", "text"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
            *_TIER,
        ),
        defects=(_TIER_DEFECT,),
    ),
    Table(
        name="org_tags",
        description="Which sector/population/theme tags an org carries. Join table.",
        primary_key=('org_id', 'tag_id'),
        foreign_keys=(ForeignKey("org_id", "orgs.id"), ForeignKey("tag_id", "tags.id")),
        columns=(
            Column("org_id", "bigint", cites="org"),
            Column("tag_id", "bigint"),
            Column("role", "text", values=('primary', 'secondary')),
            Column("is_inferred", "boolean"),
            Column("tagged_by", "text"),
            Column("note", "text"),
        ),
        defects=(
            "Themes are tags of kind 'domain', 'theme' or 'sub_theme' (the /resources/taxonomy tree, parent_id upward), plus 'population'; programme tags are in program_tags. A sub_theme reaches its Schedule VII clauses through tag_links (linked tag kind 'csr_sector'). kind='sector' rows are legacy NGO Darpan labels that compare_fit no longer reads. An org with no rows is untagged, so a zero overlap from its side is 'not recorded', never 'no focus'.",
        ),
    ),
    Table(
        name="orgs",
        description="CSOs/NGOs in the FFRH cohort. One row per organisation.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("registered_location_id", "locations.id"), ForeignKey("parent_id", "orgs.id")),
        columns=(
            Column("id", "bigint", cites="org"),
            Column("slug", "text", note="stable url key, lower-case, e.g. 'kabil'"),
            Column("name", "text", note="trigram-indexed; use similarity(name, 'x') > 0.3 for fuzzy matching"),
            Column("org_kind", "text", values=('cso', 'intermediary', 'government')),
            Column("cohort", "text", note="which FFRH cohort the org belongs to"),
            Column("legal_form", "text", note="FREE TEXT, not an enum - values like 'Public Charitable Trust'. Profile it before filtering"),
            Column("registration_date", "date"),
            Column("registered_location_id", "bigint", note="-> locations.id, usually a district. See the locations caveat"),
            Column("contact", "jsonb", heavy=True),
            Column("sections", "jsonb", heavy=True),
            Column("profile", "jsonb", heavy=True),
            Column("source_url", "text"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("content_hash", "text"),
            Column("extractor_version", "text"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("archive_url", "text"),
            Column("registry_status", "text", note="'hidden' rows are staff-only; 'placeholder' is a stub, not a profile", values=('placeholder', 'in_vetting', 'full_profile', 'hidden')),
            Column("website", "text", note="the organisation's own site"),
            Column("description", "text", note="a few sentences in the organisation's own words; claimed unless a document states it"),
            Column("aliases", "text[]", note="every other spelling a source used: short names, filings, directories. Match names against these too"),
            Column("staff_count", "integer", note="people employed, as the source states; staff_count_note says what was counted and where"),
            Column("staff_count_note", "text", note="e.g. '20+ full-time professionals (team page)'. Differing counts across sources are reported as conflicts, not averaged"),
            Column("registered_address", "text", note="the registered office as printed"),
            Column("parent_id", "bigint", cites="org", note="the organisation this one belongs to or was spun out of, when a source says so and Sangam holds it"),
            *_TIER,
        ),
        defects=(
            _TIER_DEFECT,
            (
                "source_url is the NGO Darpan portal's SEARCH page, not a per-organisation record: "
                "11 rows share 4 URLs. Treat it as where the row was looked up, NOT as evidence for "
                "any particular field, and never cite it as the organisation's own page."
            ),
            (
                "fetched_at is NULL on 8 of 11 rows, so the freshness rule cannot fire for them. "
                "Say the date is not recorded rather than implying the data is current."
            ),
        ),
    ),
    Table(
        name="program_tags",
        description="Tags on a programme. Join table.",
        primary_key=('program_id', 'tag_id'),
        foreign_keys=(ForeignKey("program_id", "programs.id"), ForeignKey("tag_id", "tags.id")),
        columns=(
            Column("program_id", "bigint"),
            Column("tag_id", "bigint"),
            Column("role", "text", values=('primary', 'secondary')),
            Column("is_inferred", "boolean"),
            Column("tagged_by", "text"),
            Column("note", "text"),
        ),
        defects=(
            "Table is empty (0 rows): no programme has been tagged, so an INNER JOIN from programs through this table silently returns nothing. Outer-join it, or read programs directly.",
        ),
    ),
    Table(
        name="programs",
        description="A programme run by an org, or a funding programme run by a funder — exactly one owner.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("funder_id", "funders.id"), ForeignKey("org_id", "orgs.id"), ForeignKey("parent_id", "programs.id"), ForeignKey("document_id", "documents.id")),
        columns=(
            Column("id", "bigint"),
            Column("org_id", "bigint", cites="org", note="exactly one of org_id / funder_id is set (enforced by CHECK)"),
            Column("funder_id", "bigint", cites="funder", note="exactly one of org_id / funder_id is set (enforced by CHECK)"),
            Column("name", "text"),
            Column("description", "text"),
            Column("status", "text"),
            Column("start_date", "date"),
            Column("end_date", "date"),
            Column("details", "jsonb", heavy=True),
            Column("source_url", "text"),
            Column("source_class", "smallint", note="how far the source can be trusted: 1 an official record, 2 the funder's own word, 3 a third party (news, aggregator, Wikipedia). 3 is UNVERIFIED: say only a third party states it. NULL is a row from before classes"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("content_hash", "text"),
            Column("extractor_version", "text"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
            Column("parent_id", "bigint", note="hierarchy within one owner"),
            Column("kind", "text", note="a funder's own rows run theme > programme > component or phase, linked by parent_id; a component is a part of a programme the funder reports spend on", values=('theme', 'programme', 'component', 'phase', 'project')),
            Column("is_enabler", "boolean"),
            *_TIER,
        ),
        defects=(_TIER_DEFECT,),
    ),
    Table(
        name="reference_figures",
        description="External benchmarks for budgeting: cost per beneficiary, overhead norms, salary ranges.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("tag_id", "tags.id"), ForeignKey("location_id", "locations.id"), ForeignKey("funder_id", "funders.id"), ForeignKey("document_id", "documents.id")),
        columns=(
            Column("id", "bigint"),
            Column("kind", "text", values=('cost_per_beneficiary', 'overhead_norm', 'salary_benchmark', 'unit_cost', 'outcome_rate', 'sroi_ratio', 'district_indicator', 'state_indicator', 'other')),
            Column("name", "text"),
            Column("value", "numeric"),
            Column("value_text", "text"),
            Column("unit", "text"),
            Column("tag_id", "bigint"),
            Column("location_id", "bigint"),
            Column("funder_id", "bigint", cites="funder"),
            Column("period", "text"),
            Column("notes", "text"),
            Column("source_url", "text"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
        ),
        defects=(
            "Table is empty (0 rows): no benchmark has been loaded yet.",
        ),
    ),
    Table(
        name="rfp_locations",
        description="Geographies an RFP covers. Join table.",
        primary_key=('rfp_id', 'location_id'),
        foreign_keys=(ForeignKey("location_id", "locations.id"), ForeignKey("rfp_id", "rfps.id")),
        columns=(
            Column("rfp_id", "bigint"),
            Column("location_id", "bigint"),
            Column("role", "text", values=('registered', 'operates', 'funds')),
            Column("valid_from", "date"),
            Column("valid_to", "date"),
            Column("note", "text"),
            Column("source_url", "text"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
        ),
        defects=(
            "Filled only with rfps, by make calls-pull and Import. Few funders run open calls, so no row means none was found, not that none exists.",
        ),
    ),
    Table(
        name="rfp_matches",
        description="Which orgs were flagged as a fit for an RFP, and what each org chose. Join table.",
        primary_key=('rfp_id', 'org_id'),
        foreign_keys=(ForeignKey("org_id", "orgs.id"), ForeignKey("rfp_id", "rfps.id")),
        columns=(
            Column("rfp_id", "bigint"),
            Column("org_id", "bigint", cites="org"),
            Column("match_score", "numeric"),
            Column("match_notes", "text"),
            Column("status", "text", values=('flagged', 'saved', 'reviewed', 'dismissed')),
            Column("matched_by", "text"),
            Column("matched_at", "timestamp with time zone"),
            Column("week_of", "date"),
        ),
        defects=(
            "Rows are written by make calls-pull and calls-match for orgs with members that share a domain with the call (matched_by 'rules:domain' until the org acts, then the user's id; match_score is empty). status is the org's own choice (saved, or dismissed for 'not for us'), never a judgement of fit; no row means the call was not matched, not that it does not fit.",
        ),
    ),
    Table(
        name="rfp_tags",
        description="Tags on an RFP. Join table.",
        primary_key=('rfp_id', 'tag_id'),
        foreign_keys=(ForeignKey("rfp_id", "rfps.id"), ForeignKey("tag_id", "tags.id")),
        columns=(
            Column("rfp_id", "bigint"),
            Column("tag_id", "bigint"),
            Column("role", "text", values=('primary', 'secondary')),
            Column("is_inferred", "boolean"),
            Column("tagged_by", "text"),
            Column("note", "text"),
        ),
        defects=(
            "Filled only with rfps, by make calls-pull and Import. Few funders run open calls, so no row means none was found, not that none exists.",
        ),
    ),
    Table(
        name="rfps",
        description="Open calls for proposals published by funders.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("funder_id", "funders.id"),),
        columns=(
            Column("id", "bigint"),
            Column("funder_id", "bigint", cites="funder"),
            Column("title", "text"),
            Column("url", "text"),
            Column("status", "text", values=('open', 'closed', 'removed')),
            Column("deadline", "date"),
            Column("amount_min", "numeric"),
            Column("amount_max", "numeric"),
            Column("eligibility", "jsonb", heavy=True),
            Column("details", "jsonb", heavy=True),
            Column("valid_from", "timestamp with time zone"),
            Column("valid_to", "timestamp with time zone"),
            Column("source_url", "text"),
            Column("source_class", "smallint", note="how far the source can be trusted: 1 an official record, 2 the funder's own word, 3 a third party (news, aggregator, Wikipedia). 3 is UNVERIFIED: say only a third party states it. NULL is a row from before classes"),
            Column("source_name", "text"),
            Column("fetched_at", "timestamp with time zone"),
            Column("content_hash", "text"),
            Column("extractor_version", "text"),
            Column("as_of", "text", note="the period the source describes, e.g. 'FY2023-24' - NOT when it was fetched"),
            Column("document_id", "bigint", note="the documents row this fact was read from, when there is one"),
            Column("archive_url", "text"),
        ),
        defects=(
            "Filled by make calls-pull (a one-time pull of known funders' call pages) and by Import. Few Indian funders publish open calls, so few rows exist: zero rows means none was found, not that none exists. status 'open' with a past deadline means the pull has not run since.",
        ),
    ),
    Table(
        name="rubric_criteria",
        description="The individual criteria of a rubric, with their point values.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("parent_id", "rubric_criteria.id"), ForeignKey("rubric_id", "rubrics.id")),
        columns=(
            Column("id", "bigint"),
            Column("rubric_id", "bigint"),
            Column("parent_id", "bigint"),
            Column("code", "text"),
            Column("label", "text"),
            Column("points", "integer"),
            Column("guiding_question", "text"),
        ),
    ),
    Table(
        name="rubrics",
        description="A versioned scoring rubric.",
        primary_key=('id',),
        columns=(
            Column("id", "bigint"),
            Column("version", "text"),
            Column("name", "text"),
            Column("total_points", "integer"),
            Column("notes", "text"),
            Column("created_at", "timestamp with time zone"),
        ),
    ),
    Table(
        name="score_adjustments",
        description="Changes the Sangam vetting team made to a fit score's criterion scores.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("criterion_id", "rubric_criteria.id"), ForeignKey("fit_score_id", "fit_scores.id")),
        columns=(
            Column("id", "bigint"),
            Column("fit_score_id", "bigint", cites="score"),
            Column("criterion_id", "bigint"),
            Column("old_score", "integer"),
            Column("new_score", "integer"),
            Column("reason", "text"),
            Column("adjusted_at", "timestamp with time zone"),
        ),
    ),
    Table(
        name="tag_links",
        description="Cross-references between two tags: a sub_theme's SDGs, Schedule VII clause and schemes; a lens's SDG.",
        primary_key=('tag_id', 'linked_tag_id'),
        foreign_keys=(ForeignKey("tag_id", "tags.id"), ForeignKey("linked_tag_id", "tags.id")),
        columns=(
            Column("tag_id", "bigint", note="the sub_theme or lens"),
            Column("linked_tag_id", "bigint", note="what it points at; that tag's kind says what the link means (sdg, csr_sector, scheme)"),
            Column("note", "text", note="for a csr_sector link, the MCA sector name(s) under the clause"),
        ),
    ),
    Table(
        name="tags",
        description="The controlled vocabulary: sectors, populations, Schedule VII, and the domain -> theme -> sub_theme taxonomy.",
        primary_key=('id',),
        foreign_keys=(ForeignKey("parent_id", "tags.id"),),
        columns=(
            Column("id", "bigint"),
            Column("slug", "text"),
            Column("label", "text", note="the human-readable tag, e.g. 'Education'. Profile it before filtering"),
            Column("kind", "text", values=('sdg', 'sector', 'population', 'darpan_sector', 'theme', 'domain', 'cell', 'csr_sector', 'scheme', 'sub_theme', 'lens')),
            Column("parent_id", "bigint", note="the taxonomy tree: a sub_theme's parent is its theme, a theme's is its domain"),
            Column("taxonomy_ref", "text"),
            Column("domain", "text", note="'livelihoods' | 'health' | 'education' | 'environment' | 'others'; required for kind 'domain' and 'cell'"),
            Column("code", "text"),
            Column("level", "text"),
            Column("description", "text"),
            Column("meta", "jsonb", note="crosswalk: sdgs, sectors, maps_to, refs"),
            Column("status", "text", note="'deprecated' rows are kept so old links resolve - exclude them from vocabularies", values=('draft', 'active', 'deprecated')),
            Column("replaced_by", "bigint"),
            Column("sort_order", "integer"),
        ),
    ),
    Table(
        name="us_foundations",
        description="Every US organisation that e-filed a Form 990-PF (a private foundation's return) in the IRS e-file index, 2022-2026: a lookup by EIN, not funders.",
        primary_key=('ein',),
        columns=(
            Column("ein", "text", note="'NN-NNNNNNN', as funders.external_ids->>'ein' spells it: join on that to say a Sangam funder is a US private foundation"),
            Column("name", "text", note="as the latest filing gives it, mostly upper case and sometimes with 'C/O' or 'FKA' in it; trigram-indexed, use similarity() for fuzzy matching"),
            Column("latest_tax_period", "text", note="YYYYMM, the month the latest filed tax year ended"),
            Column("tax_periods", "text[]", note="every period it filed in the index years"),
            Column("latest_object_id", "text", note="the IRS ID of the latest filing's XML"),
            Column("latest_xml_batch_id", "text", note="NULL in the 2022 and 2023 indexes"),
            Column("source_url", "text", note="the IRS index file the latest filing is listed in"),
            Column("fetched_at", "timestamp with time zone"),
        ),
        defects=(
            "Says only that an organisation files a 990-PF: no grants, amounts, assets or countries. Never answer whether a foundation funds India, or how much, from this table.",
            "Only e-filed returns in the 2022-2026 indexes: a foundation that filed on paper, or not since 2022, is missing. Absence is not evidence that an organisation is not a private foundation.",
        ),
    ),

)

CATALOG: Mapping[str, Table] = MappingProxyType({t.name: t for t in _TABLES})

TABLE_NAMES: frozenset[str] = frozenset(CATALOG)

COLUMNS: Mapping[str, Mapping[str, Column]] = MappingProxyType(
    {name: MappingProxyType({c.name: c for c in t.columns}) for name, t in CATALOG.items()}
)

# What sqlglot's qualify() needs: EVERY column, including heavy ones. A reduced schema here would make a
# heavy column unresolvable when asked for by name, which is not the intent — `*` should omit them, naming.
SQLGLOT_SCHEMA: dict[str, dict[str, str]] = {
    name: {c.name: c.type for c in t.columns} for name, t in CATALOG.items()
}

STAR_COLUMNS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {name: tuple(c.name for c in t.columns if not c.heavy) for name, t in CATALOG.items()}
)

# (table, column) -> citation kind. Set on primary keys AND on every foreign key pointing at one, so a row
# from programs or contacts is citable through the org_id/funder_id it already carries.
CITE_COLUMNS: Mapping[tuple[str, str], str] = MappingProxyType(
    {(name, c.name): c.cites for name, t in CATALOG.items() for c in t.columns if c.cites}
)

# One line per table, sorted: what db_list_tables prints and the prompt's {{TABLE_MAP}} holds.
TABLE_MAP: str = "\n".join(f"  {name} — {t.description}" for name, t in sorted(CATALOG.items()))

DEFECTS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {name: t.defects for name, t in CATALOG.items() if t.defects}
)

# The three provenance roles the SQL tools surface, and the column each is normally stored in.
# Twenty-one of the catalogued tables carry this set; the rest are join tables, Sangam's own
# rubric output, or reference data, and have no external source to point at.
PROVENANCE_ROLES: tuple[str, ...] = ("url", "name", "fetched")

_ROLE_COLUMNS: Mapping[str, str] = MappingProxyType(
    {"url": "source_url", "name": "source_name", "fetched": "fetched_at"}
)

# One table names its link differently. Spelled out rather than left to miss silently:
# news_links.url is the copy's own address, and the link all the same.
_ROLE_ALIASES: Mapping[str, Mapping[str, str]] = MappingProxyType(
    {"news_links": MappingProxyType({"url": "url"})}
)


def _provenance_of(table: Table) -> Mapping[str, str]:
    names = {c.name for c in table.columns}
    aliases = _ROLE_ALIASES.get(table.name, {})
    found: dict[str, str] = {}
    for role in PROVENANCE_ROLES:
        column = aliases.get(role, _ROLE_COLUMNS[role])
        if column in names:
            found[role] = column
    # A source name or a date with no link cites nothing a reader can open.
    return MappingProxyType(found) if "url" in found else MappingProxyType({})


# table -> {role: column}. Derived, never hand-listed, so a table added to the catalog with the
# provenance columns the conventions require gets its sources surfaced without a second edit.
PROVENANCE_COLUMNS: Mapping[str, Mapping[str, str]] = MappingProxyType(
    {name: cols for name, t in CATALOG.items() if (cols := _provenance_of(t))}
)

# Tables that exist in the database and are deliberately NOT in the catalog. Named so verify_against_db()
# can stay quiet about them while still reporting a genuinely new table that nobody has made a decision.
KNOWN_EXCLUDED: frozenset[str] = frozenset(
    {
        # Media & Signals' pipeline state: per-link scores and each subject's search watermark.
        "news_link_scores",
        "news_watch",
        # Import's save log: who saved what, and each catalog row's before and after, for undo.
        "promotions",
        "catalog_writes",
        # Every deleted document row, private uploads included, kept for a staff restore.
        "deleted_documents",
        # Loader bookkeeping for mca_csr_lines: each year's sheet hash.
        "mca_csr_loads",
        # What people told Ask about themselves: read only by its own middleware, as the caller, never by db_query.
        "ask_memory",
        # Serialized conversation history — every user's full chat, in this same
        # database. The single most sensitive thing here.
        "checkpoints",
        "checkpoint_blobs",
        "checkpoint_writes",
        "checkpoint_migrations",
        # Account records and who-talked-to-what.
        "users",
        "threads",
        # Access control, not registry data: it maps users (excluded above) to orgs.
        "org_members",
        # Private org data with no per-caller filter yet: every org's drafts,
        # amounts and decisions. Catalogue it when queries run as the caller.
        "proposals",
        # Importer bookkeeping, not catalog data: run history and the review queue.
        # Sangam Import has its own tools for these; Ask Sangam has no use for them.
        "ingest_runs",
        "ingest_run_items",
        "ingest_source_proposals",
        "entity_research",
        "resolution_queue",
        # The funder pool's queue and its worker switches.
        "funder_pool",
        "funder_ingest_settings",
        "funder_pool_status",
        # The NGO pool's queue and its worker switches.
        "ngo_pool",
        "ngo_ingest_settings",
        "ngo_pool_status",
        # What each make source-check WRITE=1 run found, per source.
        "source_checks",
        # One row per change check run: its depth, decision and who ran it.
        "source_check_runs",
        # The page and report versions Scout read, for its change check.
        "source_snapshots",
        # One organisation's Doc Vault findings, quoting its private files.
        "vault_research",
        # Funder Match's saved runs, private to each org; served by /api/funder-matches, read by the page.
        "funder_matches",
        "funder_match_details",
        # Which funders an org has hidden from its match list.
        "funder_match_hidden",
        # Infrastructure.
        "schema_migrations",
        "graph_ingest_log",
    }
)


def _self_check() -> None:
    """Fail at import if the catalog contradicts itself."""
    for name, table in CATALOG.items():
        cols = COLUMNS[name]
        if not table.columns:
            raise ValueError(f"catalog: {name} has no columns")
        if not table.primary_key:
            raise ValueError(f"catalog: {name} has no primary key")
        for pk in table.primary_key:
            if pk not in cols:
                raise ValueError(f"catalog: {name}.{pk} is a primary key but is not listed")
        for fk in table.foreign_keys:
            if fk.column not in cols:
                raise ValueError(f"catalog: {name}.{fk.column} is a foreign key but is not listed")
            target_table, _, target_col = fk.references.partition(".")
            if target_table not in CATALOG:
                raise ValueError(
                    f"catalog: {name}.{fk.column} references {fk.references}, "
                    f"but {target_table} is not in the catalog"
                )
            if target_col not in COLUMNS[target_table]:
                raise ValueError(f"catalog: {name}.{fk.column} references missing {fk.references}")
        for column in table.columns:
            if column.cites and column.cites not in {"org", "funder", "activity", "score", "news", "mca"}:
                raise ValueError(f"catalog: {name}.{column.name} cites unknown kind {column.cites!r}")


_self_check()


async def verify_against_db(conn: Any) -> list[str]:
    """Problems found comparing the catalog to the live schema; empty when clean."""
    rows = await (
        await conn.execute(
            "SELECT table_name, column_name FROM information_schema.columns "
            "WHERE table_schema = 'public'"
        )
    ).fetchall()

    live: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        live[row["table_name"]].add(row["column_name"])

    problems: list[str] = []
    for name, table in CATALOG.items():
        if name not in live:
            problems.append(f"catalog table {name!r} does not exist in the database")
            continue
        missing = sorted({c.name for c in table.columns} - live[name])
        if missing:
            problems.append(f"{name}: catalog lists columns the database does not have: {', '.join(missing)}")

    # The chat runs as the caller, so a column `authenticated` cannot SELECT fails 42501 for everyone.
    # anon may be shut out of a whole table (rfp_matches), but a table it reads in part breaks `SELECT *`.
    pairs = [(t, c.name) for t, table in CATALOG.items() for c in table.columns if c.name in live[t]]
    denied = await (
        await conn.execute(
            "WITH p AS (SELECT t, c, has_column_privilege('authenticated', t, c, 'SELECT') AS auth, "
            "has_column_privilege('anon', t, c, 'SELECT') AS anon "
            "FROM unnest(%s::text[], %s::text[]) AS p(t, c)) "
            "SELECT 'authenticated' AS role, t, string_agg(c, ', ' ORDER BY c) AS cols FROM p "
            "WHERE NOT auth GROUP BY t "
            "UNION ALL "
            "SELECT 'anon', t, string_agg(c, ', ' ORDER BY c) FILTER (WHERE NOT anon) FROM p "
            "GROUP BY t HAVING bool_or(anon) AND NOT bool_and(anon) "
            "ORDER BY role, t",
            ([t for t, _ in pairs], [c for _, c in pairs]),
        )
    ).fetchall()
    for row in denied:
        problems.append(f"{row['t']}: role {row['role']} cannot SELECT catalog column(s): {row['cols']}")
    return problems


def undeclared_tables(live_table_names: set[str]) -> list[str]:
    """Live tables that are neither in the catalog nor knowingly excluded."""
    return sorted(live_table_names - TABLE_NAMES - KNOWN_EXCLUDED)
