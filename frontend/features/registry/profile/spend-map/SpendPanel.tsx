import { money, pct, type Level, type Slice } from "./shares";

const TOP = 6;
type Part = { label: string; amount: number; tone: string };

function Amount({ v, total }: { v: number; total: number }) {
  return <span>{money(v)} <span className="muted">· {pct(v, total)}</span></span>;
}

/* A bar of the parts, then each group and its parts; the order is fixed so rows don't jump as the years play. */
function Split({ groups, total }: { groups: [string, Part[]][]; total: number }) {
  return (
    <div className="spend-map-split">
      <div className="spend-map-split-bar">
        {groups.flatMap(([, parts]) => parts).map((p) => (
          <span key={p.label} className={`spend-map-tone-${p.tone}`} style={{ width: `${(100 * p.amount) / (total || 1)}%` }} />
        ))}
      </div>
      {groups.map(([group, parts]) => (
        <div key={group || "parts"} className="spend-map-group">
          {group && (
            <div className="spend-map-row spend-map-row-group">
              <span>{group}</span><Amount v={parts.reduce((t, p) => t + p.amount, 0)} total={total} />
            </div>
          )}
          {parts.map((p) => (
            <div key={p.label} className={group ? "spend-map-row spend-map-row-sub" : "spend-map-row"}>
              <span><i className={`spend-map-dot spend-map-tone-${p.tone}`} />{p.label}</span><Amount v={p.amount} total={total} />
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

/** Beside the map: the total and how it splits, then the biggest places; a drilled state shows its own. */
export function SpendPanel({ slice, drill, drillName, level, when, cumulative, onPick }: {
  slice: Slice; drill: number | null; drillName: string | null; level: Level; when: string; cumulative: boolean;
  onPick: (stateLgd: number) => void;
}) {
  const { total } = slice;
  const districts = drill != null || level === "district";
  const state = drill == null ? undefined : slice.states.get(drill);
  const name = drillName ?? state?.name ?? "";
  const top = (districts
    ? [...slice.districts].filter(([, d]) => drill == null || d.state === drill).map(([lgd, d]) => ({
        lgd, name: d.name, of: drill == null ? slice.states.get(d.state)?.name : undefined, state: d.state, amount: d.amount,
      }))
    : [...slice.states].map(([lgd, s]) => ({ lgd, name: s.name, of: undefined, state: lgd, amount: s.amount })))
    .sort((a, b) => b.amount - a.amount).slice(0, TOP);
  const max = top[0]?.amount || 1;
  const here = state?.amount ?? 0;

  return (
    <aside className="spend-map-panel" aria-live="polite">
      <div className="spend-map-stat">
        <span className="muted">{when}</span>
        <span className="spend-map-big">{money(drill == null ? total : here)}</span>
        <span className="muted">{drill == null ? `CSR spend in ${cumulative ? "these years" : "the year"}` : `spent in ${name}`}</span>
      </div>
      {drill == null ? (
        <Split total={total} groups={[
          ["On the map", [
            { label: "down to a district", amount: slice.inDistricts, tone: "district" },
            { label: "state only, no district", amount: slice.stateOnly, tone: "state" }]],
          ["Not on the map", [
            { label: "PAN India", amount: slice.pan, tone: "pan" },
            { label: "no place given", amount: slice.none, tone: "none" }]],
        ]} />
      ) : (
        <div className="spend-map-split">
          {here > 0 ? (
            <Split total={here} groups={[["", [
              { label: "down to a district", amount: here - (state?.stateOnly ?? 0), tone: "district" },
              { label: "state only, no district", amount: state?.stateOnly ?? 0, tone: "state" }]]]} />
          ) : <p className="muted spend-map-quiet">Nothing recorded in {name} for this year and filter.</p>}
          <p className="spend-map-note">
            {pct(here, total)} of {cumulative ? "the spend in these years" : "the year's spend"} went to {name}. Across India, <b>{pct(slice.pan + slice.none, total)}</b>{" "}
            ({money(slice.pan + slice.none)}) has no state at all.
          </p>
        </div>
      )}
      <div className="spend-map-top">
        <h3 className="profile-kicker">{districts ? `Top districts${drill == null ? " in India" : ""}` : "Top states"}</h3>
        {top.length === 0 && <span className="muted spend-map-quiet">Nothing recorded for this year and filter.</span>}
        {top.map((p) => (
          <button key={p.lgd} type="button" onClick={() => onPick(p.state)}>
            <span className="spend-map-row">
              <span>{p.name}{p.of && <span className="muted">, {p.of}</span>}</span><Amount v={p.amount} total={total} />
            </span>
            <span className="spend-map-bar" style={{ width: `${Math.max(4, (100 * p.amount) / max)}%` }} />
          </button>
        ))}
      </div>
    </aside>
  );
}
