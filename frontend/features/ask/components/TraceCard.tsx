"use client";

import { useState } from "react";
import { humanizeTool } from "../lib/toolLabels";
import type { TraceStep } from "../lib/useSangamChat";

/** The per-step activity log, folded to one line until opened, so the answer stays the main thing.
 *  The high-level task, the sources and the SQL live in the rail, so nothing here is repeated there. */
export function TraceCard({ steps: visible, streaming }: { steps: TraceStep[]; streaming: boolean }) {
  const [open, setOpen] = useState(false);
  if (visible.length === 0 && !streaming) return null;
  const current = visible.findLast((step) => step.running);

  return (
    <div className="ask-in trace-card">
      <div className="trace-head">
        <span className="trace-title">
          {streaming
            ? `Working…${current ? ` · ${humanizeTool(current.tool).label}` : ""}`
            : `How this answer was made — ${visible.length} step${visible.length === 1 ? "" : "s"}`}
        </span>
        {visible.length > 0 && (
          <button className="btn btn-ghost trace-toggle" onClick={() => setOpen(!open)}>
            {open ? "Hide steps" : "Show steps"}
          </button>
        )}
      </div>
      {open &&
        visible.map((step) => {
          const label = humanizeTool(step.tool);
          return (
            <div key={step.id} className="trace-step">
              <span className={`trace-dot${step.running ? " ask-pulse" : ""}`} data-running={step.running}>
                {step.running ? "" : "✓"}
              </span>
              <div>
                <strong>{label.label}</strong>
                <span className="muted trace-detail">{label.detail(step.args)}</span>
              </div>
            </div>
          );
        })}
    </div>
  );
}
