import { describe, expect, it } from "vitest";
import { phasesFor } from "@/features/ask/lib/phases";
import type { TraceStep, Turn } from "@/features/ask/lib/useSangamChat";

let n = 0;
const step = (tool: string, args: unknown = {}, running = false): TraceStep => ({
  id: `s${n++}`, tool, args, result: running ? null : "", running,
});
const turn = (steps: TraceStep[]): Turn => ({ id: "t", question: "q", steps, answer: "", streaming: false });

describe("phasesFor", () => {
  it("is empty without a turn", () => {
    expect(phasesFor(null)).toEqual([]);
  });

  it("groups consecutive steps on one tool under its label, noted by the last step", () => {
    const phases = phasesFor(turn([
      step("db_list_tables"),
      step("ls"),
      step("read_file", { file_path: "/skills/x/SKILL.md" }),
      step("db_query", { purpose: "first" }),
      step("db_query", { purpose: "first" }),
      step("db_query", { purpose: "Count organisations in Assam" }, true),
    ]));
    expect(phases.map((p) => [p.id, p.title, p.steps, p.note, p.state])).toEqual([
      ["db_list_tables-0", "Checking what Sangam holds", 1, "", "done"],
      ["read_file-1", "Looking up how to do this", 1, "", "done"],
      ["db_query-2", "Looking it up in Sangam's records", 3, "Count organisations in Assam", "active"],
    ]);
  });

  it("tolerates args that are still a partial JSON string", () => {
    const [phase] = phasesFor(turn([step("search_graph", '{"query": "Ass', true)]));
    expect(phase).toMatchObject({ title: "Searching how organisations connect", note: "", state: "active" });
  });

  it("notes the search and the page's site, never a table name", () => {
    const phases = phasesFor(turn([
      step("search_graph", { query: "Example" }),
      step("web_fetch", { url: "https://www.example.org/a" }),
      step("db_describe_table", { tables: "orgs" }),
    ]));
    expect(phases.map((p) => p.note)).toEqual(["Example", "example.org", ""]);
  });
});
