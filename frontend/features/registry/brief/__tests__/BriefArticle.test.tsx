import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { BriefArticle } from "@/features/registry/brief/BriefArticle";
import type { Brief } from "@/features/registry/brief/parseBrief";
import { PrintButton } from "@/features/registry/brief/PrintButton";

const brief = (over: Partial<Brief> = {}): Brief => ({
  name: "Example Trust", summary: "A trust.", goals: [], sections: [], sources: [], ...over,
});

describe("BriefArticle", () => {
  it("lays out a funder brief: crumbs, meta, the ten fields, findings and sources", () => {
    render(
      <BriefArticle
        slug="example-trust"
        brief={brief({
          researched: "2026-10-12", status: "partial", website: "https://www.example-trust.org",
          summary: "Funds water. TEN FIELDS: (1) Water (2) Assam only",
          goals: ["Open calls"],
          sections: [
            { id: "programmes", title: "Programmes", findings: [
              { headlines: ["Assam", "Wells"], year: "FY2024", basis: "reported", evidence: "Dug 40 wells.",
                source: { name: "Annual report", url: "https://example-trust.org/ar", confidence: "high" },
                details: [{ label: "Themes", value: "Water" }] },
              { headlines: ["Board"], basis: "stated", evidence: "", source: { name: "Board page", url: "javascript:x", confidence: "" } },
              { headlines: ["Year only"], year: "FY2023", evidence: "" },
            ] },
            { id: "notes", title: "Notes", findings: [], text: "See [site](https://example-trust.org) and [bad](javascript:alert(1))." },
          ],
          notFound: "CSR-1", sources: [{ url: "https://example-trust.org/ar" }],
        })}
      />,
    );
    expect(screen.getByRole("link", { name: "Funders" })).toHaveAttribute("href", "/registry?type=funder");
    expect(screen.getByRole("link", { name: "Example Trust" })).toHaveAttribute("href", "/registry/funders/example-trust");
    expect(screen.getByText("Researched 2026-10-12")).toBeInTheDocument();
    expect(screen.getByText("partial")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "example-trust.org" })).toBeInTheDocument();
    expect(screen.getByText("Funds water.")).toBeInTheDocument();
    expect(screen.getAllByRole("listitem").slice(0, 2).map((li) => li.textContent)).toEqual(["Water", "Assam only"]);
    expect(screen.getByText("What it set out to find (1)")).toBeInTheDocument();
    expect(screen.getByText("Dug 40 wells.").tagName).toBe("BLOCKQUOTE");
    expect(screen.getByRole("link", { name: "Annual report ↗" })).toHaveAttribute("href", "https://example-trust.org/ar");
    // A source whose URL is not http(s) is named but never linked.
    expect(screen.getByText("Board page").tagName).toBe("SPAN");
    expect(screen.getByText("Themes:")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "site" })).toHaveAttribute("href", "https://example-trust.org/");
    expect(screen.getByText("bad").closest("a")).not.toHaveAttribute("href");
    expect(screen.getByText("CSR-1")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "https://example-trust.org/ar" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Gaps and sources" })).toBeInTheDocument();
  });

  it("an org brief links back to CSOs, and a plain summary stays one paragraph", () => {
    render(<BriefArticle slug="example-ngo" kind="org" brief={brief({ name: "EXAMPLE NGO", summary: "TEN FIELDS: only one", status: "odd" })} />);
    expect(screen.getByRole("link", { name: "CSOs" })).toHaveAttribute("href", "/registry?type=cso");
    expect(screen.getByRole("link", { name: "EXAMPLE NGO" })).toHaveAttribute("href", "/registry/example-ngo");
    expect(screen.getByText("TEN FIELDS: only one")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Gaps and sources" })).not.toBeInTheDocument();
  });
});

describe("BriefArticle, a summarised brief", () => {
  it("links each [sN] to its source, keeps notes collapsed and closes with the data summary", () => {
    const { container } = render(
      <BriefArticle
        slug="example-trust"
        brief={brief({
          summary: "Funds water [s1]. Spent ₹2 cr [s2] [s9].\n\nHas an open call [s1].",
          notes: "Confirmed on its own site.",
          dataSummary: "### Money by year\n\n- FY2023-24 · spent ₹2 cr [s2]",
          sources: [{ id: 1, url: "https://example-trust.org" }, { id: 2, url: "https://example-trust.org/ar.pdf" }],
        })}
      />,
    );
    const cites = screen.getAllByRole("link", { name: "1" });
    expect(cites).toHaveLength(2);
    expect(cites[0]).toHaveAttribute("href", "#source-1");
    expect(cites[0].parentElement?.tagName).toBe("SUP");
    expect(container.querySelectorAll("#summary > p")).toHaveLength(2);
    // An id no source carries stays as text, never a dead link.
    expect(screen.getByText(/\[s9\]/)).toBeInTheDocument();
    expect(container.querySelector("#source-2")?.textContent).toContain("https://example-trust.org/ar.pdf");
    expect(screen.getByText("Research notes").closest("details")).not.toHaveAttribute("open");
    expect(screen.getByRole("heading", { name: "Data summary" })).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "2" }).map((a) => a.getAttribute("href"))).toEqual(["#source-2", "#source-2"]);
    const sections = [...container.querySelectorAll("article > section")].map((s) => s.id);
    expect(sections.slice(-2)).toEqual(["gaps", "data-summary"]);
  });
});

describe("BriefArticle, research notes", () => {
  it("lists the ten fields a researcher's notes end in", () => {
    const { container } = render(
      <BriefArticle slug="example-trust" brief={brief({ summary: "Funds water [s1].", notes: "Confirmed. TEN FIELDS: (1) Water (2) Assam only" })} />,
    );
    const items = [...container.querySelectorAll("details.brief-goals ol li")].map((li) => li.textContent);
    expect(items).toEqual(["Water", "Assam only"]);
  });
});

describe("PrintButton", () => {
  it("prints under the brief's title, then restores the page title", async () => {
    const print = vi.spyOn(window, "print").mockImplementation(() => {
      expect(document.title).toBe("Example — research brief");
    });
    document.title = "Sangam";
    render(<PrintButton title="Example — research brief" />);
    await userEvent.click(screen.getByRole("button", { name: "Download PDF" }));
    expect(print).toHaveBeenCalledOnce();
    expect(document.title).toBe("Sangam");
    print.mockRestore();
  });
});
