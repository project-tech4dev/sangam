import { describe, expect, it } from "vitest";
import labels from "@/lib/toolLabels.json";
import { fileLabel, host, labelFor, stepLabel, stepNote } from "@/lib/stepLabels";

describe("labelFor", () => {
  it("fills the detail from the call's arguments", () => {
    expect(labelFor("db_query", { purpose: "funders in Assam" })).toBe("Looking it up in Sangam's records · funders in Assam");
    expect(labelFor("web_fetch", { url: "https://www.example.org/a/b" })).toBe("Reading · example.org");
    expect(labelFor("record_findings", { findings: [1, 2, 3] })).toBe("Noting what it found · 3 found");
    expect(labelFor("read_document_pages", { filename: "annual_report.pdf", start_page: 3, end_page: 9 }))
      .toBe("Reading a document · annual report · pages 3 to 9");
  });

  it("drops a part whose argument is missing", () => {
    expect(labelFor("db_query", {})).toBe("Looking it up in Sangam's records");
    expect(labelFor("read_document_pages", { filename: "a.pdf" })).toBe("Reading a document · a");
    expect(labelFor("record_findings", { findings: "[]" })).toBe("Noting what it found");
  });

  it("copes with arguments still streaming as a partial string", () => {
    expect(labelFor("search_graph", '{"query": "Ass')).toBe("Searching how organisations connect");
  });

  it("hides a step nobody needs to see", () => {
    expect(labelFor("ls", {})).toBeNull();
    expect(stepLabel("ls", {})).toBeNull();
  });

  it("never shows an unknown tool's name", () => {
    expect(labelFor("no_such_tool", {})).toBe("Working");
  });

  it("names the organisation from the result once it arrives", () => {
    expect(labelFor("compare_fit", { org_id: 9 }, "Funder comparison · Example Trust · 40 funders checked\n..."))
      .toBe("Comparing funders · Example Trust");
    expect(labelFor("compare_fit", { org_id: 9 }, "Funder comparison · Example Trust [org:12] · 40 funders checked"))
      .toBe("Comparing funders · Example Trust");
    // A saved run opens with its date line, then the same header.
    expect(labelFor("compare_fit", { org_id: 9 },
      "From the saved Funder Match run of 01 Dec 2026: tell the person this date.\nFunder comparison · Example Trust [org:12] · 40 funders checked"))
      .toBe("Comparing funders · Example Trust");
    expect(labelFor("compare_fit", { org_id: 9 })).toBe("Comparing funders");
    expect(labelFor("compare_fit", { org_id: 9 }, "Funder comparison failed: no organisation")).toBe("Comparing funders");
  });

  it("names the scanned funder from a quick scan's header", () => {
    const label = labelFor("quick_scan_funder", { name: "Typed Name" }, "Quick scan · Example Fund · not in Sangam; facts from the web.\n...");
    expect(label).toContain("Example Fund");
  });

  it("gives every generated label without code in it", () => {
    for (const name of Object.keys(labels)) {
      const step = stepLabel(name, {});
      if (step === null) continue;
      expect(`${step.label} ${step.detail}`, name).not.toMatch(/_|\{/);
    }
  });
});

describe("host and fileLabel", () => {
  it("keep only what a reader needs", () => {
    expect(host("https://www.example.com/csr/policy.pdf")).toBe("example.com");
    expect(host("not a url")).toBe("not a url");
    expect(host(undefined)).toBe("");
    expect(fileLabel("CSR_Policy-2025.PDF")).toBe("CSR Policy 2025");
    expect(fileLabel(undefined)).toBe("");
  });
});

describe("stepNote", () => {
  it("is null for a result that is not a failure", () => {
    expect(stepNote(null)).toBeNull();
    expect(stepNote("Read 4 pages")).toBeNull();
  });

  it("keeps a refusal's reason and drops the URL", () => {
    expect(stepNote("REFUSED: https://x.org/a is outside the chosen sources\nmore")).toBe("is outside the chosen sources");
  });

  it("never passes on a refusal that names code", () => {
    expect(stepNote("REFUSED: call choose_sources first, then read")).toBe("Sangam stopped this step");
    expect(stepNote("record_findings failed: entity_kind must be 'funder' or 'org'")).toBe("Sangam stopped this step");
  });

  it("puts a status code into words", () => {
    expect(stepNote("ERROR: Client error '403 Forbidden' for url 'https://x.org/a'")).toBe("the site refused");
    expect(stepNote("ERROR: Client error '404 Not Found' for url 'https://x.org/a'")).toBe("page not found");
    expect(stepNote("read_page failed: HTTP 503 from https://x.org")).toBe("the site was down");
  });

  it("never shows an exception's type or a tool's name", () => {
    expect(stepNote("search_public_sources failed: ReadTimeout")).toBe("it timed out");
    expect(stepNote("compare_fit failed: KeyError: 'x'")).toBe("could not finish");
    expect(stepNote("ERROR: ValueError")).toBe("could not finish");
    expect(stepNote("compare_fit failed: no organisation 12")).toBe("no organisation 12");
  });

  it("cuts a long reason at 110 characters", () => {
    const note = stepNote(`ERROR: ${"a".repeat(200)}`)!;
    expect(note).toHaveLength(111);
    expect(note.endsWith("…")).toBe(true);
  });
});
