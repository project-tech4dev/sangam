"use client";

import { Pause, Play } from "lucide-react";
import { useEffect, useState } from "react";
import { shortYear } from "./shares";

const STEP_MS = 900;

/* One fiscal year at a time, stepped or played; "Add up the years" runs from the first year to the chosen one. */
export function Timeline({ years, index, onIndex, cumulative, onCumulative }: {
  years: string[]; index: number; onIndex: (i: number) => void; cumulative: boolean; onCumulative: (on: boolean) => void;
}) {
  const [playing, setPlaying] = useState(false);
  const last = years.length - 1;

  useEffect(() => {
    if (!playing) return;
    const t = setTimeout(() => {
      if (index + 1 >= last) setPlaying(false);
      onIndex(Math.min(index + 1, last));
    }, STEP_MS);
    return () => clearTimeout(t);
  }, [playing, index, last, onIndex]);

  const play = () => {
    if (playing) { setPlaying(false); return; }
    if (index >= last) onIndex(0);
    setPlaying(last > 0);
  };
  const label = cumulative ? `${years[0]} to ${years[index]}` : years[index];
  // Every other year is ticked, and the last always, so a long run stays legible.
  const ticks = years.map((y, i) => (i % 2 === 0 || i === last ? shortYear(y).slice(2) : ""));

  return (
    <div className="spend-map-timeline">
      <button type="button" className="spend-map-play" onClick={play}
        aria-label={playing ? "Pause" : "Play through the years"} title={playing ? "Pause" : "Play through the years"}>
        {playing ? <Pause className="icon icon-sm" /> : <Play className="icon icon-sm" />}
      </button>
      <div className="spend-map-years">
        <input type="range" className="spend-map-range" min={0} max={last} step={1} value={index}
          aria-label="Fiscal year" aria-valuetext={label}
          onChange={(e) => { setPlaying(false); onIndex(Number(e.target.value)); }} />
        <div className="spend-map-ticks" aria-hidden="true">{ticks.map((t, i) => <span key={i}>{t}</span>)}</div>
      </div>
      <label className="spend-map-check">
        <input type="checkbox" checked={cumulative} onChange={(e) => onCumulative(e.target.checked)} /> Add up the years
      </label>
    </div>
  );
}
