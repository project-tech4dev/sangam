import { cloneElement, useEffect, type ReactElement } from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { FunderGiving } from "@/features/registry/profile/FunderGiving";
import {
  axisInr, CsrChart, CsrTip, DomainShareChart, DomainTable, DomainTip, domainShares, inBar, ThemeList,
} from "@/features/registry/profile/GivingCharts";
import { page } from "@/features/registry/__tests__/fixtures";
import type { CsrYear, DomainSpend, ThemeSpend } from "@/lib/api";

// jsdom lays nothing out, so a ResponsiveContainer measures 0 and draws no chart: give it a fixed size instead.
const size = vi.hoisted(() => ({ width: 640 }));
vi.mock("recharts", async (original) => {
  const actual = await original<typeof import("recharts")>();
  function Fixed({ children, height, onResize }: { children: ReactElement; height: number; onResize?: (w: number, h: number) => void }) {
    useEffect(() => onResize?.(size.width, height), [onResize, height]);
    return cloneElement(children as ReactElement<{ width: number; height: number }>, { width: size.width, height });
  }
  return { ...actual, ResponsiveContainer: Fixed };
});

const line = (fiscal_year: string, domain: string | null, amount: number): DomainSpend => ({ fiscal_year, domain, amount });
const csr = (fiscal_year: string, prescribed_csr: number | null, total_spent: number | null): CsrYear => ({
  fiscal_year, prescribed_csr, total_spent, spent_on_projects: null, unspent_transferred: null, local_area_spent: null,
  source_name: null, source_url: null,
});
const theme = (over: Partial<ThemeSpend> = {}): ThemeSpend => ({
  theme: "Girls' education", domain: "education", amount: 30, years: 2, of_years: 2, of_amount: 120, ...over,
});

describe("domainShares", () => {
  it("splits each year by domain, counts an unknown domain as not classified, and keeps the latest years", () => {
    const years = domainShares([
      line("FY2019-20", "health", 5),
      line("FY2023-24", "education", 60), line("FY2023-24", null, 30), line("FY2023-24", "mystery", 10),
      line("FY2024-25", "education", 20), line("FY2024-25", "health", 20),
    ], 2);
    expect(years.map((y) => y.fy)).toEqual(["FY2023-24", "FY2024-25"]);
    expect(years[0].total).toBe(100);
    expect(years[0].share).toMatchObject({ education: 0.6, unclassified: 0.4, health: 0 });
    expect(years[1].share).toMatchObject({ education: 0.5, health: 0.5 });
  });
});

describe("DomainTable", () => {
  it("shows each domain's share by year and the year's spend lines, leaving out domains with none", () => {
    render(<DomainTable years={domainShares([line("FY2024-25", "education", 3e7), line("FY2024-25", null, 1e7)])} />);
    const rows = screen.getAllByRole("row").slice(1);
    expect(rows.map((r) => within(r).getAllByRole("cell")[0].textContent)).toEqual(["Education", "Not classified", "Spend lines"]);
    expect(within(rows[0]).getByText("75%")).toHaveAttribute("title", "₹3 crore");
    expect(within(rows[2]).getByText("₹4 crore")).toBeInTheDocument();
  });
});

describe("ThemeList", () => {
  it("gives each theme its share of all spend lines in the years, and how many years it had", () => {
    render(<ThemeList themes={[theme(), theme({ theme: "Water", domain: null, amount: 15, years: 1 })]} />);
    expect(screen.getByText("Top themes · latest 2 years")).toBeInTheDocument();
    expect(screen.getByText("25%")).toBeInTheDocument();
    expect(screen.getByText("Not classified")).toBeInTheDocument();
    expect(screen.getByText("1 of 2 yrs")).toBeInTheDocument();
  });

  it("draws nothing with no themes", () => {
    const { container } = render(<ThemeList themes={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("FunderGiving charts", () => {
  it("opens CSR by year and where the money went as charts, each switchable to its table", async () => {
    render(
      <FunderGiving slug="mm" programs={[]} spend={[]} parent={null} partners={page([])}
        csrYears={[csr("FY2024-25", 1.5e9, null), csr("FY2023-24", 1.1e9, 1.1e9)]}
        domainSpend={[line("FY2024-25", "education", 3e7), line("FY2024-25", "livelihoods", 1e7)]}
        themeSpend={[theme()]} />,
    );
    expect(screen.getByRole("img", { name: "CSR prescribed and spent by fiscal year" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Share of CSR spend by domain and fiscal year" })).toBeInTheDocument();
    const [csrTable, domainTable] = screen.getAllByRole("tab", { name: "Table" });
    await userEvent.click(csrTable);
    expect(screen.getByRole("columnheader", { name: "Prescribed" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Share of CSR spend by domain and fiscal year" })).toBeInTheDocument();
    await userEvent.click(domainTable);
    expect(screen.getByText("75%")).toBeInTheDocument();
    expect(screen.getByText("Girls' education")).toBeInTheDocument();
  });

  it("shows no domain card for a funder with no spend lines", () => {
    render(<FunderGiving slug="x" programs={[]} spend={[]} parent={null} partners={page([])} csrYears={[]} />);
    expect(screen.queryByText("Where the money went")).not.toBeInTheDocument();
  });
});

describe("axisInr", () => {
  it("reads lakh below a crore, a decimal below ten crore, and whole crore above", () => {
    expect([axisInr(4.5e6)(0), axisInr(4.5e6)(1.25e6)]).toEqual(["0", "₹13 L"]);
    expect(axisInr(5e7)(2.5e7)).toBe("₹2.5 cr");
    expect(axisInr(2.2e9)(1.1e9)).toBe("₹110 cr");
  });
});

describe("CsrChart", () => {
  it("labels each year on the axis and marks a year whose spend was not read", () => {
    size.width = 640;
    render(<CsrChart years={[csr("FY2024-25", 1e9, null), csr("FY2023-24", 1e9, 1.2e9)]} />);
    expect(screen.getByText("Prescribed (the obligation)")).toBeInTheDocument();
    expect(screen.getByText("FY24-25")).toBeInTheDocument();
    expect(screen.getAllByText("not read")).toHaveLength(1);
  });

  it("shows the latest four years with short labels on a narrow screen", () => {
    size.width = 360;
    const years = ["2019-20", "2020-21", "2021-22", "2022-23", "2023-24", "2024-25"].map((y) => csr(`FY${y}`, 1e9, 1e9));
    render(<CsrChart years={years} />);
    expect(screen.getByText("24-25")).toBeInTheDocument();
    expect(screen.getByText("21-22")).toBeInTheDocument();
    expect(screen.queryByText("20-21")).not.toBeInTheDocument();
  });
});

describe("CsrTip", () => {
  it("says whether the year met its obligation, and by how much", () => {
    const { rerender } = render(<CsrTip row={{ fy: "FY2024-25", prescribed: 1e9, spent: 1.2e9, unspent: 5e7 }} />);
    expect(screen.getByText(/Met it \(\+₹20 crore\)/)).toBeInTheDocument();
    expect(screen.getByText(/Unspent, transferred ₹5 crore/)).toBeInTheDocument();
    rerender(<CsrTip row={{ fy: "FY2024-25", prescribed: 1e9, spent: 8e8, unspent: null }} />);
    expect(screen.getByText(/Short by ₹20 crore/)).toBeInTheDocument();
    rerender(<CsrTip row={{ fy: "FY2024-25", prescribed: null, spent: null, unspent: null }} />);
    expect(screen.queryByText(/Met it|Short by/)).not.toBeInTheDocument();
    expect(screen.getByText(/Prescribed not read/)).toBeInTheDocument();
  });
});

describe("DomainShareChart", () => {
  it("draws a share inside a segment large enough to hold it, and the years on the axis", () => {
    size.width = 640;
    render(<DomainShareChart years={domainShares([line("FY2024-25", "education", 90), line("FY2024-25", "health", 10)])} />);
    expect(screen.getByText("90%")).toBeInTheDocument();
    expect(screen.queryByText("10%")).not.toBeInTheDocument();
    expect(screen.getByText("FY24-25")).toBeInTheDocument();
  });
});

describe("DomainTip", () => {
  it("lists each domain the year spent on with its share and amount", () => {
    render(<DomainTip year={domainShares([line("FY2024-25", "education", 3e7), line("FY2024-25", null, 1e7)])[0]} />);
    expect(screen.getByText(/spend lines ₹4 crore/)).toBeInTheDocument();
    expect(screen.getByText("Education: 75% · ₹3 crore")).toBeInTheDocument();
    expect(screen.getByText("Not classified: 25% · ₹1 crore")).toBeInTheDocument();
    expect(screen.queryByText(/Health/)).not.toBeInTheDocument();
  });
});

describe("inBar", () => {
  it("labels a segment of at least 12% and leaves a smaller one blank", () => {
    expect([inBar(0.12), inBar(0.11)]).toEqual(["12%", ""]);
  });
});
