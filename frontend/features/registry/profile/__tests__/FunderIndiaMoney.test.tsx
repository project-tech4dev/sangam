import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  compact, counted, countryName, filingLine, FunderCountries, FunderIndiaMoney, FunderProjects,
} from "@/features/registry/profile/FunderIndiaMoney";
import type { Filing, IndiaMoneyYear, ProjectLine } from "@/lib/api";

const year = (over: Partial<IndiaMoneyYear> = {}): IndiaMoneyYear => ({
  fiscal_year: "FY2023-24", source: "irs", lines: 2, amount: 5_00_000, currency: "USD", amount_original: 6000, ...over,
});

const filing = (over: Partial<Filing> = {}): Filing => ({
  fiscal_year: "FY2023-24", regime: "irs_990pf", period_end: "2024-03-31", currency: "USD", total_grants: 302_800_000,
  grants_to_india: 3_000_000, grants_to_india_count: 4, grants_other_countries: 50_000_000, countries_count: 12,
  source_name: "IRS Form 990-PF", source_url: "https://example.org/filing", ...over,
});

const project = (over: Partial<ProjectLine> = {}): ProjectLine => ({
  id: 1, project_name: "Clean water", fiscal_year: "FY2019-20", as_of: null, amount: 1_00_000, amount_original: 1200,
  currency: "USD", amount_basis: "india_only", india_share: null, flow_type: "grant", is_ongoing: null, theme: null,
  source_name: "IATI", source_url: "https://example.org/p", ...over,
});

describe("figures", () => {
  it.each([[null, "—"], [950, "$950"], [12_400, "$12K"], [2_500_000, "$2.5M"], [3_100_000_000, "$3.1B"]])(
    "writes %s as %s", (value, text) => expect(compact(value, "USD")).toBe(text));

  it("names a currency without a symbol", () => expect(compact(2000, "CHF")).toBe("CHF 2K"));

  it("counts the filing's year, else IATI, else research", () => {
    const rows = [year({ source: "research" }), year({ source: "iati" }), year({ source: "irs" })];
    expect(counted(rows, "FY2023-24")?.source).toBe("irs");
    expect(counted(rows.slice(0, 2), "FY2023-24")?.source).toBe("iati");
    expect(counted(rows, "FY2000-01")).toBeUndefined();
  });

  it("names a country, and the one a filing leaves unnamed", () => {
    expect(countryName("KE")).toBe("Kenya");
    expect(countryName("XX")).toBe("Country not named");
    expect(countryName("not-a-code")).toBe("not-a-code");
  });

  it("reads a filing as its India share and its other countries", () => {
    expect(filingLine(filing())).toContain("$3.0M to India of $302.8M in total grants (1.0%)");
    expect(filingLine(filing())).toContain("also gave $50.0M in 12 other countries");
    expect(filingLine(filing({ countries_count: 0 }))).toContain("India is its only grant country outside the US");
    expect(filingLine(filing({ total_grants: 10_000_000, grants_to_india: 5_000_000, countries_count: 1 })))
      .toContain("(50%)");
    expect(filingLine(filing({ total_grants: null, countries_count: null }))).toBe("");
    expect(filingLine(filing({ grants_to_india: 0, countries_count: 0 }))).toBe("lists no grants outside the US");
    expect(filingLine(filing({ grants_to_india: 0, grants_other_countries: 9_000, countries_count: 2 })))
      .toBe("also gave $9K in 2 other countries");
  });
});

describe("FunderIndiaMoney", () => {
  it("says so when no money is recorded", () => {
    render(<FunderIndiaMoney money={[]} filings={[]} />);
    expect(screen.getByText("No money to India recorded yet.")).toBeInTheDocument();
  });

  it("with one source shows its column and no Counted column", () => {
    render(<FunderIndiaMoney money={[year({ source: "research", lines: 1 })]} filings={[]} />);
    expect(screen.getByText("Other grants found by research")).toBeInTheDocument();
    expect(screen.queryByText("Counted")).not.toBeInTheDocument();
    expect(screen.getByText(/1 grant$/)).toBeInTheDocument();
  });

  it("with several sources counts one a year and explains IATI", () => {
    render(<FunderIndiaMoney
      money={[year(), year({ source: "iati", lines: 1 }), year({ fiscal_year: "FY2022-23", source: "research" })]}
      filings={[filing(), filing({ fiscal_year: "FY2022-23" })]}
    />);
    expect(screen.getByText("Counted")).toBeInTheDocument();
    expect(screen.getByText("IRS")).toBeInTheDocument();
    expect(screen.getByText("research")).toBeInTheDocument();
    expect(screen.getByText(/1 project$/)).toBeInTheDocument();
    expect(screen.getByText(/never their sum/)).toBeInTheDocument();
    expect(screen.getByText(/lifetime total/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /IRS Form 990-PF, FY2023-24/ })).toBeInTheDocument();
  });

  it("shows a year with no counted source as a dash", () => {
    render(<FunderIndiaMoney money={[year(), year({ fiscal_year: "FY2022-23", source: "research" })]} filings={[]} />);
    expect(screen.getAllByText("—").length).toBeGreaterThan(0);
  });
});

describe("FunderProjects", () => {
  it("shows nothing without projects", () => {
    const { container } = render(<FunderProjects projects={[]} counts={{ projects: 0, counted: 0, loans: 0, untyped: 0, share_unknown: 0 }} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("lists projects with their basis, what is not counted and how many are shown", () => {
    render(<FunderProjects
      counts={{ projects: 1200, counted: 1000, loans: 150, untyped: 20, share_unknown: 50 }}
      projects={[
        project(),
        project({ id: 2, amount_basis: "india_share", india_share: 0.25, flow_type: "loan", amount: null, theme: "Water" }),
        project({ id: 3, amount_basis: "share_unknown", flow_type: null }),
        project({ id: 4, amount_basis: "other" }),
        project({ id: 5, flow_type: "unknown" }),
      ]}
    />);
    expect(screen.getByText(/1,000 projects counted; not counted: 150 loans or investments, 20 projects with no finance type, 50 multi-country projects/))
      .toBeInTheDocument();
    expect(screen.getByText(/The 5 largest are listed/)).toBeInTheDocument();
    expect(screen.getAllByText("India only")).toHaveLength(2);
    expect(screen.getByText("India 25%")).toBeInTheDocument();
    expect(screen.getByText("loan, not counted")).toBeInTheDocument();
    expect(screen.getByText("no finance type, not counted")).toBeInTheDocument();
    expect(screen.getByText("India's share not stated")).toBeInTheDocument();
    expect(screen.getByText("other")).toBeInTheDocument();
    expect(screen.getByText("Water")).toBeInTheDocument();
  });

  it("names no left-out projects when all are counted", () => {
    render(<FunderProjects counts={{ projects: 1, counted: 1, loans: 0, untyped: 0, share_unknown: 0 }} projects={[project()]} />);
    expect(screen.getByText(/1 project counted\./)).toBeInTheDocument();
  });
});

describe("FunderCountries", () => {
  const by = (n: number): Record<string, [number, number]> => Object.fromEntries(
    Array.from({ length: n }, (_, i): [string, [number, number]] => [i === 0 ? "IN" : i === 1 ? "US" : `K${i}`, [i + 1, (n - i) * 1000]]));

  it("shows nothing without a per-country split", () => {
    const { container } = render(<FunderCountries filings={[filing({ by_country: null }), filing({ by_country: {} })]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("lists the largest countries, India in bold, and the rest on request", async () => {
    render(<FunderCountries filings={[filing({ by_country: by(15) })]} />);
    expect(screen.getByText(/Giving by country · FY2023-24 · 15 countries/)).toBeInTheDocument();
    expect(screen.getByText("India").tagName).toBe("STRONG");
    expect(screen.getByText(/United States row is only the grants at home/)).toBeInTheDocument();
    expect(screen.getAllByRole("row")).toHaveLength(13);
    await userEvent.click(screen.getByRole("button", { name: /Show 3 more/ }));
    expect(screen.getAllByRole("row")).toHaveLength(16);
  });

  it("shows a dash for a share when nothing is listed", () => {
    render(<FunderCountries filings={[filing({ by_country: { XX: [1, 0] } })]} />);
    expect(screen.getByText("Country not named")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});
