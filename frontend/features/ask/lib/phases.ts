import { stepLabel } from "@/lib/stepLabels";
import type { TraceStep, Turn } from "./useSangamChat";

/*
 * The high-level task, derived from the tool sequence.
 *
 * The agent writes no todo list, so the tool sequence is the only plan there is to show.
 *
 * Only phases that actually happened are rendered. A pending phase the agent may never
 * reach would be a guess dressed as a plan.
 */

export type Phase = {
  id: string;
  title: string;
  steps: number;
  note: string;
  state: "done" | "active";
};

/** One phase per run of consecutive steps on the same tool, titled by its label, noted by the last step's detail. */
export function phasesFor(turn: Turn | null): Phase[] {
  if (!turn) return [];
  const runs: { tool: string; title: string; steps: TraceStep[] }[] = [];
  for (const step of turn.steps) {
    const label = stepLabel(step.tool);
    if (!label) continue;
    const open = runs[runs.length - 1];
    if (open && open.tool === step.tool) open.steps.push(step);
    else runs.push({ tool: step.tool, title: label.label, steps: [step] });
  }

  return runs.map((run, i) => {
    const last = run.steps[run.steps.length - 1]!;
    return {
      id: `${run.tool}-${i}`,
      title: run.title,
      steps: run.steps.length,
      note: stepLabel(last.tool, last.args, last.result)?.detail ?? "",
      state: run.steps.some((s) => s.running) ? "active" : "done",
    };
  });
}
