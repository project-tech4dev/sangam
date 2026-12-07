type ToolLabel = { label: string; detail: (args: any) => string };

const TOOL_LABELS: Record<string, ToolLabel> = {
  search_graph: { label: "Querying the knowledge graph", detail: (a) => `search_graph · “${a?.query ?? ""}”` },
  fetch_url: { label: "Fetching a web page", detail: (a) => a?.url ?? "" },
  db_list_tables: { label: "Checking what data exists", detail: () => "db_list_tables" },
  db_describe_table: {
    label: "Reading the table structure",
    detail: (a) => `db_describe_table · ${a?.tables ?? ""}`,
  },
  db_profile_column: {
    label: "Checking how values are stored",
    detail: (a) => `db_profile_column · ${[a?.table, a?.column].filter(Boolean).join(".")}`,
  },
  // `purpose` reads better than raw SQL in a one-line label. The rail shows the SQL that
  // actually ran, which is the half that makes the answer auditable.
  db_query: { label: "Running a query", detail: (a) => a?.purpose ?? a?.sql ?? "" },
  read_file: {
    label: "Reading a skill",
    detail: (a) => (a?.file_path ?? "").split("/").at(-2) ?? "",
  },
  ls: { label: "Listing skills", detail: () => "" },
  // Proposal tools show no section codes: the screen names parts in words.
  read_proposal: { label: "Reading the proposal", detail: (a) => (a?.part ? "one part" : "the outline") },
  advance_step: { label: "Moving to the next step", detail: () => "" },
  add_facts: {
    label: "Checking facts against their sources",
    detail: (a) => (a?.facts?.length ? `${a.facts.length} ${a.facts.length === 1 ? "fact" : "facts"}` : ""),
  },
  ask_user: { label: "Asking you a question", detail: (a) => a?.subject ?? "" },
  read_files: {
    label: "Finding facts",
    detail: (a) => (a?.public ? "in public sources on the problem and the place" : "in your files, one reader per file, at the same time"),
  },
  write_section: { label: "Writing a part", detail: () => "every figure checked against its source" },
  suggest_edit: { label: "Suggesting a better wording", detail: () => "you choose whether to use it" },
  read_brief: { label: "Reading Sangam's research brief", detail: (a) => (a?.side === "org" ? "the organisation" : "the funder") },
  list_funder_documents: { label: "Listing the funder's documents", detail: () => "" },
  read_funder_document: { label: "Reading a funder document", detail: () => "" },
  read_template: { label: "Reading the funder's form", detail: () => "" },
  read_org_file: { label: "Reading one of the ticked files", detail: () => "" },
  read_match: { label: "Reading the Funder Match", detail: () => "" },
  read_org_record: { label: "Reading the organisation's record", detail: () => "" },
  compare_fit: {
    label: "Comparing funders",
    detail: (a) => (a?.org_id != null ? `org ${a.org_id}` : "the organisation as described")
      + (a?.funder_ids?.length ? ` · funders ${a.funder_ids.join(", ")}` : " · every funder"),
  },
  quick_scan_funder: { label: "Quick-scanning the funder", detail: (a) => (a?.funder_name ? String(a.funder_name) : "") },
  quick_scan_org: { label: "Quick-scanning the organisation", detail: (a) => (a?.org_name ? String(a.org_name) : "") },
  public_research: { label: "Searching the web for funders", detail: (a) => (a?.ask ? String(a.ask).replace(/_/g, " ") : "") },
  remember: { label: "Asking to remember this", detail: (a) => (a?.kind ? `remember · ${a.kind}` : "remember") },
};

export function humanizeTool(name: string): ToolLabel {
  return (
    TOOL_LABELS[name] ?? {
      label: name.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase()),
      detail: () => name,
    }
  );
}
