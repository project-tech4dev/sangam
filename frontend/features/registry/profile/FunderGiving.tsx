"use client";

import type {
  CsrYear, DomainSpend, EntityRef, Filing, IndiaMoneyYear, ProgramNode, ProjectCounts, ProjectLine, SpendLine, ThemeSpend,
} from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { FunderCountries, FunderIndiaMoney, FunderProjects } from "./FunderIndiaMoney";
import {
  CsrChart, CsrTable, DomainShareChart, DomainTable, domainShares, ThemeList, useView, ViewSwitch,
} from "./GivingCharts";
import { Card, Empty, inr, shortSource, SourceLink } from "./shared";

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
  spend, csrYears, partnerCount = 0, onPartners, programs, parent, indiaCsr = null, indiaMoney = [], filings = [], projects = [],
  projectCounts = { projects: 0, counted: 0, loans: 0, untyped: 0, share_unknown: 0 }, domainSpend = [], themeSpend = [],
}: {
  spend: SpendLine[]; csrYears: CsrYear[]; partnerCount?: number; onPartners?: () => void;
  programs: ProgramNode[]; parent: EntityRef | null; indiaCsr?: boolean | null;
  indiaMoney?: IndiaMoneyYear[]; filings?: Filing[];
  projects?: ProjectLine[]; projectCounts?: ProjectCounts; domainSpend?: DomainSpend[]; themeSpend?: ThemeSpend[];
}) {
  const [csrView, setCsrView] = useView();
  const [domainView, setDomainView] = useView();
  const shares = domainShares(domainSpend);
  const nothing = indiaMoney.length === 0 && filings.length === 0 && projectCounts.projects === 0 && spend.length === 0
    && csrYears.length === 0 && indiaCsr === false && shares.length === 0 && partnerCount === 0;
  const csrSource = (c: CsrYear) => <SourceLink url={c.source_url} label={shortSource(c.source_name, c.source_url)} />;

  return (
    <div className="profile-tab">
      {nothing && <Card kicker="Giving"><Empty>No giving recorded yet.</Empty></Card>}
      {(indiaMoney.length > 0 || filings.length > 0) && <FunderIndiaMoney money={indiaMoney} filings={filings} />}
      <FunderCountries filings={filings} />
      <FunderProjects projects={projects} counts={projectCounts} />

      {/* Few funders publish programme spend, so the card shows only when there is some. */}
      {spend.length > 0 && (
        <Card kicker="The foundation's own spend, by programme component">
          <SpendTable spend={spend} programs={programs} />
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

      {partnerCount > 0 && (
        <p className="profile-sm muted">
          {partnerCount} {partnerCount === 1 ? "partner" : "partners"} recorded.{" "}
          <a href="?tab=partners" onClick={(e) => {
            if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
            e.preventDefault(); onPartners?.();
          }}>See Partners</a>
        </p>
      )}
    </div>
  );
}
