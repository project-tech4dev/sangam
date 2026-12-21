import { describe, expect, it } from "vitest";
import type { SpendMapRow } from "@/lib/api/types";
import { bucket, filterRows, fiscalYears, money, pct, slice, tipLines, yearsFunded } from "../shares";

const row = (o: Partial<SpendMapRow>): SpendMapRow => ({
  fiscal_year: "FY2024-25", place: "district", state_lgd: 1, state: "State A", district_lgd: 11,
  district: "District A1", domain: "Education", theme: "Schools", amount: 100, ...o,
});
const polys = new Set([11, 12]);
const rows = [
  row({}),
  row({ place: "state", district_lgd: null, district: null, amount: 50 }),
  row({ place: "pan_india", state_lgd: null, state: null, district_lgd: null, district: null, amount: 30 }),
  row({ place: "none", state_lgd: null, state: null, district_lgd: null, district: null, amount: 20 }),
];

describe("bucket", () => {
  it("buckets a share by the fixed state and district steps", () => {
    expect(bucket(0, 100, "share", "state")).toBe(0);
    expect(bucket(1, 100, "share", "state")).toBe(1);
    expect(bucket(2, 100, "share", "state")).toBe(2);
    expect(bucket(25, 100, "share", "state")).toBe(5);
    expect(bucket(0.5, 100, "share", "district")).toBe(2);
  });
  it("buckets an amount by fixed rupee steps", () => {
    expect(bucket(9e5, 1, "amount", "state")).toBe(1);
    expect(bucket(2.5e8, 1, "amount", "state")).toBe(5);
    expect(bucket(1e5, 1, "amount", "district")).toBe(2);
  });
  it("an empty slice formats as zero", () => {
    expect(pct(0, 0)).toBe("0%");
    expect(bucket(5, 0, "share", "state")).toBe(0);
  });
});

describe("pct", () => {
  it("rounds by size", () => {
    expect(pct(15, 100)).toBe("15%");
    expect(pct(1.64, 100)).toBe("1.6%");
    expect(pct(0.4, 100)).toBe("<1%");
    expect(pct(0, 100)).toBe("0%");
  });
});

describe("slice", () => {
  it("splits a year into districts, state only, PAN India and no place", () => {
    const s = slice(rows, ["FY2024-25"], polys);
    expect([s.total, s.inDistricts, s.stateOnly, s.pan, s.none]).toEqual([200, 100, 50, 30, 20]);
    expect(s.states.get(1)).toEqual({ name: "State A", amount: 150, stateOnly: 50 });
    expect(s.districts.get(11)).toEqual({ name: "District A1", state: 1, amount: 100 });
  });
  it("adds up the years from the first to the chosen one", () => {
    const more = [...rows, row({ fiscal_year: "FY2023-24", amount: 10 }), row({ fiscal_year: "FY2025-26", amount: 5 })];
    expect(slice(more, ["FY2023-24", "FY2024-25"], polys).total).toBe(210);
  });
  it("a district with no polygon counts under its state", () => {
    const s = slice([row({ district_lgd: 99, district: "Ghost", amount: 7 }), row({ district_lgd: 0, amount: 3 })], ["FY2024-25"], polys);
    expect(s.states.get(1)).toEqual({ name: "State A", amount: 10, stateOnly: 10 });
    expect(s.districts.size).toBe(0);
    expect(s.inDistricts).toBe(0);
  });
  it("PAN India and no-place rows never reach a state", () => {
    const s = slice([row({ place: "pan_india", amount: 9 }), row({ place: "none", amount: 4 })], ["FY2024-25"], polys);
    expect(s.states.size).toBe(0);
    expect([s.pan, s.none]).toEqual([9, 4]);
  });
  it("a state line the map cannot draw counts as no place, not on the map", () => {
    const s = slice([row({ place: "state", state_lgd: null, state: "Somewhere", district_lgd: null, amount: 6 })], ["FY2024-25"], polys);
    expect([s.stateOnly, s.inDistricts, s.none, s.states.size]).toEqual([0, 0, 6, 0]);
  });
  it("a year with nothing placed shows no shade", () => {
    const s = slice([rows[3]], ["FY2024-25"], polys);
    expect(s.states.size).toBe(0);
    expect(bucket(0, s.total, "share", "state")).toBe(0);
  });
});

describe("rows helpers", () => {
  it("filters by domain and theme", () => {
    const r = [row({}), row({ domain: "Health", theme: "Clinics" })];
    expect(filterRows(r, { domain: null, theme: null })).toHaveLength(2);
    expect(filterRows(r, { domain: "Health", theme: null })).toHaveLength(1);
    expect(filterRows(r, { domain: "Health", theme: "Schools" })).toHaveLength(0);
  });
  it("lists the fiscal years once, ascending", () => {
    const r = [row({ fiscal_year: "FY2024-25" }), row({ fiscal_year: "FY2023-24" }), row({ fiscal_year: "FY2024-25" })];
    expect(fiscalYears(r)).toEqual(["FY2023-24", "FY2024-25"]);
  });
  it("keeps a year with nothing recorded on the timeline", () => {
    const r = [row({ fiscal_year: "FY2016-17" }), row({ fiscal_year: "FY2019-20" })];
    expect(fiscalYears(r)).toEqual(["FY2016-17", "FY2017-18", "FY2018-19", "FY2019-20"]);
  });
  it("shows an amount to one decimal", () => {
    expect([money(1.31e7), money(9.04e5), money(345.4e7), money(1234)]).toEqual(["₹1.3 crore", "₹9 lakh", "₹345.4 crore", "₹1,234"]);
  });
  it("counts the years a place was funded", () => {
    const r = [row({}), row({ fiscal_year: "FY2023-24" }), row({ fiscal_year: "FY2022-23", amount: 0 }),
      row({ fiscal_year: "FY2021-22", district_lgd: 12 })];
    expect(yearsFunded(r, 11, "district")).toBe(2);
    expect(yearsFunded(r, 1, "state")).toBe(3);
  });
});

describe("tipLines", () => {
  const s = { total: 1e9, pan: 2e8, none: 1e8, stateOnly: 0, inDistricts: 0, states: new Map(), districts: new Map() };
  it("gives the hover the share of the year's spend and the years funded, nothing about PAN India", () => {
    expect(tipLines({ name: "State A", value: 1.6e7, slice: s, span: "FY24-25", funded: 11, of: 11, level: "state" })).toEqual([
      "State A",
      "₹1.6 crore · 1.6% of the funder's spend in FY24-25",
      "Funded in 11 of 11 years · click for districts",
    ]);
  });
  it("a district has no drill-down hint", () => {
    expect(tipLines({ name: "D", value: 1e7, slice: s, span: "FY24-25", funded: 1, of: 3, level: "district" }).at(-1))
      .toBe("Funded in 1 of 3 years");
  });
});
