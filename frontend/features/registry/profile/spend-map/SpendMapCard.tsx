"use client";

import dynamic from "next/dynamic";
import { Maximize2, Minimize2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { FilterRow } from "@/components/ui/ListPage";
import type { SpendMapRow } from "@/lib/api/types";
import { authHeaders } from "@/lib/api/auth-headers";
import { DOMAINS, useView, ViewSwitch } from "../GivingCharts";
import { titleCase } from "@/lib/format";
import { Card, Empty } from "../shared";
import { SpendPanel } from "./SpendPanel";
import { SpendTable } from "./SpendTable";
import {
  AMOUNT_STEPS, fiscalYears, filterRows, SHARE_STEPS, shortYear, slice, stepLabel, tipLines, yearsFunded, type Level, type Measure,
} from "./shares";
import { Timeline } from "./Timeline";

const SpendMapView = dynamic(() => import("./SpendMapView"), { ssr: false });
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8010";
const KICKER = "Where the money was spent";
const CREDIT = "Credit: Local Government Directory (LGD) and NIC Bharatmaps, via Bharat Atlas (bharatlas.com).";
const DOMAIN_LABEL: Record<string, string> = Object.fromEntries(DOMAINS.map((d) => [d.code, d.label]));

type Loaded = { status: "loading" } | { status: "error" } | { status: "ready"; rows: SpendMapRow[]; polygons: Set<number> };

/* The spend rows, and the districts that have a polygon; a district without one counts on its state. */
function useSpendMap(slug: string): Loaded {
  const [state, setState] = useState<Loaded>({ status: "loading" });
  useEffect(() => {
    let live = true;
    const ok = (res: Response) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status))));
    const rows = authHeaders()
      .then((headers) => fetch(`${API}/api/funders/${encodeURIComponent(slug)}/spend-map`, { headers }))
      .then(ok) as Promise<SpendMapRow[]>;
    const geo = fetch("/geo/districts.geojson").then(ok) as Promise<{ features: { properties: { lgd: number } }[] }>;
    Promise.all([rows, geo]).then(
      ([r, g]) => live && setState({
        status: "ready", rows: r, polygons: new Set(g.features.map((f) => f.properties.lgd).filter((lgd) => lgd !== 0)),
      }),
      () => live && setState({ status: "error" }),
    );
    return () => { live = false; };
  }, [slug]);
  return state;
}

function Toggle<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: [T, string][]; onChange: (v: T) => void;
}) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map(([v, text]) => (
        <button key={v} type="button" className="seg-opt" aria-pressed={value === v} data-active={value === v}
          onClick={() => onChange(v)}>{text}</button>
      ))}
    </div>
  );
}

/* Amount steps are rounded to whole lakh or crore: they only name a colour, and every other figure keeps its decimal. */
function Legend({ measure, level, cumulative }: { measure: Measure; level: Level; cumulative: boolean }) {
  const steps = (measure === "share" ? SHARE_STEPS : AMOUNT_STEPS)[level];
  const step = (t: number) => (measure === "share" ? `${+(t * 100).toFixed(1)}%` : stepLabel(t));
  const labels = ["> 0", ...steps.map(step)];
  const what = measure === "share" ? `share of the funder's ${cumulative ? "spend in these years" : "spend that year"}, ` : "₹ ";
  return (
    <div className="spend-map-legend">
      <span><i className="spend-map-swatch spend-map-swatch-0" />None recorded</span>
      <span className="spend-map-scale">
        <span className="spend-map-ramp">{labels.map((t, i) => <i key={t} className={`spend-map-swatch-${i + 1}`} />)}</span>
        <span className="spend-map-ramp-labels">{labels.map((t) => <span key={t}>{t}</span>)}</span>
      </span>
      <span>{what}per {level} · same steps for every funder</span>
    </div>
  );
}

export function SpendMapCard({ slug }: { slug: string }) {
  const data = useSpendMap(slug);
  const box = useRef<HTMLDivElement>(null);
  const [view, setView] = useView();
  const [domain, setDomain] = useState("");
  const [theme, setTheme] = useState("");
  const [measure, setMeasure] = useState<Measure>("share");
  const [level, setLevel] = useState<Level>("state");
  const [drill, setDrill] = useState<number | null>(null);
  const [drillLabel, setDrillLabel] = useState<string | undefined>();
  const [year, setYear] = useState<number | null>(null);
  const [cumulative, setCumulative] = useState(false);
  const [full, setFull] = useState(false);
  const [fits, setFits] = useState(0);

  const all = useMemo(() => (data.status === "ready" ? data.rows : []), [data]);
  const polygons = data.status === "ready" ? data.polygons : null;
  const years = useMemo(() => fiscalYears(all), [all]);
  const domains = [...new Set(all.map((r) => r.domain).filter((d): d is string => d != null))]
    .sort((a, b) => (DOMAIN_LABEL[a] ?? a).localeCompare(DOMAIN_LABEL[b] ?? b));
  const themes = [...new Set(filterRows(all, { domain: domain || null, theme: null }).map((r) => r.theme)
    .filter((t): t is string => t != null))].sort();
  const pickedTheme = themes.includes(theme) ? theme : "";
  const rows = useMemo(() => filterRows(all, { domain: domain || null, theme: pickedTheme || null }), [all, domain, pickedTheme]);
  const index = Math.min(year ?? years.length - 1, years.length - 1);
  const span = useMemo(() => years.slice(cumulative ? 0 : index, index + 1), [years, index, cumulative]);
  const spanLabel = cumulative ? `${years[0]} to ${years[index]}` : years[index];
  const when = cumulative ? `${shortYear(years[0])} to ${shortYear(years[index])}` : years[index];
  const filter = pickedTheme || (domain && (DOMAIN_LABEL[domain] ?? domain));
  // Named from every row, so a state with nothing in the chosen year still has a name.
  // The map's name covers a state with no rows at all.
  const drillName = drill == null ? null
    : titleCase(all.find((r) => r.state_lgd === drill)?.state ?? null) || titleCase(drillLabel ?? null) || null;
  const drillFromMap = (lgd: number | null, name?: string) => { setDrill(lgd); setDrillLabel(name); };
  const cut = useMemo(() => (polygons ? slice(rows, span, polygons) : null), [rows, span, polygons]);

  // The window resizes after the Fullscreen API answers, so the map refits then; leaving it by Esc clears .full.
  useEffect(() => {
    const change = () => {
      if (!document.fullscreenElement) setFull(false);
      setFits((n) => n + 1);
    };
    document.addEventListener("fullscreenchange", change);
    return () => document.removeEventListener("fullscreenchange", change);
  }, []);

  useEffect(() => {
    if (!full) return;
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !document.fullscreenElement) { setFull(false); setFits((n) => n + 1); }
    };
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [full]);

  const toggleFull = () => {
    const on = !full;
    if (document.fullscreenEnabled && box.current) {
      if (on) box.current.requestFullscreen().catch(() => {});
      else if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    }
    setFull(on);
    setFits((n) => n + 1);
  };

  const tip = (lgd: number, lvl: Level, name: string) => {
    if (!cut) return [];
    const place = lvl === "state" ? cut.states.get(lgd) : cut.districts.get(lgd);
    if (!place) return [name, `None recorded in ${spanLabel}`];
    const scope = cumulative ? rows.filter((r) => span.includes(r.fiscal_year)) : rows;
    return tipLines({
      name: place.name || name, value: place.amount, slice: cut, span: spanLabel, level: lvl,
      funded: yearsFunded(scope, lgd, lvl), of: cumulative ? span.length : years.length,
    });
  };

  const crumb = drill != null && (
    <div className="spend-map-crumb">
      <button type="button" aria-label="Back to India" onClick={() => setDrill(null)}>India</button>
      <span aria-hidden="true">›</span><span>{drillName}</span>
    </div>
  );

  const fullLabel = full ? "Exit full screen (Esc)" : "Full screen";
  const aside = (
    <div className="spend-map-tools">
      {data.status === "ready" && <ViewSwitch view={view} onChange={setView} label={KICKER} />}
      <button type="button" className="spend-map-full" onClick={toggleFull} aria-pressed={full}
        aria-label={fullLabel} title={fullLabel}>
        {full ? <Minimize2 className="icon icon-sm" /> : <Maximize2 className="icon icon-sm" />}
      </button>
    </div>
  );

  return (
    <div ref={box} className={full ? "spend-map-card full" : "spend-map-card"}>
      <Card kicker={KICKER} aside={aside}>
        {data.status === "loading" && <Empty>Loading the map…</Empty>}
        {data.status === "error" && <Empty>The map could not load.</Empty>}
        {data.status === "ready" && cut && polygons && (
          <>
            <p className="spend-map-lede profile-sm muted">The funder&rsquo;s CSR spend by the state and district each project names, year by
              year. A project that names only a state is counted on the state; one that says &ldquo;PAN India&rdquo; or names
              no place is counted beside the map.</p>
            <div className="spend-map-controls">
              <FilterRow filters={[
                { key: "domain", label: "Domain", value: domain, defaultValue: "", onChange: setDomain,
                  options: [["", "All domains"], ...domains.map((d): [string, string] => [d, DOMAIN_LABEL[d] ?? d])] },
                { key: "theme", label: "Theme", value: pickedTheme, defaultValue: "", onChange: setTheme,
                  options: [["", "All themes"], ...themes.map((t): [string, string] => [t, t])] },
              ]} />
              {view === "chart" && (
                <>
                  <Toggle label="Level" value={level} onChange={setLevel}
                    options={[["state", "States"], ["district", "Districts across India"]]} />
                  <Toggle label="Shade by" value={measure} onChange={setMeasure}
                    options={[["share", "Share"], ["amount", "Amount"]]} />
                </>
              )}
            </div>
            {view === "chart" ? (
              <>
                <div className="spend-map-stage">
                  <div className="spend-map-box">
                    {crumb}
                    <div className="spend-map-badge" aria-hidden="true">{cumulative ? `to ${shortYear(years[index])}` : shortYear(years[index])}</div>
                    <SpendMapView slice={cut} measure={measure} level={level} drill={drill} onDrill={drillFromMap} tip={tip}
                      onFail={() => setView("table")}
                      fitKey={`${level}|${drill ?? "india"}|${fits}`} />
                  </div>
                  <SpendPanel slice={cut} drill={drill} drillName={drillName} level={level} cumulative={cumulative}
                    when={filter ? `${when} · ${filter}` : when} onPick={setDrill} />
                </div>
                <Timeline years={years} index={index} onIndex={setYear} cumulative={cumulative} onCumulative={setCumulative} />
                <Legend measure={measure} level={drill != null ? "district" : level} cumulative={cumulative} />
                <div className="sr-only"><SpendTable rows={rows} years={years} drill={drill} polygons={polygons} onDrill={setDrill} /></div>
              </>
            ) : (
              <>
                {crumb}
                <SpendTable rows={rows} years={years} drill={drill} polygons={polygons} onDrill={setDrill} />
              </>
            )}
            <p className="spend-map-credit profile-sm muted">Boundaries. {CREDIT} Districts CC BY 4.0; states CC0 1.0.</p>
          </>
        )}
      </Card>
    </div>
  );
}
