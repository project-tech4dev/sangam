"use client";

import { useState } from "react";
import { ListMore } from "@/components/ui";
import type { Filing, IndiaMoneyYear, ProjectCounts, ProjectLine } from "@/lib/api";
import { formatInr, formatMoney } from "@/lib/format";
import { Card, count, Empty, PTag, shortSource, SourceLink } from "./shared";

const SYMBOLS: Record<string, string> = { USD: "$", GBP: "£", EUR: "€" };

/* "$302.8M": a filing's totals are context, so a short figure in its own currency. */
export function compact(value: number | null, currency: string): string {
  if (value == null) return "—";
  const sign = SYMBOLS[currency] ?? `${currency} `;
  if (value >= 1e9) return `${sign}${(value / 1e9).toFixed(1)}B`;
  if (value >= 1e6) return `${sign}${(value / 1e6).toFixed(1)}M`;
  if (value >= 1e3) return `${sign}${Math.round(value / 1e3)}K`;
  return `${sign}${Math.round(value)}`;
}

const COLUMNS: { source: IndiaMoneyYear["source"]; label: string }[] = [
  { source: "irs", label: "Grants filed with the IRS" },
  { source: "research", label: "Other grants found by research" },
  { source: "iati", label: "IATI projects, India's part" },
];

/* A year's figure that counts: the filing's grants when there is one, else IATI's projects, else research. */
const PRECEDENCE: IndiaMoneyYear["source"][] = ["irs", "iati", "research"];
const SHORT: Record<IndiaMoneyYear["source"], string> = { irs: "IRS", iati: "IATI", research: "research" };

export function counted(rows: IndiaMoneyYear[], year: string): IndiaMoneyYear | undefined {
  return PRECEDENCE.map((s) => rows.find((r) => r.fiscal_year === year && r.source === s)).find(Boolean);
}

const REGIONS = typeof Intl.DisplayNames === "function" ? new Intl.DisplayNames(["en"], { type: "region" }) : null;

/* "Kenya" for KE; XX is a grant whose filing names no country. */
export function countryName(code: string): string {
  if (code === "XX") return "Country not named";
  try {
    return REGIONS?.of(code) ?? code;
  } catch {
    return code;
  }
}

const money = (row: IndiaMoneyYear | undefined) =>
  row ? `${formatInr(row.amount)} · ${count(row.lines, row.source === "iati" ? "project" : "grant")}` : "—";

/* The filing's year beside the money: what share of all its grants went to India, and where else it gives. */
export function filingLine(f: Filing): string {
  const parts: string[] = [];
  const india = f.grants_to_india ?? 0;
  if (f.total_grants && india > 0) {
    const share = (100 * india) / f.total_grants;
    parts.push(`${compact(india, f.currency)} to India of ${compact(f.total_grants, f.currency)} in total grants `
      + `(${share < 10 ? share.toFixed(1) : Math.round(share)}%)`);
  }
  if (f.countries_count) {
    parts.push(`also gave ${compact(f.grants_other_countries, f.currency)} in ${count(f.countries_count, "other country", "other countries")}`);
  } else if (f.countries_count === 0) {
    parts.push(india > 0 ? "India is its only grant country outside the US" : "lists no grants outside the US");
  }
  return parts.join(" · ");
}

export function FunderIndiaMoney({ money: rows, filings }: { money: IndiaMoneyYear[]; filings: Filing[] }) {
  const years = [...new Set(rows.map((r) => r.fiscal_year))].sort().reverse();
  const columns = COLUMNS.filter((c) => rows.some((r) => r.source === c.source));
  const filingOf = new Map(filings.filter((f) => f.regime === "irs_990pf").map((f) => [f.fiscal_year, f]));
  const latest = filings.find((f) => f.regime === "irs_990pf");
  return (
    <Card
      kicker="Money to India"
      aside={latest ? <SourceLink url={latest.source_url} label={`${latest.source_name}, ${latest.fiscal_year}`} /> : undefined}
    >
      {rows.length === 0 && filings.length === 0 ? <Empty>No money to India recorded yet.</Empty> : (
        <>
          {latest && <p className="profile-sm"><strong>{latest.fiscal_year}:</strong> {filingLine(latest)}</p>}
          <div className="profile-table-wrap">
            <table className="profile-table">
              <thead>
                <tr>
                  <th>Year</th>{columns.map((c) => <th key={c.source}>{c.label}</th>)}
                  {columns.length > 1 && <th>Counted</th>}<th>All grants, every country</th>
                </tr>
              </thead>
              <tbody>
                {years.map((y) => (
                  <tr key={y}>
                    <td>{y}</td>
                    {columns.map((c) => (
                      <td key={c.source} className="profile-num">{money(rows.find((r) => r.fiscal_year === y && r.source === c.source))}</td>
                    ))}
                    {columns.length > 1 && (() => {
                      const row = counted(rows, y);
                      return (
                        <td className="profile-num">
                          {row ? <>{formatInr(row.amount)} <PTag>{SHORT[row.source]}</PTag></> : "—"}
                        </td>
                      );
                    })()}
                    <td className="profile-num muted">{filingOf.get(y) ? compact(filingOf.get(y)!.total_grants, filingOf.get(y)!.currency) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="profile-blank muted profile-sm">
            Rupees at RBI rates for each year; the dollar figures are in each source. Grants only; loans, investments, worldwide totals and research lines that repeat a filed grant are not counted.
            {columns.length > 1 && " Counted takes one source a year, never their sum: the IRS filing, else IATI, else research."}
            {columns.some((c) => c.source === "iati") && " IATI amounts are a project's lifetime total under the year it started, "
              + "only India's part of it, and are not added to the grants: a funder often reports the same money to both."}
          </p>
        </>
      )}
    </Card>
  );
}

const BASIS: Record<string, string> = {
  india_only: "India only", india_share: "India's share", share_unknown: "India's share not stated",
};

export function FunderProjects({ projects, counts }: { projects: ProjectLine[]; counts: ProjectCounts }) {
  if (counts.projects === 0) return null;
  const left = [
    counts.loans ? count(counts.loans, "loan or investment", "loans or investments") : null,
    counts.untyped ? `${count(counts.untyped, "project")} with no finance type` : null,
    counts.share_unknown ? `${count(counts.share_unknown, "multi-country project")} without India's share` : null,
  ].filter(Boolean);
  return (
    <Card kicker={`Projects in India · reported to IATI · ${counts.projects.toLocaleString("en-IN")}`}>
      <p className="profile-sm muted">
        {count(counts.counted, "project")} counted{left.length ? `; not counted: ${left.join(", ")}` : ""}.
        {counts.projects > projects.length && ` The ${projects.length} largest are listed.`}
      </p>
      <div className="profile-table-wrap">
        <table className="profile-table">
          <thead><tr><th>Project</th><th>Started</th><th>India&apos;s part</th><th>Theme</th><th>Source</th></tr></thead>
          <tbody>
            {projects.map((p) => (
              <tr key={p.id}>
                <td>
                  {p.project_name}
                  <div className="profile-row">
                    {p.amount_basis && <PTag>{p.amount_basis === "india_share" && p.india_share
                      ? `India ${Math.round(p.india_share * 100)}%` : BASIS[p.amount_basis] ?? p.amount_basis}</PTag>}
                    {p.flow_type && p.flow_type !== "grant" && <PTag>{p.flow_type === "unknown" ? "no finance type" : p.flow_type}, not counted</PTag>}
                  </div>
                </td>
                <td>{p.fiscal_year}</td>
                <td className="profile-num">{p.amount == null ? "—" : formatMoney(p.amount, p.amount_original, p.currency)}</td>
                <td>{p.theme ?? <span className="muted">—</span>}</td>
                <td><SourceLink url={p.source_url} label={shortSource(p.source_name, p.source_url)} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

const SHOWN = 12;

/* Every country a US foundation's 990-PF names for the year, India among them; US grants are a total only. */
export function FunderCountries({ filings }: { filings: Filing[] }) {
  const [all, setAll] = useState(false);
  const latest = filings.find((f) => f.regime === "irs_990pf" && f.by_country && Object.keys(f.by_country).length > 0);
  if (!latest?.by_country) return null;
  const rows = Object.entries(latest.by_country).sort((a, b) => b[1][1] - a[1][1]);
  const listed = rows.reduce((sum, [, [, amount]]) => sum + amount, 0);
  const shown = all ? rows : rows.slice(0, SHOWN);
  return (
    <Card
      kicker={`Giving by country · ${latest.fiscal_year} · ${count(rows.filter(([c]) => c !== "XX").length, "country", "countries")}`}
      aside={<SourceLink url={latest.source_url} label={`${latest.source_name}, ${latest.fiscal_year}`} />}
    >
      <div className="profile-table-wrap">
        <table className="profile-table">
          <thead><tr><th>Country</th><th>Grants</th><th>Amount</th><th>Share</th></tr></thead>
          <tbody>
            {shown.map(([code, [grants, amount]]) => (
              <tr key={code}>
                <td>{code === "IN" ? <strong>{countryName(code)}</strong> : countryName(code)}</td>
                <td className="profile-num">{grants.toLocaleString("en-IN")}</td>
                <td className="profile-num">{compact(amount, latest.currency)}</td>
                <td className="profile-num muted">{listed ? `${((100 * amount) / listed).toFixed(1)}%` : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!all && rows.length > SHOWN && (
        <ListMore shown={SHOWN} total={rows.length} onMore={() => setAll(true)} page={rows.length - SHOWN} />
      )}
      <p className="profile-blank muted profile-sm">
        Share is of the grants the filing lists by country.
        {latest.by_country.US && " The United States row is only the grants at home this filing lists."}
        {" The Partners list below names each grant outside the US."}
      </p>
    </Card>
  );
}
