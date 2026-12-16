"use client";

import Link from "next/link";
import { ListMore } from "@/components/ui";
import type {
  CsrYear, DomainSpend, EntityRef, Filing, IndiaMoneyYear, PartnerGroupPage, ProgramNode, ProjectCounts, ProjectLine, SpendLine, ThemeSpend,
} from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { countryName, FunderCountries, FunderIndiaMoney, FunderProjects } from "./FunderIndiaMoney";
import {
  CsrChart, CsrTable, DomainShareChart, DomainTable, domainShares, ThemeList, useView, ViewSwitch,
} from "./GivingCharts";
import { distinctLines, usePartnerGroups } from "./partnerGroups";
import { Card, Empty, inr, PTag, shortSource, SourceLink } from "./shared";

type SpendRow = { key: string; label: string; cells: Map<string, SpendLine> };

/* One row per programme; a second line for the same programme and year opens another row rather than being lost. */
export function spendRows(spend: SpendLine[]): SpendRow[] {
  const rows: SpendRow[] = [];
  let unnamed = 0;
  for (const line of [...spend].sort((a, b) => a.id - b.id)) {
    const key = line.program_id != null ? `p${line.program_id}` : line.program_name ? `n${line.program_name}` : `l${line.id}`;
    const row = rows.find((r) => r.key === key && !r.cells.has(line.fiscal_year));
    if (row) {
      row.cells.set(line.fiscal_year, line);
      continue;
    }
    const twins = rows.filter((r) => r.key === key).length;
    const base = line.program_name ?? `Unnamed component ${++unnamed}`;
    rows.push({ key, label: twins ? `${base} (${twins + 1})` : base, cells: new Map([[line.fiscal_year, line]]) });
  }
  return rows;
}

const cell = (line?: SpendLine) =>
  line?.amount != null ? formatMoney(Number(line.amount), line.amount_original, line.currency) : inr(null);

/* Spend by programme component and year; the programme's own total, when its components are listed, is the last row. */
function SpendTable({ spend, programs }: { spend: SpendLine[]; programs: ProgramNode[] }) {
  const years = [...new Set(spend.map((s) => s.fiscal_year))].sort();
  const parentOf = new Map(programs.map((p) => [p.id, p.parent_id]));
  const rows = spendRows(spend);
  const isRoot = (r: SpendRow) => r.key.startsWith("p") && !parentOf.get(Number(r.key.slice(1)));
  const roots = rows.filter(isRoot);
  const total = roots.length === 1 && rows.length > 1 ? roots[0] : null;
  const ordered = total ? [...rows.filter((r) => r !== total), total] : rows;
  const sources = [...new Map(spend.filter((s) => s.source_url).map((s) => [s.source_url, s])).values()];
  return (
    <>
      <div className="profile-table-wrap">
        <table className="profile-table">
          <thead><tr><th>{total ? total.label : "Programme"}</th>{years.map((y) => <th key={y}>{y}</th>)}</tr></thead>
          <tbody>
            {ordered.map((row) => (
              <tr key={`${row.key}-${row.label}`} className={row === total ? "profile-total" : undefined}>
                <td>{row === total ? "Total" : row.label}</td>
                {years.map((y) => <td key={y} className="profile-num">{cell(row.cells.get(y))}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="profile-row">
        {sources.map((s) => <SourceLink key={s.id} url={s.source_url} label={shortSource(s.source_name, s.source_url)} />)}
      </div>
    </>
  );
}

export function FunderGiving({
  slug, spend, csrYears, partners, programs, parent, indiaCsr = null, indiaMoney = [], filings = [], projects = [],
  projectCounts = { projects: 0, counted: 0, loans: 0, untyped: 0, share_unknown: 0 }, domainSpend = [], themeSpend = [],
}: {
  slug: string; spend: SpendLine[]; csrYears: CsrYear[]; partners: PartnerGroupPage;
  programs: ProgramNode[]; parent: EntityRef | null; indiaCsr?: boolean | null;
  indiaMoney?: IndiaMoneyYear[]; filings?: Filing[];
  projects?: ProjectLine[]; projectCounts?: ProjectCounts; domainSpend?: DomainSpend[]; themeSpend?: ThemeSpend[];
}) {
  const { groups, busy, more } = usePartnerGroups(partners, `/api/funders/${slug}/partners`);
  const [csrView, setCsrView] = useView();
  const [domainView, setDomainView] = useView();
  const shares = domainShares(domainSpend);
  const csrSource = (c: CsrYear) => <SourceLink url={c.source_url} label={shortSource(c.source_name, c.source_url)} />;

  return (
    <div className="profile-tab">
      {(indiaMoney.length > 0 || filings.length > 0) && <FunderIndiaMoney money={indiaMoney} filings={filings} />}
      <FunderCountries filings={filings} />
      <FunderProjects projects={projects} counts={projectCounts} />

      {/* A funder known not to be under India's CSR law files no CSR, so an empty card would only look like a gap. */}
      {(spend.length > 0 || indiaCsr !== false) && (
        <Card kicker="The foundation's own spend, by programme component">
          {spend.length === 0 ? <Empty>No programme spend recorded yet.</Empty> : <SpendTable spend={spend} programs={programs} />}
        </Card>
      )}

      {(csrYears.length > 0 || indiaCsr !== false) && <Card
        kicker={parent ? `CSR by year · ${parent.name}, the statutory filer` : "CSR by year"}
        aside={csrYears.length > 0 ? <ViewSwitch view={csrView} onChange={setCsrView} label="CSR by year" /> : undefined}
      >
        {csrYears.length === 0 ? <Empty>No CSR filings recorded yet.</Empty> : csrView === "chart" ? (
          <>
            <p className="profile-sm muted">What the law asked it to spend (2% of average net profit) against what it spent,
              from its statutory CSR reports. &ldquo;Not read&rdquo;: the obligation is on file, but not what was spent.</p>
            <CsrChart years={csrYears} />
            {/* The chart is one image to a screen reader, so the figures stay in the page as a table it can read. */}
            <div className="sr-only"><CsrTable years={csrYears} source={(c) => shortSource(c.source_name, c.source_url)} /></div>
            <div className="profile-row">
              {[...new Map(csrYears.filter((c) => c.source_url).map((c) => [c.source_url, c])).values()].map(
                (c) => <span key={c.source_url}>{csrSource(c)}</span>)}
            </div>
          </>
        ) : <CsrTable years={csrYears} source={csrSource} />}
      </Card>}

      {shares.length > 0 && (
        <Card kicker="Where the money went"
          aside={<ViewSwitch view={domainView} onChange={setDomainView} label="Where the money went" />}>
          <p className="profile-sm muted">How each year&rsquo;s CSR spend divided between domains, as a share of its
            project-wise spend lines; each line is classified from its project name. &ldquo;Not classified&rdquo; is spend
            Sangam could not place in a domain.</p>
          {domainView === "chart" ? (
            <>
              <DomainShareChart years={shares} />
              <div className="sr-only"><DomainTable years={shares} /></div>
            </>
          ) : <DomainTable years={shares} />}
          <ThemeList themes={themeSpend} />
        </Card>
      )}

      <Card
        kicker={`Partners · ${partners.total}`}
        aside={partners.total > 0 ? (
          <span className="muted profile-sm">
            {partners.in_registry} in the Registry{partners.has_amounts ? "" : " · no amounts published"}
          </span>
        ) : undefined}
      >
        {partners.total === 0 && <Empty>No partners recorded yet.</Empty>}
        {groups.map((g) => {
          return (
            <div key={g.key} className="profile-line profile-line-tight">
              <div className="profile-row">
                {g.org_slug ? (
                  <Link href={`/registry/${g.org_slug}`} className="profile-strong">{g.name}</Link>
                ) : (
                  <strong>{g.name}</strong>
                )}
              </div>
              {distinctLines(g).map((line) => (
                <div key={line.id} className="profile-row profile-metric">
                  <PTag>{line.fy_is_dated ? line.fiscal_year : "undated"}</PTag>
                  {line.recipient_country && line.recipient_country !== "IN" && <PTag>{countryName(line.recipient_country)}</PTag>}
                  {line.duplicate_of != null && <PTag>repeats a filed grant · not counted</PTag>}
                  {line.amount != null && <span className="muted">{formatMoney(Number(line.amount), line.amount_original, line.currency)}</span>}
                  {(line.project_name || line.program_name) && (
                    <span className="muted profile-sm">{line.project_name ?? line.program_name}</span>
                  )}
                  <SourceLink url={line.source_url} />
                </div>
              ))}
            </div>
          );
        })}
        {partners.total > groups.length && (
          <ListMore shown={groups.length} total={partners.total} onMore={more} page={20} busy={busy} />
        )}
      </Card>
    </div>
  );
}
