import type { SpendMapRow } from "@/lib/api/types";
import { titleCase } from "@/lib/format";
import { money } from "./shares";

type Line = { key: string; label: string; state?: number; sub?: boolean; by: Map<string, number> };

const add = (m: Map<string, number>, year: string, amount: number) => m.set(year, (m.get(year) ?? 0) + amount);

function lines(rows: SpendMapRow[], drill: number | null, polygons: Set<number>): Line[] {
  const states = new Map<number, Line>();
  const districts = new Map<number, Line>();
  const stateOnly = new Map<number, Line>();
  const pan: Line = { key: "pan", label: "PAN India", by: new Map() };
  const none: Line = { key: "none", label: "No place given", by: new Map() };
  for (const r of rows) {
    const amount = Number(r.amount);
    if (r.place === "pan_india") { add(pan.by, r.fiscal_year, amount); continue; }
    // A line whose state has no LGD code draws nothing, so it counts as no place, as in the panel.
    if (r.place === "none" || r.state_lgd == null) { add(none.by, r.fiscal_year, amount); continue; }
    const st = states.get(r.state_lgd) ?? { key: `s${r.state_lgd}`, label: titleCase(r.state), state: r.state_lgd, by: new Map() };
    add(st.by, r.fiscal_year, amount);
    states.set(r.state_lgd, st);
    if (r.state_lgd !== drill) continue;
    if (r.place === "district" && r.district_lgd != null && polygons.has(r.district_lgd)) {
      const d = districts.get(r.district_lgd) ?? { key: `d${r.district_lgd}`, label: titleCase(r.district), sub: true, by: new Map() };
      add(d.by, r.fiscal_year, amount);
      districts.set(r.district_lgd, d);
    } else {
      const o = stateOnly.get(r.state_lgd) ?? { key: `o${r.state_lgd}`, label: "State only, no district", sub: true, by: new Map() };
      add(o.by, r.fiscal_year, amount);
      stateOnly.set(r.state_lgd, o);
    }
  }
  const total = (l: Line) => [...l.by.values()].reduce((a, b) => a + b, 0);
  const byTotal = (a: Line, b: Line) => total(b) - total(a);
  const out: Line[] = [];
  for (const [lgd, st] of [...states].sort((a, b) => byTotal(a[1], b[1]))) {
    out.push(st);
    if (lgd === drill) out.push(...[...districts.values()].sort(byTotal), ...stateOnly.values());
  }
  return [...out, pan, none];
}

/** The map's figures as text: a row per state, a column per year; at India level a state's name drills into it. */
export function SpendTable({ rows, years, polygons, drill = null, onDrill }: {
  rows: SpendMapRow[]; years: string[]; polygons: Set<number>; drill?: number | null; onDrill?: (stateLgd: number) => void;
}) {
  return (
    <div className="profile-table-wrap">
      <table className="profile-table">
        <thead><tr><th>Place</th>{years.map((y) => <th key={y} className="profile-num">{y}</th>)}</tr></thead>
        <tbody>
          {lines(rows, drill, polygons).filter((l) => l.by.size > 0).map((l) => (
            <tr key={l.key} className={l.sub ? "spend-map-sub" : undefined}>
              <td>
                {l.state != null && drill == null && onDrill
                  ? <button type="button" className="spend-map-link" onClick={() => onDrill(l.state!)}>{l.label}</button>
                  : l.label}
              </td>
              {years.map((y) => <td key={y} className="profile-num">{l.by.has(y) ? money(l.by.get(y)!) : "—"}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
