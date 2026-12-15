import type { TraceStep } from "@/lib/useAgentChat";
import { stepLabel, stepNote } from "@/lib/stepLabels";

const ON_THE_BOARD = ["task", "read_page", "fetch_document", "read_document_pages"];

export type Failure = {
  id: string;
  label: string;
  detail: string;
  note: string;
  /** How many identical lines this one stands for. */
  count: number;
};

/**
 * A turn's refusals and failures, as lines worth reading.
 *
 * Grouped, because a model guessing five RFP URLs at one site produces five
 * identical 404s, and that is one fact rather than five lines. Subagents and
 * pages are excluded: the Working board shows both.
 */
export function failuresOf(steps: TraceStep[]): Failure[] {
  const grouped = new Map<string, Failure>();
  for (const step of steps) {
    if (ON_THE_BOARD.includes(step.tool)) continue;
    const note = stepNote(step.result);
    if (note === null) continue;
    const { label, detail } = stepLabel(step.tool, step.args) ?? { label: "Working", detail: "" };
    const key = `${label}|${detail}|${note}`;
    const seen = grouped.get(key);
    if (seen) seen.count += 1;
    else grouped.set(key, { id: step.id, label, detail, note, count: 1 });
  }
  return [...grouped.values()];
}
