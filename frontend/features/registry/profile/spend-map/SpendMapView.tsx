"use client";

import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";
import { bucket, type Level, type Measure, type Slice } from "./shares";

type Props = {
  slice: Slice; measure: Measure; level: Level; drill: number | null;
  onDrill: (lgd: number | null, name?: string) => void; tip: (lgd: number, level: Level, name: string) => string[]; fitKey: string;
  onFail?: () => void;
};
type Feature = { properties?: Record<string, number> | null; geometry?: { coordinates?: unknown } };

const INDIA: [[number, number], [number, number]] = [[68, 6.5], [97.5, 37.2]];
const TOKENS = ["200", "300", "500", "700", "900"];

function extend(b: [number, number, number, number], c: unknown) {
  if (Array.isArray(c) && typeof c[0] === "number") {
    b[0] = Math.min(b[0], c[0]); b[1] = Math.min(b[1], c[1]);
    b[2] = Math.max(b[2], c[0]); b[3] = Math.max(b[3], c[1]);
  } else if (Array.isArray(c)) c.forEach((x) => extend(b, x));
}

export default function SpendMapView(props: Props) {
  const box = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const bounds = useRef(new Map<number, [number, number, number, number]>());
  const names = useRef(new Map<number, string>());
  const live = useRef(props);
  useEffect(() => { live.current = props; });
  const [ready, setReady] = useState(false);
  const { slice, measure, level, drill, fitKey } = props;

  useEffect(() => {
    const css = getComputedStyle(document.documentElement);
    const color = (n: string) => css.getPropertyValue(n).trim();
    const ramp = TOKENS.map((t) => color(`--color-accent-2-${t}`));
    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container: box.current!, style: { version: 8, sources: {}, layers: [] },
        bounds: INDIA, cooperativeGestures: true, attributionControl: false, dragRotate: false,
      });
    } catch {
      // MapLibre 5 needs WebGL2; without it the card shows the table instead.
      live.current.onFail?.();
      return;
    }
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    mapRef.current = map;
    const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false });
    const fill = {
      "fill-color": ["match", ["feature-state", "b"], 1, ramp[0], 2, ramp[1], 3, ramp[2], 4, ramp[3], 5, ramp[4], color("--color-neutral-300")],
    } as never;
    // The state outlines are read here too, so a drill zooms from them even before the map has drawn the state.
    const states = fetch("/geo/states.geojson").then((r) => r.json() as Promise<{ features: Feature[] }>).catch(() => null);
    let gone = false;
    map.on("load", async () => {
      const data = await states;
      if (gone) return;
      for (const f of data?.features ?? []) {
        const b: [number, number, number, number] = [Infinity, Infinity, -Infinity, -Infinity];
        extend(b, f.geometry?.coordinates);
        if (f.properties?.lgd != null) {
          bounds.current.set(f.properties.lgd, b);
          names.current.set(f.properties.lgd, String((f.properties as Record<string, unknown>).name ?? ""));
        }
      }
      map.addSource("states", { type: "geojson", data: (data ?? "/geo/states.geojson") as never, promoteId: "lgd" });
      map.addSource("districts", { type: "geojson", data: "/geo/districts.geojson", promoteId: "lgd" });
      map.addLayer({ id: "states-fill", type: "fill", source: "states", paint: fill });
      map.addLayer({ id: "districts-fill", type: "fill", source: "districts", paint: fill });
      map.addLayer({ id: "districts-line", type: "line", source: "districts", paint: { "line-color": color("--color-neutral-500"), "line-width": 0.4 } });
      map.addLayer({ id: "states-line", type: "line", source: "states", paint: { "line-color": color("--color-neutral-500"), "line-width": 0.8 } });
      // In district mode the state edges darken so the districts read as grouped.
      map.addLayer({ id: "states-edge", type: "line", source: "states", layout: { visibility: "none" },
        paint: { "line-color": color("--color-neutral-800"), "line-width": 1.2 } });
      setReady(true);
    });
    for (const [layer, lvl] of [["states-fill", "state"], ["districts-fill", "district"]] as const) {
      map.on("click", layer, (e) => {
        const p = (e.features?.[0] as Feature | undefined)?.properties;
        if (!p) return;
        const { drill: d, onDrill } = live.current;
        if (lvl === "state") onDrill(p.lgd, names.current.get(p.lgd));
        else if (d == null) onDrill(p.st, names.current.get(p.st));
      });
      map.on("mousemove", layer, (e) => {
        const p = (e.features?.[0] as Feature | undefined)?.properties;
        if (!p?.lgd) return;
        map.getCanvas().style.cursor = "pointer";
        const el = document.createElement("div");
        for (const line of live.current.tip(p.lgd, lvl, String((p as Record<string, unknown>).name ?? ""))) {
          const row = document.createElement("div");
          row.textContent = line;
          el.appendChild(row);
        }
        popup.setLngLat(e.lngLat).setDOMContent(el).addTo(map);
      });
      map.on("mouseleave", layer, () => { map.getCanvas().style.cursor = ""; popup.remove(); });
    }
    return () => { gone = true; popup.remove(); map.remove(); mapRef.current = null; setReady(false); };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    for (const source of ["states", "districts"]) map.removeFeatureState({ source });
    for (const [id, v] of slice.states) {
      map.setFeatureState({ source: "states", id }, { b: bucket(v.amount, slice.total, measure, "state") });
    }
    for (const [id, v] of slice.districts) {
      map.setFeatureState({ source: "districts", id }, { b: bucket(v.amount, slice.total, measure, "district") });
    }
  }, [ready, slice, measure]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    const districts = drill != null || level === "district";
    map.setLayoutProperty("states-fill", "visibility", districts ? "none" : "visible");
    map.setLayoutProperty("districts-fill", "visibility", districts ? "visible" : "none");
    map.setLayoutProperty("districts-line", "visibility", districts ? "visible" : "none");
    map.setLayoutProperty("states-line", "visibility", districts ? "none" : "visible");
    map.setLayoutProperty("states-edge", "visibility", districts ? "visible" : "none");
    const only = drill != null ? ["==", ["get", "st"], drill] as maplibregl.FilterSpecification : null;
    map.setFilter("districts-fill", only);
    map.setFilter("districts-line", only);
  }, [ready, level, drill]);

  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    map.resize();
    const b = drill != null ? bounds.current.get(drill) : undefined;
    map.fitBounds(b ? [[b[0], b[1]], [b[2], b[3]]] : INDIA, { padding: 12, animate: false });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, fitKey]);

  return <div ref={box} className="spend-map-canvas" role="img" aria-label="Map of the funder's spend by place" />;
}
