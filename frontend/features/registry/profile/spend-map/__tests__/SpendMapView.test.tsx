import { render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SpendMapRow } from "@/lib/api/types";

type Handler = (e: unknown) => void;
const h = vi.hoisted(() => ({
  opts: null as null | Record<string, unknown>,
  sources: {} as Record<string, Record<string, unknown>>,
  layers: [] as { id: string; paint: Record<string, unknown> }[],
  states: [] as { source: string; id: number; b: number }[],
  handlers: {} as Record<string, Handler>,
  controls: [] as { opts: unknown; at: string }[],
  fits: [] as unknown[],
  noGl: false,
}));

vi.mock("maplibre-gl", () => {
  class Map {
    constructor(o: Record<string, unknown>) {
      if (h.noGl) throw new Error("Failed to initialize WebGL");
      h.opts = o;
    }
    on(ev: string, a: string | Handler, b?: Handler) {
      const fn = (b ?? a) as Handler;
      h.handlers[b ? `${ev}:${a}` : ev] = fn;
      if (ev === "load") queueMicrotask(() => fn({}));
    }
    addSource(id: string, s: Record<string, unknown>) { h.sources[id] = s; }
    addLayer(l: { id: string; paint: Record<string, unknown> }) { h.layers.push(l); }
    setFilter() {}
    setLayoutProperty() {}
    removeFeatureState() {}
    setFeatureState(f: { source: string; id: number }, s: { b: number }) { h.states.push({ source: f.source, id: f.id, b: s.b }); }
    getCanvas() { return { style: {} }; }
    resize() {}
    fitBounds(b: unknown) { h.fits.push(b); }
    addControl(c: { opts: unknown }, at: string) { h.controls.push({ opts: c.opts, at }); }
    remove() {}
  }
  class Popup {
    setLngLat() { return this; }
    setDOMContent() { return this; }
    addTo() { return this; }
    remove() {}
  }
  class NavigationControl { constructor(public opts: unknown) {} }
  return { default: { Map, Popup, NavigationControl } };
});

import SpendMapView from "../SpendMapView";
import { slice } from "../shares";

const row = (o: Partial<SpendMapRow>): SpendMapRow => ({
  fiscal_year: "FY2024-25", place: "district", state_lgd: 1, state: "State A", district_lgd: 11,
  district: "District A1", domain: "Education", theme: "Schools", amount: 100, ...o,
});
const s = slice([row({}), row({ state_lgd: 2, state: "State B", district_lgd: 21, district: "District B1", amount: 300 })],
  ["FY2024-25"], new Set([11, 21]));
const props = { slice: s, measure: "share" as const, level: "state" as const, drill: null, tip: () => ["x"], fitKey: "a" };

const STATES = { type: "FeatureCollection", features: [
  { type: "Feature", properties: { lgd: 2, name: "State B" }, geometry: { type: "Polygon", coordinates: [[[80, 20], [82, 20], [82, 23], [80, 20]]] } },
] };

beforeEach(() => {
  h.opts = null; h.sources = {}; h.layers = []; h.states = []; h.handlers = {}; h.controls = []; h.fits = []; h.noGl = false;
  vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => STATES })));
});
afterEach(() => { vi.unstubAllGlobals(); });

describe("SpendMapView", () => {
  it("shows zoom buttons, without a compass, top right", async () => {
    render(<SpendMapView {...props} onDrill={() => {}} />);
    await vi.waitFor(() => expect(h.controls).toEqual([{ opts: { showCompass: false }, at: "top-right" }]));
  });

  it("fills a no-spend place with neutral-300, draws lines in neutral-500 and the state edge in neutral-800", async () => {
    document.documentElement.style.setProperty("--color-neutral-300", "#112233");
    document.documentElement.style.setProperty("--color-neutral-500", "#445566");
    document.documentElement.style.setProperty("--color-neutral-800", "#778899");
    render(<SpendMapView {...props} onDrill={() => {}} />);
    await vi.waitFor(() => expect(h.layers.length).toBe(5));
    const expr = h.layers[0].paint["fill-color"] as unknown[];
    expect(expr[expr.length - 1]).toBe("#112233");
    const line = (id: string) => h.layers.find((l) => l.id === id)?.paint["line-color"];
    expect([line("states-line"), line("districts-line"), line("states-edge")]).toEqual(["#445566", "#445566", "#778899"]);
  });

  it("adds both sources keyed by lgd, with no basemap and cooperative gestures", async () => {
    render(<SpendMapView {...props} onDrill={() => {}} />);
    await vi.waitFor(() => expect(Object.keys(h.sources)).toEqual(["states", "districts"]));
    expect(h.sources.states.promoteId).toBe("lgd");
    expect(h.sources.districts.promoteId).toBe("lgd");
    expect(h.sources.states.data).toEqual(STATES);
    expect(h.sources.districts.data).toBe("/geo/districts.geojson");
    expect(h.opts?.cooperativeGestures).toBe(true);
    expect(h.opts?.style).toEqual({ version: 8, sources: {}, layers: [] });
  });

  it("sets each state's bucket as feature state", async () => {
    render(<SpendMapView {...props} onDrill={() => {}} />);
    await vi.waitFor(() => expect(h.states.length).toBeGreaterThan(0));
    expect(h.states).toContainEqual({ source: "states", id: 1, b: 5 });
    expect(h.states).toContainEqual({ source: "states", id: 2, b: 5 });
  });

  it("zooms to a drilled state from the boundary file, whatever the map has drawn", async () => {
    render(<SpendMapView {...props} drill={2} onDrill={() => {}} />);
    await vi.waitFor(() => expect(h.fits).toContainEqual([[80, 20], [82, 23]]));
  });

  it("drills into a clicked state", async () => {
    const onDrill = vi.fn();
    render(<SpendMapView {...props} onDrill={onDrill} />);
    await vi.waitFor(() => expect(h.layers.length).toBe(5));
    h.handlers["click:states-fill"]({ features: [{ id: 2, properties: { lgd: 2 } }] });
    expect(onDrill).toHaveBeenCalledWith(2, "State B");
  });

  it("drills into a clicked district's state, named from the state file", async () => {
    const onDrill = vi.fn();
    render(<SpendMapView {...props} level="district" onDrill={onDrill} />);
    await vi.waitFor(() => expect(h.layers.length).toBe(5));
    h.handlers["click:districts-fill"]({ features: [{ properties: { lgd: 21, st: 2 } }] });
    expect(onDrill).toHaveBeenCalledWith(2, "State B");
  });

  it("reports a browser that cannot draw the map instead of crashing", () => {
    h.noGl = true;
    const onFail = vi.fn();
    render(<SpendMapView {...props} onDrill={() => {}} onFail={onFail} />);
    expect(onFail).toHaveBeenCalled();
  });

  it("hands the tip the hovered place's name from its feature", async () => {
    const tip = vi.fn(() => ["x"]);
    render(<SpendMapView {...props} tip={tip} onDrill={() => {}} />);
    await vi.waitFor(() => expect(h.handlers["mousemove:districts-fill"]).toBeDefined());
    h.handlers["mousemove:districts-fill"]({ features: [{ properties: { lgd: 99, name: "District Z", st: 1 } }], lngLat: [0, 0] });
    expect(tip).toHaveBeenCalledWith(99, "district", "District Z");
  });
});
