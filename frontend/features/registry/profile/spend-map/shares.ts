import type { SpendMapRow } from "@/lib/api/types";
import { titleCase } from "@/lib/format";

export type Level = "state" | "district";
export type Measure = "share" | "amount";

export const SHARE_STEPS: Record<Level, number[]> = {
  state: [0.02, 0.05, 0.1, 0.25],
  district: [0.005, 0.01, 0.025, 0.05],
};
export const AMOUNT_STEPS: Record<Level, number[]> = {
  state: [1e6, 1e7, 5e7, 2.5e8],
  district: [1e5, 1e6, 1e7, 5e7],
};

export type Slice = {
  total: number; pan: number; none: number; stateOnly: number; inDistricts: number;
  states: Map<number, { name: string; amount: number; stateOnly: number }>;
  districts: Map<number, { name: string; state: number; amount: number }>;
};

export function filterRows(rows: SpendMapRow[], f: { domain: string | null; theme: string | null }): SpendMapRow[] {
  return rows.filter((r) => (f.domain == null || r.domain === f.domain) && (f.theme == null || r.theme === f.theme));
}

/** Every year from the first to the last, so a year with nothing recorded still shows, empty. */
export function fiscalYears(rows: SpendMapRow[]): string[] {
  const starts = rows.map((r) => Number(r.fiscal_year.slice(2, 6)));
  if (starts.length === 0) return [];
  const years: string[] = [];
  for (let y = Math.min(...starts); y <= Math.max(...starts); y++) years.push(`FY${y}-${String(y + 1).slice(-2)}`);
  return years;
}

/** Amounts to one decimal; only the legend's steps are rounded further. */
export function money(v: number): string {
  const one = (n: number) => n.toLocaleString("en-IN", { maximumFractionDigits: 1 });
  if (v >= 1e7) return `₹${one(v / 1e7)} crore`;
  if (v >= 1e5) return `₹${one(v / 1e5)} lakh`;
  return `₹${Math.round(v).toLocaleString("en-IN")}`;
}

/** Adds up the chosen years; a district without a polygon counts as its state's own spend. */
export function slice(rows: SpendMapRow[], years: string[], polygons: Set<number>): Slice {
  const s: Slice = { total: 0, pan: 0, none: 0, stateOnly: 0, inDistricts: 0, states: new Map(), districts: new Map() };
  for (const r of rows) {
    if (!years.includes(r.fiscal_year)) continue;
    const amount = Number(r.amount);
    s.total += amount;
    if (r.place === "pan_india") { s.pan += amount; continue; }
    if (r.place === "none" || r.state_lgd == null) { s.none += amount; continue; }
    const inPolygon = r.place === "district" && r.district_lgd != null && polygons.has(r.district_lgd);
    if (inPolygon) s.inDistricts += amount; else s.stateOnly += amount;
    const st = s.states.get(r.state_lgd) ?? { name: titleCase(r.state), amount: 0, stateOnly: 0 };
    st.amount += amount;
    if (!inPolygon) st.stateOnly += amount;
    s.states.set(r.state_lgd, st);
    if (inPolygon) {
      const d = s.districts.get(r.district_lgd!) ?? { name: titleCase(r.district), state: r.state_lgd, amount: 0 };
      d.amount += amount;
      s.districts.set(r.district_lgd!, d);
    }
  }
  return s;
}

/** "FY2024-25" as "FY24-25". */
export const shortYear = (y: string): string => `FY${y.slice(4, 6)}-${y.slice(-2)}`;

/** A legend step in whole lakh or crore: rounded, since it only names a colour. */
export const stepLabel = (n: number): string => (n >= 1e7 ? `${Math.round(n / 1e7)} cr` : `${Math.round(n / 1e5)} L`);

export function bucket(value: number, total: number, measure: Measure, level: Level): 0 | 1 | 2 | 3 | 4 | 5 {
  if (value === 0) return 0;
  if (measure === "share" && total === 0) return 0;
  const x = measure === "share" ? value / total : value;
  const steps = (measure === "share" ? SHARE_STEPS : AMOUNT_STEPS)[level];
  return (1 + steps.filter((t) => t <= x).length) as 1 | 2 | 3 | 4 | 5;
}

export function pct(v: number, total: number): string {
  if (total === 0 || v <= 0) return "0%";
  const p = (v / total) * 100;
  if (p >= 10) return `${Math.round(p)}%`;
  if (p >= 1) return `${p.toFixed(1)}%`;
  return "<1%";
}

/** Distinct years in which a state or district received spend. */
export function yearsFunded(rows: SpendMapRow[], lgd: number, level: Level): number {
  const key = level === "state" ? "state_lgd" : "district_lgd";
  return new Set(rows.filter((r) => r[key] === lgd && Number(r.amount) > 0).map((r) => r.fiscal_year)).size;
}

export function tipLines(o: {
  name: string; value: number; slice: Slice; span: string; funded: number; of: number; level: Level;
}): string[] {
  return [
    o.name,
    `${money(o.value)} · ${pct(o.value, o.slice.total)} of the funder's spend in ${o.span}`,
    `Funded in ${o.funded} of ${o.of} years${o.level === "state" ? " · click for districts" : ""}`,
  ];
}
