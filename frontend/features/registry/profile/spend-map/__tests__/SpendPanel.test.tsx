import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { SpendMapRow } from "@/lib/api/types";
import { inr } from "../../shared";
import { SpendPanel } from "../SpendPanel";
import { SpendTable } from "../SpendTable";
import { slice } from "../shares";

const row = (o: Partial<SpendMapRow>): SpendMapRow => ({
  fiscal_year: "FY2024-25", place: "district", state_lgd: 1, state: "State A", district_lgd: 11,
  district: "District A1", domain: "Education", theme: "Schools", amount: 100, ...o,
});
const none = { state_lgd: null, state: null, district_lgd: null, district: null };
const rows = [
  row({}),
  row({ district_lgd: 12, district: "District A2", amount: 60 }),
  row({ place: "state", district_lgd: null, district: null, amount: 40 }),
  row({ state_lgd: 2, state: "State B", district_lgd: 21, district: "District B1", amount: 300 }),
  row({ place: "pan_india", ...none, amount: 30 }),
  row({ place: "none", ...none, amount: 20 }),
  row({ fiscal_year: "FY2023-24", amount: 10 }),
];
const polys = new Set([11, 12, 21]);
const s = slice(rows, ["FY2024-25"], polys);

const base = { slice: s, drill: null, drillName: null, level: "state" as const, when: "FY2024-25", cumulative: false, onPick: () => {} };

describe("SpendPanel", () => {
  it("leads with the total, then the groups in a fixed order with amounts and shares", () => {
    render(<SpendPanel {...base} />);
    expect(screen.getByText(inr(s.total))).toBeTruthy();
    expect(screen.getByText("CSR spend in the year")).toBeTruthy();
    const heads = ["On the map", "down to a district", "state only, no district", "Not on the map", "PAN India", "no place given"];
    const text = document.body.textContent ?? "";
    const at = heads.map((h) => text.indexOf(h));
    expect(at.every((i) => i >= 0)).toBe(true);
    expect([...at].sort((a, b) => a - b)).toEqual(at);
    expect(screen.getByText("Top states")).toBeTruthy();
  });

  it("says these years when the years are added up", () => {
    render(<SpendPanel {...base} cumulative when="FY23-24 to FY24-25" />);
    expect(screen.getByText("CSR spend in these years")).toBeTruthy();
    expect(screen.getByText("FY23-24 to FY24-25")).toBeTruthy();
  });

  it("orders the top states by amount and picks one on click", () => {
    const onPick = vi.fn();
    render(<SpendPanel {...base} onPick={onPick} />);
    const buttons = screen.getAllByRole("button");
    expect(buttons[0].textContent).toContain("State B");
    fireEvent.click(buttons[1]);
    expect(onPick).toHaveBeenCalledWith(1);
  });

  it("across India in district mode names each district's state, and a click drills to that state", () => {
    const onPick = vi.fn();
    render(<SpendPanel {...base} level="district" onPick={onPick} />);
    expect(screen.getByText("Top districts in India")).toBeTruthy();
    const first = screen.getAllByRole("button")[0];
    expect(first.textContent).toContain("District B1, State B");
    fireEvent.click(first);
    expect(onPick).toHaveBeenCalledWith(2);
  });

  it("when drilled shows the state's total, its split and how much of India's spend has no state", () => {
    render(<SpendPanel {...base} drill={1} drillName="State A" />);
    expect(screen.getByText("spent in State A")).toBeTruthy();
    expect(screen.getByText("Top districts")).toBeTruthy();
    expect(screen.getByText("District A1")).toBeTruthy();
    expect(screen.queryByText("District B1")).toBeNull();
    expect(screen.getByText("state only, no district")).toBeTruthy();
    expect(document.querySelector(".spend-map-note")!.textContent)
      .toBe(`36% of the year's spend went to State A. Across India, 9.1% (${inr(50)}) has no state at all.`);
  });

  it("says these years in the drilled note when the years are added up", () => {
    render(<SpendPanel {...base} cumulative drill={1} drillName="State A" />);
    expect(document.querySelector(".spend-map-note")!.textContent).toMatch(/^36% of the spend in these years went to State A\./);
  });

  it("names a drilled state with no spend in the year", () => {
    const empty = slice(rows, ["FY2020-21"], polys);
    render(<SpendPanel {...base} slice={empty} drill={1} drillName="State A" />);
    expect(screen.getByText("Nothing recorded in State A for this year and filter.")).toBeTruthy();
    expect(screen.getByText("Nothing recorded for this year and filter.")).toBeTruthy();
  });
});

describe("SpendTable", () => {
  const years = ["FY2023-24", "FY2024-25"];
  it("has a row per state, a column per year, and PAN India and No place given", () => {
    render(<SpendTable rows={rows} years={years} polygons={polys} />);
    const t = screen.getByRole("table");
    expect(within(t).getAllByRole("columnheader").map((c) => c.textContent)).toEqual(["Place", ...years]);
    for (const n of ["State A", "State B", "PAN India", "No place given"]) expect(within(t).getByText(n)).toBeTruthy();
    expect(within(t).queryByText("District A1")).toBeNull();
  });

  it("writes an all-caps place name in title case", () => {
    const caps = [row({ state: "STATE A", district: "DISTRICT A1" })];
    render(<SpendTable rows={caps} years={["FY2024-25"]} polygons={polys} drill={1} />);
    expect(screen.getByText("State A")).toBeTruthy();
    expect(screen.getByText("District A1")).toBeTruthy();
    expect(slice(caps, ["FY2024-25"], polys).districts.get(11)!.name).toBe("District A1");
  });

  it("nests the drilled state's districts and keeps state-only spend on its own line", () => {
    render(<SpendTable rows={rows} years={years} polygons={polys} drill={1} />);
    const t = screen.getByRole("table");
    expect(within(t).getByText("District A1")).toBeTruthy();
    expect(within(t).getByText("State only, no district")).toBeTruthy();
    expect(within(t).queryByText("District B1")).toBeNull();
  });

  it("shows no PAN India or no-place row when the years have none, and names a state as a link", () => {
    const placed = [row({ amount: 40 })];
    render(<SpendTable rows={placed} years={["FY2024-25"]} polygons={polys} onDrill={() => {}} />);
    const t = screen.getByRole("table");
    expect(within(t).queryByText("PAN India")).toBeNull();
    expect(within(t).queryByText("No place given")).toBeNull();
    expect(within(t).getByRole("button", { name: "State A" })).toHaveClass("spend-map-link");
  });

  it("agrees with the panel for a district with no polygon and a state row with no state", () => {
    const odd = [
      row({ district_lgd: 99, district: "District A9", amount: 50 }),
      row({ place: "state", state_lgd: null, state: null, district_lgd: null, district: null, amount: 7 }),
    ];
    const sl = slice(odd, ["FY2024-25"], polys);
    expect([sl.stateOnly, sl.none]).toEqual([50, 7]);
    render(<SpendTable rows={odd} years={["FY2024-25"]} polygons={polys} drill={1} />);
    const t = screen.getByRole("table");
    expect(within(t).queryByText("District A9")).toBeNull();
    const cells = (label: string) => within(within(t).getByText(label).closest("tr")!).getAllByRole("cell")[1].textContent;
    expect(cells("State only, no district")).toBe(inr(50));
    expect(cells("No place given")).toBe(inr(7));
  });
});

describe("SpendPanel arithmetic", () => {
  it("adds up on the rendered amounts", () => {
    render(<SpendPanel {...base} />);
    const amt = (label: string) => {
      const line = screen.getByText(label).parentElement!;
      return line.lastElementChild!.firstChild!.textContent!.trim();
    };
    expect(amt("On the map")).toBe(inr(s.inDistricts + s.stateOnly));
    expect(amt("down to a district")).toBe(inr(s.inDistricts));
    expect(amt("state only, no district")).toBe(inr(s.stateOnly));
    expect(s.inDistricts + s.stateOnly).toBe(500);
    expect(s.inDistricts + s.stateOnly + s.pan + s.none).toBe(s.total);
  });
});
