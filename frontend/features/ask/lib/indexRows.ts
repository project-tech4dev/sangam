import type { ActivityLineRow, FunderListItem, OrgListItem, PartnerLineRow, ScoreRow } from "@/lib/api";
import { formatInr, titleCase } from "@/lib/format";
import type { IndexPayload } from "../AskWorkspace";

// One mapping for the rows the page loads and the ones a cited answer looks up later.
export const orgEntry = (o: OrgListItem): IndexPayload["orgs"][number] => ({
  id: o.id,
  slug: o.slug,
  name: titleCase(o.name),
  sourceUrl: o.source_url,
  sourceName: o.source_name,
  fetchedAt: o.fetched_at,
});

export const funderEntry = (f: FunderListItem): IndexPayload["funders"][number] => ({
  id: f.id,
  slug: f.slug,
  name: f.name,
  sourceUrl: f.source_url,
  sourceName: f.source_name,
  fetchedAt: f.fetched_at,
});

// A score has no provenance: it is Sangam's own rubric judgement.
export const scoreEntry = (s: ScoreRow, funderSlug: string | undefined): IndexPayload["scores"][number] => ({
  id: s.id,
  funderSlug: funderSlug ?? String(s.funder_id),
  orgName: s.org_name ?? `org #${s.org_id}`,
  funderName: s.funder_name ?? `funder #${s.funder_id}`,
  rubricVersion: s.rubric_version,
});

// A line's amount beside its label, so two lines of one year read apart; null is not public, so nothing.
const withAmount = (label: string, amount: number | null) => (amount == null ? label : `${label} · ${formatInr(amount)}`);

export const activityEntry = (l: PartnerLineRow): IndexPayload["activities"][number] => ({
  id: l.id,
  // The partner organisation when Sangam holds it, else the funder whose line it is.
  href: l.partner_org_slug ? `/registry/${l.partner_org_slug}` : `/registry/funders/${l.funder_slug}`,
  title: `${l.funder_name} → ${l.partner_name}${l.project_name ? `: ${l.project_name}` : ""}`,
  short: withAmount(`${l.funder_name} → ${l.partner_name}`, l.amount),
  sourceUrl: l.source_url,
  sourceName: l.source_name,
  fetchedAt: l.fetched_at,
});

// A cited line of any kind, named by what it records; the answer already names the funder beside it.
export const citedActivityEntry = (l: ActivityLineRow): IndexPayload["activities"][number] => {
  const fy = l.fiscal_year;
  const label =
    l.kind === "partner" && l.partner_name ? `${l.funder_name} → ${l.partner_name}`
    : l.kind === "footprint" ? (l.place_name ? `${fy} · ${l.place_name}` : `${fy} place`)
    : l.kind === "programme" ? `${fy} · ${l.program_name ?? "programme"}`
    : `${fy} spend`;
  const short = l.kind === "footprint" ? label : withAmount(label, l.amount);
  return {
    id: l.id,
    href: l.partner_org_slug ? `/registry/${l.partner_org_slug}` : `/registry/funders/${l.funder_slug}`,
    title: l.kind === "partner" ? withAmount(`${label}${l.project_name ? `: ${l.project_name}` : ""}`, l.amount) : `${l.funder_name} · ${short}`,
    short,
    sourceUrl: l.source_url,
    sourceName: l.source_name,
    fetchedAt: l.fetched_at,
  };
};
