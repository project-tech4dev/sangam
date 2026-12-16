"use client";

import { useState, type ReactNode } from "react";
import {
  Bar, BarChart, CartesianGrid, ComposedChart, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import type { CsrYear, DomainSpend, ThemeSpend } from "@/lib/api";
import { inr } from "./shared";

/* The five spend domains in their fixed stack order, then spend no domain was found for. Colours are tokens. */
export const DOMAINS = [
  { code: "education", label: "Education" },
  { code: "livelihoods", label: "Livelihoods" },
  { code: "others", label: "Others" },
  { code: "environment", label: "Environment" },
  { code: "health", label: "Health" },
  { code: "unclassified", label: "Not classified" },
] as const;
const LABEL: Record<string, string> = Object.fromEntries(DOMAINS.map((d) => [d.code, d.label]));
export const SHOWN_YEARS = 5;
const short = (fy: string) => fy.replace("FY20", "FY");
const shortest = (fy: string) => fy.replace("FY20", "");
// Below this plot width a year's label and "not read" no longer fit seven years: show four, labelled "24-25".
const NARROW = 480;
const pct = (share: number) => `${Math.round(share * 100)}%`;
// An axis tick short enough not to wrap, in lakh below a crore; the tooltip and table give the exact figure.
export const axisInr = (max: number) => (v: number) => {
  if (v === 0) return "0";
  if (max < 1e7) return `₹${Math.round(v / 1e5)} L`;
  return max < 1e8 ? `₹${(v / 1e7).toFixed(1)} cr` : `₹${Math.round(v / 1e7).toLocaleString("en-IN")} cr`;
};

/* The obligation as a line across the top of its year's band: drawn as a bar's shape, so it is as wide as the bar. */
function ObligationTick({ x, y, width }: { x?: number; y?: number; width?: number }) {
  if (x == null || y == null || width == null) return <g />;
  return <line className="chart-tick" x1={x - 6} x2={x + width + 6} y1={y} y2={y} />;
}
// A segment large enough to carry its share inside it; smaller ones read from the tooltip and table.
const LABELLED = 0.12;
export const inBar = (v: unknown) => (Number(v) >= LABELLED ? pct(Number(v)) : "");

export type View = "chart" | "table";

/* Chart or table, the same figures either way: the table is also what a screen reader and a print read. */
export function ViewSwitch({ view, onChange, label }: { view: View; onChange: (v: View) => void; label: string }) {
  return (
    <div className="seg" role="tablist" aria-label={label}>
      {(["chart", "table"] as const).map((v) => (
        <button key={v} type="button" role="tab" aria-selected={view === v} className="seg-opt"
          data-active={view === v} onClick={() => onChange(v)}>
          {v === "chart" ? "Chart" : "Table"}
        </button>
      ))}
    </div>
  );
}

export function useView(): [View, (v: View) => void] {
  return useState<View>("chart");
}

function Tip({ children }: { children: ReactNode }) {
  return <div className="chart-tip">{children}</div>;
}

export type CsrRow = { fy: string; spent: number | null; prescribed: number | null; unspent: number | null };

export function CsrTip({ row }: { row: CsrRow }) {
  const gap = row.spent == null || row.prescribed == null ? null : row.spent - row.prescribed;
  return (
    <Tip>
      <b>{row.fy}</b><br />Prescribed {row.prescribed == null ? "not read" : inr(row.prescribed)}
      <br />Spent {row.spent == null ? "not read" : inr(row.spent)}
      {row.unspent ? <><br />Unspent, transferred {inr(row.unspent)}</> : null}
      {gap != null && <><br />{gap >= 0 ? `Met it (+${inr(gap)})` : `Short by ${inr(-gap)}`}</>}
    </Tip>
  );
}

/* CSR by year: a bar for what was spent, a tick for what the law asked; a year with no spend read says so. */
export function CsrChart({ years }: { years: CsrYear[] }) {
  const [narrow, setNarrow] = useState(false);
  const data = [...years].sort((a, b) => a.fiscal_year.localeCompare(b.fiscal_year)).slice(narrow ? -4 : -7).map((c) => ({
    fy: c.fiscal_year, spent: c.total_spent, prescribed: c.prescribed_csr, unspent: c.unspent_transferred,
  }));
  const max = Math.max(0, ...data.flatMap((d) => [d.spent ?? 0, d.prescribed ?? 0]));
  return (
    <div className="chart">
      <div className="chart-legend">
        <span><i className="chart-swatch chart-swatch-spent" />Spent</span>
        <span><i className="chart-swatch chart-swatch-tick" />Prescribed (the obligation)</span>
      </div>
      <div className="chart-plot" role="img" aria-label="CSR prescribed and spent by fiscal year">
        <ResponsiveContainer width="100%" height={260} onResize={(w) => setNarrow(w < NARROW)}>
          <ComposedChart data={data} margin={{ top: 12, right: 8, bottom: 8, left: 8 }}>
            <CartesianGrid vertical={false} className="chart-grid" />
            <XAxis dataKey="fy" tickLine={false} axisLine={false} interval={0}
              tick={({ x, y, payload }) => {
                const row = data.find((d) => d.fy === payload.value);
                return (
                  <g transform={`translate(${x},${y})`}>
                    <text className="chart-axis" textAnchor="middle" dy={12}>{(narrow ? shortest : short)(payload.value)}</text>
                    {row?.spent == null && <text className="chart-axis chart-axis-note" textAnchor="middle" dy={27}>not read</text>}
                  </g>
                );
              }} height={34} />
            {/* A second, hidden axis over the same years, so the obligation's band sits exactly on the spend bar's. */}
            <XAxis xAxisId="obligation" dataKey="fy" hide />
            <YAxis tickLine={false} axisLine={false} width={64} className="chart-axis"
              tickFormatter={axisInr(max)} />
            <Tooltip cursor={{ className: "chart-cursor" }} content={({ active, payload }) => {
              const row = active && payload?.[0]?.payload;
              return row ? <CsrTip row={row} /> : null;
            }} />
            <Bar dataKey="spent" className="chart-fill-spent" radius={[4, 4, 0, 0]} maxBarSize={56} isAnimationActive={false} />
            <Bar xAxisId="obligation" dataKey="prescribed" maxBarSize={56} isAnimationActive={false} shape={ObligationTick} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function CsrTable({ years, source }: { years: CsrYear[]; source: (c: CsrYear) => ReactNode }) {
  return (
    <div className="profile-table-wrap">
      <table className="profile-table">
        <thead><tr><th>Year</th><th>Prescribed</th><th>Spent</th><th>Unspent, transferred</th><th>Source</th></tr></thead>
        <tbody>
          {years.map((c) => (
            <tr key={c.fiscal_year}>
              <td>{c.fiscal_year}</td>
              <td className="profile-num">{c.prescribed_csr == null ? "not read" : inr(c.prescribed_csr)}</td>
              <td className="profile-num">{c.total_spent == null ? "not read" : inr(c.total_spent)}</td>
              <td className="profile-num">{inr(c.unspent_transferred)}</td>
              <td>{source(c)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export type ShareYear = { fy: string; total: number; amount: Record<string, number>; share: Record<string, number> };

/* Each of the latest years' spend lines split by domain, as amounts and as shares of that year's lines. */
export function domainShares(rows: DomainSpend[], years = SHOWN_YEARS): ShareYear[] {
  const by = new Map<string, Record<string, number>>();
  for (const r of rows) {
    const code = r.domain && r.domain in LABEL ? r.domain : "unclassified";
    const year = by.get(r.fiscal_year) ?? {};
    year[code] = (year[code] ?? 0) + Number(r.amount);
    by.set(r.fiscal_year, year);
  }
  return [...by.keys()].sort().slice(-years).map((fy) => {
    const amount = by.get(fy)!;
    const total = Object.values(amount).reduce((a, b) => a + b, 0);
    const share = Object.fromEntries(DOMAINS.map((d) => [d.code, total ? (amount[d.code] ?? 0) / total : 0]));
    return { fy, total, amount, share };
  });
}

function DomainLegend() {
  return (
    <div className="chart-legend">
      {DOMAINS.map((d) => <span key={d.code}><i className="chart-swatch" data-domain={d.code} />{d.label}</span>)}
    </div>
  );
}

export function DomainTip({ year }: { year: ShareYear }) {
  return (
    <Tip>
      <b>{year.fy}</b> · spend lines {inr(year.total)}
      {DOMAINS.filter((d) => year.share[d.code] > 0).map((d) => (
        <div key={d.code}>{d.label}: {pct(year.share[d.code])} · {inr(year.amount[d.code] ?? 0)}</div>
      ))}
    </Tip>
  );
}

/* Where the money went: each year a full bar, split by the share each domain took of its spend lines. */
export function DomainShareChart({ years }: { years: ShareYear[] }) {
  const [narrow, setNarrow] = useState(false);
  const data = years.map((y) => ({ fy: y.fy, ...y.share }));
  const present = DOMAINS.filter((d) => years.some((y) => y.share[d.code] > 0));
  return (
    <div className="chart">
      <DomainLegend />
      <div className="chart-plot" role="img" aria-label="Share of CSR spend by domain and fiscal year">
        <ResponsiveContainer width="100%" height={280} onResize={(w) => setNarrow(w < NARROW)}>
          <BarChart data={data} margin={{ top: 12, right: 8, bottom: 8, left: 8 }}>
            <defs>
              <pattern id="chart-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                <rect className="chart-hatch-bg" width="6" height="6" />
                <line className="chart-hatch-line" x1="0" y1="0" x2="0" y2="6" />
              </pattern>
            </defs>
            <CartesianGrid vertical={false} className="chart-grid" />
            <XAxis dataKey="fy" tickLine={false} axisLine={false} className="chart-axis" interval={0}
              tickFormatter={narrow ? shortest : short} />
            <YAxis tickLine={false} axisLine={false} width={44} className="chart-axis" domain={[0, 1]}
              ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={pct} />
            <Tooltip cursor={{ className: "chart-cursor" }} content={({ active, payload }) => {
              const fy = active && payload?.[0]?.payload?.fy;
              const year = fy && years.find((y) => y.fy === fy);
              return year ? <DomainTip year={year} /> : null;
            }} />
            {present.map((d, i) => (
              <Bar key={d.code} dataKey={d.code} stackId="share" className={`chart-fill chart-fill-${d.code}`}
                radius={i === present.length - 1 ? [4, 4, 0, 0] : 0} maxBarSize={64} isAnimationActive={false}>
                {d.code !== "unclassified" && (
                  <LabelList dataKey={d.code} position="center" className="chart-inbar"
                    formatter={inBar} />
                )}
              </Bar>
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function DomainTable({ years }: { years: ShareYear[] }) {
  return (
    <div className="profile-table-wrap">
      <table className="profile-table">
        <thead><tr><th>Domain</th>{years.map((y) => <th key={y.fy} className="profile-num">{y.fy}</th>)}</tr></thead>
        <tbody>
          {DOMAINS.filter((d) => years.some((y) => y.share[d.code] > 0)).map((d) => (
            <tr key={d.code}>
              <td>{d.label}</td>
              {years.map((y) => (
                <td key={y.fy} className="profile-num" title={inr(y.amount[d.code] ?? 0)}>
                  {y.share[d.code] > 0 ? pct(y.share[d.code]) : "—"}
                </td>
              ))}
            </tr>
          ))}
          <tr className="muted">
            <td>Spend lines</td>
            {years.map((y) => <td key={y.fy} className="profile-num">{inr(y.total)}</td>)}
          </tr>
        </tbody>
      </table>
    </div>
  );
}

/* The top themes over the latest years, each as a share of all spend lines in those years. */
export function ThemeList({ themes }: { themes: ThemeSpend[] }) {
  if (themes.length === 0) return null;
  const top = Math.max(...themes.map((t) => Number(t.amount)));
  return (
    <div className="chart-themes">
      <div className="profile-kicker">Top themes · latest {themes[0].of_years} years</div>
      {themes.map((t) => {
        const code = t.domain && t.domain in LABEL ? t.domain : "unclassified";
        return (
          <div key={`${t.theme}-${t.domain}`} className="chart-theme-row">
            <div>{t.theme}<span className="chart-theme-domain">{LABEL[code]}</span></div>
            <div className="chart-theme-track">
              <div className="chart-theme-bar" data-domain={code} style={{ width: `${(100 * Number(t.amount)) / top}%` }} />
            </div>
            <div className="profile-num">{pct(Number(t.amount) / Number(t.of_amount))}
              <span className="chart-theme-domain">{inr(Number(t.amount))}</span></div>
            <div className="chart-theme-years">{t.years} of {t.of_years} yrs</div>
          </div>
        );
      })}
    </div>
  );
}
