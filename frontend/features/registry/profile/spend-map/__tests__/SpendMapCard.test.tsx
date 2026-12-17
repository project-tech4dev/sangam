import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ComponentProps } from "react";
import type { SpendMapRow } from "@/lib/api/types";
import { inr } from "../../shared";
import { SpendMapCard } from "../SpendMapCard";
import type SpendMapView from "../SpendMapView";

type ViewProps = ComponentProps<typeof SpendMapView>;

// The map is MapLibre in a browser; here a stub records its props and stands in for a click on a state.
const view = vi.hoisted(() => ({ props: null as null | ViewProps }));
vi.mock("next/dynamic", async () => {
  const { createElement } = await import("react");
  return {
    default: () => (p: ViewProps) => {
      view.props = p;
      return createElement("button", { type: "button", onClick: () => p.onDrill(1) }, "Pick State A on the map");
    },
  };
});
vi.mock("@/lib/api/auth-headers", () => ({ authHeaders: async () => ({}) }));

const row = (o: Partial<SpendMapRow>): SpendMapRow => ({
  fiscal_year: "FY2024-25", place: "district", state_lgd: 1, state: "State A", district_lgd: 12,
  district: "District A2", domain: "education", theme: "Schools", amount: 200, ...o,
});
const none = { state_lgd: null, state: null, district_lgd: null, district: null };
const ROWS = [
  row({ fiscal_year: "FY2023-24", district_lgd: 11, district: "District A1", amount: 100 }),
  row({ fiscal_year: "FY2023-24", state_lgd: 2, state: "State B", place: "state", district_lgd: null, district: null,
    domain: "health", theme: "Clinics", amount: 50 }),
  row({}),
  row({ state_lgd: 2, state: "State B", place: "state", district_lgd: null, district: null, domain: "health", theme: "Clinics", amount: 50 }),
  row({ place: "pan_india", ...none, domain: "livelihoods", theme: "Jobs", amount: 100 }),
  row({ place: "none", ...none, domain: null, theme: null, amount: 25 }),
];
const GEO = { type: "FeatureCollection", features: [11, 12, 0].map((lgd) => ({ type: "Feature", properties: { lgd, name: "D", st: 1 } })) };
const CREDIT = readFileSync(join(__dirname, "../../../../../public/geo/README.md"), "utf8")
  .split("\n").find((l) => l.startsWith("- Credit: "))!.slice(2);

let spendOk = true;
const defaultFetch = async (url: string): Promise<{ ok: boolean; status?: number; json: () => Promise<unknown> }> => {
  if (url.includes("/geo/districts.geojson")) return { ok: true, json: async () => GEO };
  return spendOk ? { ok: true, json: async () => ROWS } : { ok: false, status: 500, json: async () => ({}) };
};
const fetchMock = vi.fn(defaultFetch);
const spendCalls = () => fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/funders/example-foundation/spend-map"));

beforeEach(() => {
  spendOk = true;
  view.props = null;
  fetchMock.mockClear();
  fetchMock.mockImplementation(defaultFetch);
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

async function mount() {
  const out = render(<SpendMapCard slug="example-foundation" />);
  await screen.findByRole("button", { name: "Pick State A on the map" });
  return out;
}
const pressed = (name: string) => screen.getByRole("button", { name });

describe("SpendMapCard", () => {
  it("fetches the spend once and opens on the latest year", async () => {
    await mount();
    expect(screen.getByText("Where the money was spent")).toBeInTheDocument();
    expect(spendCalls()).toHaveLength(1);
    expect(screen.getByRole("slider", { name: "Fiscal year" })).toHaveValue("1");
    expect(view.props!.slice.total).toBe(375);
    expect(view.props!.level).toBe("state");
  });

  it("counts a district with a polygon down to a district", async () => {
    await mount();
    expect(view.props!.slice.inDistricts).toBe(200);
    expect(view.props!.slice.districts.has(12)).toBe(true);
  });

  it("plays through the years and stops at the last", async () => {
    await mount();
    vi.useFakeTimers();
    fireEvent.click(pressed("Play through the years"));
    expect(screen.getByRole("slider", { name: "Fiscal year" })).toHaveValue("0");
    expect(pressed("Pause")).toBeInTheDocument();
    await act(async () => { vi.advanceTimersByTime(900); });
    expect(screen.getByRole("slider", { name: "Fiscal year" })).toHaveValue("1");
    await act(async () => { vi.advanceTimersByTime(2000); });
    expect(screen.getByRole("slider", { name: "Fiscal year" })).toHaveValue("1");
    expect(pressed("Play through the years")).toBeInTheDocument();
  });

  it("adds up the years from the first to the chosen one", async () => {
    await mount();
    fireEvent.click(screen.getByRole("checkbox", { name: "Add up the years" }));
    expect(view.props!.slice.total).toBe(525);
    expect(screen.getByText("FY23-24 to FY24-25")).toBeInTheDocument();
    expect(document.querySelector(".spend-map-badge")!.textContent).toBe("to FY24-25");
  });

  it("names a drilled state that has no spend rows from the map", async () => {
    await mount();
    act(() => view.props!.onDrill(9, "STATE Z"));
    expect(document.querySelector(".spend-map-crumb")!.textContent).toContain("State Z");
  });

  it("falls back to the table when the browser cannot draw the map", async () => {
    await mount();
    act(() => view.props!.onFail!());
    expect(screen.queryByRole("button", { name: "Pick State A on the map" })).not.toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Table" })).toHaveAttribute("aria-selected", "true");
  });

  it("drills into a state from the map or the panel, and Back to India returns", async () => {
    await mount();
    fireEvent.click(pressed("Pick State A on the map"));
    expect(view.props!.drill).toBe(1);
    expect(document.querySelector(".spend-map-crumb")!.textContent).toContain("State A");
    fireEvent.click(pressed("Back to India"));
    expect(view.props!.drill).toBeNull();
    expect(screen.queryByRole("button", { name: "Back to India" })).not.toBeInTheDocument();
    fireEvent.click(within(document.querySelector(".spend-map-panel") as HTMLElement).getByRole("button", { name: /State B/ }));
    expect(view.props!.drill).toBe(2);
    expect(pressed("Back to India")).toBeInTheDocument();
  });

  it("changes fitKey when the drill, the level or full screen changes", async () => {
    await mount();
    const keys = [view.props!.fitKey];
    fireEvent.click(pressed("Pick State A on the map"));
    keys.push(view.props!.fitKey);
    fireEvent.click(pressed("Districts across India"));
    keys.push(view.props!.fitKey);
    fireEvent.click(pressed("Full screen"));
    keys.push(view.props!.fitKey);
    expect(new Set(keys).size).toBe(4);
  });

  it("shows the year on the map and short ticks under the slider", async () => {
    await mount();
    expect(document.querySelector(".spend-map-badge")!.textContent).toBe("FY24-25");
    expect([...document.querySelectorAll(".spend-map-ticks span")].map((x) => x.textContent)).toEqual(["23-24", "24-25"]);
  });

  it("keeps the reader's zoom when the window resizes", async () => {
    await mount();
    const key = view.props!.fitKey;
    act(() => { window.dispatchEvent(new Event("resize")); });
    expect(view.props!.fitKey).toBe(key);
  });

  it("opens every hover with the place's name, with or without spend", async () => {
    await mount();
    expect(view.props!.tip(1, "state", "State A")).toEqual([
      "State A",
      `${inr(200)} · 53% of the funder's spend in FY2024-25`,
      "Funded in 2 of 2 years · click for districts",
    ]);
    expect(view.props!.tip(99, "district", "District Z")).toEqual(["District Z", "None recorded in FY2024-25"]);
  });

  it("offers Back to India in Table view too, which folds the drilled state", async () => {
    await mount();
    fireEvent.click(pressed("Pick State A on the map"));
    fireEvent.click(screen.getByRole("tab", { name: "Table" }));
    expect(within(screen.getByRole("table")).getByText("District A2")).toBeInTheDocument();
    fireEvent.click(pressed("Back to India"));
    expect(within(screen.getByRole("table")).queryByText("District A2")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Back to India" })).not.toBeInTheDocument();
  });

  it("carries the boundary credit from the geo README and the CC BY licence", async () => {
    await mount();
    const foot = document.querySelector(".spend-map-credit")!;
    expect(foot.textContent).toContain(CREDIT);
    expect(foot.textContent).toContain("CC BY 4.0");
  });

  it("switches the shade between share and amount, and the level between states and districts", async () => {
    await mount();
    const legend = () => document.querySelector(".spend-map-legend")!.textContent;
    expect(legend()).toContain("share of the funder's spend that year");
    fireEvent.click(pressed("Amount"));
    expect(view.props!.measure).toBe("amount");
    expect(legend()).toContain("₹ per state");
    expect([...document.querySelectorAll(".spend-map-ramp-labels span")].map((x) => x.textContent))
      .toEqual(["> 0", "10 L", "1 cr", "5 cr", "25 cr"]);
    fireEvent.click(pressed("Districts across India"));
    expect(view.props!.level).toBe("district");
    expect(legend()).toContain("₹ per district");
    expect([...document.querySelectorAll(".spend-map-ramp-labels span")].map((x) => x.textContent))
      .toEqual(["> 0", "1 L", "10 L", "1 cr", "5 cr"]);
    fireEvent.click(pressed("States"));
    expect(view.props!.level).toBe("state");
  });

  it("lists only the domains and themes in the rows, and a filter recomputes the panel", async () => {
    await mount();
    const domain = screen.getByRole("combobox", { name: "Domain" });
    expect(within(domain).getAllByRole("option").map((o) => o.textContent)).toEqual(["All domains", "Education", "Health", "Livelihoods"]);
    const theme = screen.getByRole("combobox", { name: "Theme" });
    expect(within(theme).getAllByRole("option").map((o) => o.textContent)).toEqual(["All themes", "Clinics", "Jobs", "Schools"]);
    fireEvent.change(domain, { target: { value: "health" } });
    expect(domain).toHaveAttribute("data-set", "true");
    expect(within(theme).getAllByRole("option").map((o) => o.textContent)).toEqual(["All themes", "Clinics"]);
    expect(view.props!.slice.total).toBe(50);
    const panel = document.querySelector(".spend-map-panel") as HTMLElement;
    expect(within(panel).queryByRole("button", { name: /State A/ })).not.toBeInTheDocument();
    expect(within(panel).getByRole("button", { name: /State B/ })).toHaveTextContent("100%");
  });

  it("drills into a state ranked below the panel's top six from its table button", async () => {
    const states = [1, 2, 3, 4, 5, 6, 7, 8];
    const many = states.map((n) => row({ state_lgd: n, state: `State ${n}`, district_lgd: n * 10, district: `District ${n}`, amount: 100 - n }));
    const geo = { type: "FeatureCollection", features: states.map((n) => ({ type: "Feature", properties: { lgd: n * 10, name: "D", st: n } })) };
    fetchMock.mockImplementation(async (url: string) => ({
      ok: true, json: async () => (url.includes("/geo/districts.geojson") ? geo : many),
    }));
    render(<SpendMapCard slug="example-foundation" />);
    await screen.findByRole("button", { name: "Pick State A on the map" });
    fireEvent.click(screen.getByRole("tab", { name: "Table" }));
    const table = screen.getByRole("table");
    expect(within(table).queryByText("District 8")).not.toBeInTheDocument();
    fireEvent.click(within(table).getByRole("button", { name: "State 8" }));
    expect(within(screen.getByRole("table")).getByText("District 8")).toBeInTheDocument();
    expect(within(screen.getByRole("table")).queryByRole("button", { name: /State/ })).not.toBeInTheDocument();
    expect(pressed("Back to India")).toBeInTheDocument();
  });

  it("keeps the table in the page for screen readers, and shows it in Table view", async () => {
    await mount();
    expect(document.querySelector(".sr-only table")).not.toBeNull();
    fireEvent.click(screen.getByRole("tab", { name: "Table" }));
    expect(screen.queryByRole("button", { name: "Pick State A on the map" })).not.toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(table.closest(".sr-only")).toBeNull();
    expect(within(table).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Place", "FY2023-24", "FY2024-25"]);
  });

  it("toggles full screen without the Fullscreen API, and Escape leaves it", async () => {
    await mount();
    const card = document.querySelector(".spend-map-card")!;
    fireEvent.click(pressed("Full screen"));
    expect(card).toHaveClass("full");
    expect(pressed("Exit full screen (Esc)")).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(card).not.toHaveClass("full");
    expect(pressed("Full screen")).toBeInTheDocument();
  });

  it("uses the Fullscreen API where allowed, and leaving it clears the full state", async () => {
    const request = vi.fn(() => Promise.resolve());
    Object.defineProperty(document, "fullscreenEnabled", { configurable: true, value: true });
    Object.defineProperty(HTMLElement.prototype, "requestFullscreen", { configurable: true, value: request });
    try {
      await mount();
      const card = document.querySelector(".spend-map-card")!;
      fireEvent.click(pressed("Full screen"));
      expect(request).toHaveBeenCalledTimes(1);
      expect(card).toHaveClass("full");
      const key = view.props!.fitKey;
      act(() => { document.dispatchEvent(new Event("fullscreenchange")); });
      expect(card).not.toHaveClass("full");
      expect(view.props!.fitKey).not.toBe(key);
    } finally {
      delete (document as unknown as Record<string, unknown>).fullscreenEnabled;
      delete (HTMLElement.prototype as unknown as Record<string, unknown>).requestFullscreen;
    }
  });

  it("says so when the map cannot load, and draws no map", async () => {
    spendOk = false;
    render(<SpendMapCard slug="example-foundation" />);
    expect(await screen.findByText("The map could not load.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Pick State A on the map" })).not.toBeInTheDocument();
  });
});
