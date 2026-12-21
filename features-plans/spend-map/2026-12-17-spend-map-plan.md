# Funder Spend Map Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A card on a funder's Giving tab that maps its CSR spend by state and district, year by year (#626).

**Architecture:** One new read query over the profile's existing `csr_lines` CTE, served by its own route and fetched
when the card mounts. The card is client-only: pure functions in `shares.ts` turn rows into a year's slice, and
MapLibre (loaded with `next/dynamic`) colours static Bharat Atlas boundaries by feature state keyed on LGD code.

**Tech Stack:** FastAPI + psycopg (raw SQL), Pydantic; Next.js 16, React 19, `maplibre-gl@4.7.1`, Vitest, Playwright.

**Spec:** `features-plans/spend-map/2026-12-17-spend-map-design.md`. Mock (synthetic data, the visual reference):
https://claude.ai/artifact/7Eqhq5bwvyfwEXfqnPfVv7

## Global Constraints

- Public repo: no real funder or NGO names, CSVs or Drive links in tests, fixtures, docs or commits.
- Shade steps, the same for every funder: share — states `[0.02, 0.05, 0.10, 0.25]`, districts `[0.005, 0.01, 0.025, 0.05]`;
  amount — states `[1e6, 1e7, 5e7, 2.5e8]`, districts `[1e5, 1e6, 1e7, 5e7]`. Bucket 0 = no spend, 1–5 above.
- Colours: buckets 1–5 = `--color-accent-2-200`, `-300`, `-500`, `-700`, `-900`. No new tokens.
- A share's denominator is the slice's whole total, PAN India and no place included; the hover's second figure divides
  by `total − pan_india − none`.
- Spend recorded only at state level is never spread over districts.
- Styles in `globals.css` classes, not `style={{…}}` (a computed fill is the exception). Lucide icons only.
- Comments one or two lines. No file over 800 lines. No dead code. Unit tests never touch a database.
- No commit or push without the author's sign-off (`CLAUDE.md`, "Before opening a pull request").

## Review Focus

1. A funder whose only placed lines are research lines in a non-MCA year: the card shows, and that year's slice is
   mostly "no place given" without dividing by zero. → Task 3 test `a year with nothing placed shows no shade`.
2. A district row whose LGD code has no polygon (the two uncoded districts, or a district newer than the boundary
   set): counted under its state's "state only". → Task 3 test `a district with no polygon counts under its state`.
3. A filter that leaves a year empty: total 0, every place bucket 0, the panel reads ₹0, no `NaN%`. → Task 3 test
   `an empty slice formats as zero`.
4. Full screen at 1280×720: the whole map and legend fit with no overflow, and exit restores the card. → Task 7
   Playwright check.
5. A large funder's payload: thousands of rows must not stall the tab. → Task 2 step measuring the largest
   local funder's response size (budget 1 MB uncompressed; over it, the rows drop `state`/`district` names and the
   frontend reads names from the boundary files).

---

### Task 1: Boundary files, after the licence check

**Files:**
- Create: `frontend/public/geo/states.geojson`, `frontend/public/geo/districts.geojson`, `frontend/public/geo/README.md`
- Test: `frontend/features/registry/profile/spend-map/__tests__/boundaries.test.ts`

**Interfaces:**
- Produces: two GeoJSON FeatureCollections. Every state feature has `properties: { lgd: number, name: string }`;
  every district feature `{ lgd: number, name: string, st: number }` (`st` = its state's LGD). Served at
  `/geo/states.geojson` and `/geo/districts.geojson`.

- [ ] **Step 1: Confirm the licence and the outline.** On bharatlas.com, find the licence for the state and district
  boundary sets and whether the national outline is India's official one (Survey of India). Write the source URL, the
  dataset version, the licence and the credit line into `frontend/public/geo/README.md`. **Stop and ask the author if
  the licence is not CC0 or CC BY 4.0, or the outline is not the official one.**
- [ ] **Step 2: Write the failing test** `boundaries.test.ts` (node env), reading the files with `fs`:

```ts
it("every state has a unique LGD code and a name", () => { /* 36 features; lgd unique integers; name non-empty */ });
it("every district has a unique LGD code, a name and its state's code", () => {
  /* >= 780 features; lgd unique; every st is a state lgd from states.geojson */ });
it("the district file stays under 1.5 MB gzipped", () => { /* zlib.gzipSync(buf).length < 1.5e6 */ });
```

- [ ] **Step 3: Run it.** `cd frontend && npx vitest run features/registry/profile/spend-map/__tests__/boundaries.test.ts`
  Expected: FAIL, files missing.
- [ ] **Step 4: Build the files.** Download the two sets; with `npx mapshaper` simplify (`-simplify 8% keep-shapes`),
  keep only the three properties under the names above (`-rename-fields`, `-filter-fields`), `precision=0.0001`, write
  GeoJSON. Put the exact mapshaper commands in the README so the files can be rebuilt.
- [ ] **Step 5: Run the test.** Expected: PASS.
- [ ] **Step 6: Commit** `feat(registry): state and district boundaries for the spend map, from Bharat Atlas`.

### Task 2: The spend-map rows, their route, and the card's gate

**Files:**
- Modify: `backend/app/repositories/profile_facts.py` (new `_SPEND_MAP`, `_PLACED_SPEND`, `spend_map()`, one key in `funder_facts`)
- Modify: `backend/app/schemas/profiles.py` (`SpendMapRow`; `has_placed_spend` on `FunderFacts`)
- Modify: `backend/app/api/routes/profiles.py` (new route)
- Test: `backend/tests/test_profile_facts_sql.py`, `backend/tests/test_profiles.py`

**Interfaces:**
- Produces: `GET /api/funders/{slug_or_id}/spend-map` → `list[SpendMapRow]`, 404 when the funder is unknown, gated by
  `UserDep` like the profile.
- `SpendMapRow`: `fiscal_year: str`, `place: Literal["district", "state", "pan_india", "none"]`,
  `state_lgd: int | None`, `state: str | None`, `district_lgd: int | None`, `district: str | None`,
  `domain: str | None` (domain tag code), `theme: str | None` (theme label, a sub-theme rolled up to its theme as
  `_THEME_SPEND` does), `amount: float`.
- `async def spend_map(pool, slug_or_id: str) -> list[SpendMapRow] | None` in `profile_facts.py`.
- `FunderFacts.has_placed_spend: bool = False` — true when any `csr_lines` row has `state_location_id`.

- [ ] **Step 1: Write the failing SQL test** in `test_profile_facts_sql.py`, `test_spend_map_places_each_line_once`,
  in the style of `test_domain_shares_and_top_themes_read_public_spend_lines_only`. Insert one funder and these
  `mca_csr` lines for FY2023-24 (look up a real state and one of its districts from `locations` by kind, and India by
  kind `country`): 100 with state + district; 50 with state only; 30 with `location_id` = India; 20 with no place. Add a
  private line (500) and an IATI line (7000). Assert:

```python
rows = await repo.spend_map(pool, f"fd-{t}")
got = sorted((r.place, r.amount) for r in rows)
assert got == [("district", 100), ("none", 20), ("pan_india", 30), ("state", 50)]
district = next(r for r in rows if r.place == "district")
assert district.state_lgd == state_lgd and district.district_lgd == district_lgd and district.district
assert (await repo.funder_facts(pool, pool, f"fd-{t}")).has_placed_spend is True
assert await repo.spend_map(pool, "no-such-funder") is None
```

- [ ] **Step 2: Write the failing route test** in `test_profiles.py`: monkeypatch `profile_facts.spend_map`; a list
  comes back as JSON rows, and `None` gives 404.
- [ ] **Step 3: Run both.** `cd backend && pytest tests/test_profiles.py -k spend_map` → FAIL (no route);
  `pytest tests/test_profile_facts_sql.py -k spend_map` → FAIL (no function) with compose Postgres up.
- [ ] **Step 4: Implement.** `_SPEND_MAP` is `WITH {_CSR_LINES}` joined to `locations` for the state and for
  `location_id`; `place` is `district` when `location_id`'s kind is `district`, `pan_india` when it is `country`,
  `state` when only a state is known, else `none`; grouped by `fiscal_year, place, state, district, domain, theme`,
  ordered by `fiscal_year`. `_PLACED_SPEND` is `WITH {_CSR_LINES} SELECT EXISTS (… state_location_id IS NOT NULL)`.
  `spend_map` looks the funder up with `_FUNDER` and returns `None` when absent. Route in `profiles.py`, summary
  "A funder's CSR spend by place and year, for the spend map".
- [ ] **Step 5: Run both again.** Expected: PASS. Then `pytest -m "not integration"` and `ruff check .`: clean.
- [ ] **Step 6: Measure.** Locally (`ENV=local`, seeded), call the route for the funder with the most `mca_csr` lines and
  note the response size in the PR body; apply Review Focus 5 if over 1 MB.
- [ ] **Step 7: Commit** `feat(registry): a funder's CSR spend by place and year, for the spend map`.

### Task 3: Frontend types and the pure slice

**Files:**
- Modify: `frontend/lib/api/types.ts` (`SpendMapRow`, `has_placed_spend` on `FunderProfile`)
- Create: `frontend/features/registry/profile/spend-map/shares.ts`
- Test: `frontend/features/registry/profile/spend-map/__tests__/shares.test.ts`

**Interfaces:**
- Consumes: Task 2's row shape.
- Produces (all exported from `shares.ts`):
  - `type Level = "state" | "district"`, `type Measure = "share" | "amount"`
  - `SHARE_STEPS`, `AMOUNT_STEPS`: `Record<Level, number[]>` with the Global Constraints values.
  - `filterRows(rows: SpendMapRow[], f: { domain: string | null; theme: string | null }): SpendMapRow[]`
  - `fiscalYears(rows: SpendMapRow[]): string[]` — sorted ascending, distinct.
  - `type Slice = { total: number; pan: number; none: number; stateOnly: number; inDistricts: number;
    states: Map<number, { name: string; amount: number; stateOnly: number }>;
    districts: Map<number, { name: string; state: number; amount: number }> }`
  - `slice(rows: SpendMapRow[], years: string[], polygons: Set<number>): Slice` — `polygons` is the district LGDs
    in `districts.geojson`; a `district` row whose LGD is not in it adds to its state's `stateOnly`.
  - `bucket(value: number, total: number, measure: Measure, level: Level): 0 | 1 | 2 | 3 | 4 | 5` —
    0 when value is 0, else `1 + count of steps <= x`, x = value/total for share (total 0 → 0), value for amount.
  - `pct(v: number, total: number): string` — `≥10%` whole, `≥1%` one decimal, `>0` `"<1%"`, else `"0%"`; total 0 → `"0%"`.
  - `yearsFunded(rows: SpendMapRow[], lgd: number, level: Level): number`
  - `tipLines(o: { name: string; value: number; slice: Slice; span: string; funded: number; of: number;
    level: Level }): string[]`

- [ ] **Step 1: Write the failing tests** with synthetic rows (no real names):

```ts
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
it("splits a year into districts, state only, PAN India and no place", () => {
  /* rows 100 district, 50 state, 30 pan_india, 20 none → total 200, inDistricts 100, stateOnly 50, pan 30, none 20 */
});
it("adds up the years from the first to the chosen one", () => { /* slice(rows, ["FY2023-24","FY2024-25"], …).total */ });
it("a district with no polygon counts under its state", () => { /* states.get(s).stateOnly includes it; districts lacks it */ });
it("a year with nothing placed shows no shade", () => { /* only "none" rows → states empty; bucket(0, total, …) 0 */ });
it("an empty slice formats as zero", () => { expect(pct(0, 0)).toBe("0%"); expect(bucket(5, 0, "share", "state")).toBe(0); });
it("filters by domain and theme", () => { /* filterRows keeps only matching rows; null keeps all */ });
it("counts the years a place was funded", () => { /* yearsFunded */ });
it("writes the hover lines", () => {
  expect(tipLines({ name: "State A", value: 1.6e7, slice: s /* total 1e9, pan 2e8, none 1e8 */, span: "FY24-25",
    funded: 11, of: 11, level: "state" })).toEqual([
    "State A",
    "₹1.6 crore · 1.6% of the funder's spend in FY24-25",
    "2.3% of the spend that is not PAN India or no place given",
    "Funded in 11 of 11 years · click for districts",
  ]);
});
```

  (Rupees format through the existing `inr` in `../shared`; if its output differs from `₹1.6 crore`, match `inr`, not
  the test.) For districts the last line has no `· click for districts`.
- [ ] **Step 2: Run.** `cd frontend && npx vitest run features/registry/profile/spend-map` → FAIL.
- [ ] **Step 3: Implement** `shares.ts` and the two type additions.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(registry): the spend map's slice, steps and hover text`.

### Task 4: Panel and table

**Files:**
- Create: `frontend/features/registry/profile/spend-map/SpendPanel.tsx`, `.../spend-map/SpendTable.tsx`
- Test: `.../spend-map/__tests__/SpendPanel.test.tsx`

**Interfaces:**
- Consumes: `Slice`, `pct`, `inr`.
- Produces: `SpendPanel({ slice, drill, onPick }: { slice: Slice; drill: number | null; onPick: (stateLgd: number) => void })`
  and `SpendTable({ rows, years }: { rows: SpendMapRow[]; years: string[] })`.

- [ ] **Step 1: Write the failing tests.** Panel: group headings in this order — "On the map", "Down to a district",
  "State only, no district", "Not on the map", "PAN India", "No place given" — each with its amount and share; then
  "Top states" by amount, each a button that calls `onPick(lgd)`. Drilled into a state, the top list is that state's
  districts and its state-only line. Table: one row per state (districts nested under the drilled state), one column per
  year, plus rows for PAN India and No place given.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(registry): the spend map's panel and table`.

### Task 5: The map

**Files:**
- Modify: `frontend/package.json` (`maplibre-gl` pinned `4.7.1`)
- Create: `frontend/features/registry/profile/spend-map/SpendMapView.tsx`
- Test: `.../spend-map/__tests__/SpendMapView.test.tsx` (mocks `maplibre-gl`)

**Interfaces:**
- Consumes: Task 1's files, `Slice`, `bucket`, `tipLines`.
- Produces: `default export function SpendMapView(props: { slice: Slice; measure: Measure; level: Level; drill: number | null;
  onDrill: (lgd: number | null) => void; tip: (lgd: number, level: Level) => string[]; fitKey: string })`
  — default export so the card can `dynamic(() => import("./SpendMapView"), { ssr: false })`. A change of `fitKey`
  refits (to India `[[68, 6.5], [97.5, 37.2]]`, or to the drilled state's bounds) after `map.resize()`.

- [ ] **Step 1: Write the failing test** with `vi.mock("maplibre-gl")` recording calls: on load it adds sources `states`
  and `districts` with `promoteId: "lgd"`; a new slice calls `setFeatureState({ source, id: lgd }, { b })` with the
  bucket; a click on a state calls `onDrill(lgd)`; `scrollZoom` is enabled only with Ctrl/⌘ (cooperative gestures on).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** No basemap (`style: { version: 8, sources: {}, layers: [] }`); a fill layer per source
  whose colour is a `match` on `["feature-state", "b"]` reading the five accent-2 tokens from `getComputedStyle`;
  district layer filtered to `st == drill` when drilled, all districts when `level === "district"` and not drilled;
  tooltip from `tip()` on hover.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(registry): the spend map, drawn with MapLibre`.

### Task 6: The card on Giving

**Files:**
- Create: `frontend/features/registry/profile/spend-map/SpendMapCard.tsx`
- Modify: `frontend/features/registry/profile/FunderGiving.tsx`, `FunderProfileTabs.tsx` (pass `slug`, `hasPlacedSpend`)
- Test: `.../spend-map/__tests__/SpendMapCard.test.tsx`, `features/registry/profile/__tests__/GivingCharts.test.tsx`

**Interfaces:**
- Consumes: everything above; `ViewSwitch`/`useView` from `../GivingCharts`; `Card` from `../shared`; `authHeaders`.
- Produces: `SpendMapCard({ slug }: { slug: string })`, rendered in `FunderGiving` after "Where the money went" only
  when `hasPlacedSpend`.

- [ ] **Step 1: Write the failing tests** (fetch mocked, `SpendMapView` mocked):
  - kicker "Where the money was spent"; fetches `/api/funders/{slug}/spend-map` once;
  - the timeline shows the latest year first-selected; Play steps through years and stops at the last;
  - "Add up the years" makes the span first-year → chosen year;
  - picking a state (map or panel) drills in and shows a "Back to India" button, which returns to India;
  - the footer carries the boundary credit line from `public/geo/README.md` when the licence is CC BY;
  - "Share" / "Amount" switch changes the legend text; "States" / "Districts across India" switch sets `level`;
  - domain and theme dropdowns list only values present in the rows and recompute the panel;
  - the Table view shows `SpendTable`; in Map view the table stays in the page inside `.sr-only`;
  - the full-screen button has `aria-label` "Full screen", toggles `.full` on the card, then reads
    "Exit full screen (Esc)"; Escape exits;
  - a failed fetch shows `Empty` "The map could not load." and no map;
  - `FunderGiving` with `hasPlacedSpend={false}` renders no map card.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Full screen: `requestFullscreen` on the card when `document.fullscreenEnabled`, else the
  `.full` class alone; on either, bump `fitKey`. Lucide `Maximize2` / `Minimize2`. Play advances one year every 900 ms.
- [ ] **Step 4: Run** the profile tests and `npm run lint`. Expected: PASS, clean.
- [ ] **Step 5: Commit** `feat(registry): the spend map card on a funder's Giving tab`.

### Task 7: Styles, design system, end-to-end check, docs

**Files:**
- Modify: `frontend/app/globals.css` (`.spend-map-*` classes, from the mock's `.stage`, `.mapbox`, `.panel`, `.legend`,
  `.fs`, `.card.full` rules, rebuilt on existing tokens)
- Modify: "Sangam Design System v2" (`ui_kits/sangam-web/` profile page and `tokens/base.css` if classes mirror there)
- Modify: `docs/CHANGELOG.md` (one line under Registry), `docs/ARCHITECTURE.md` (one line: the map reads `csr_lines`
  and LGD boundaries; a district without a polygon counts under its state)

- [ ] **Step 1: Move every remaining layout style into the classes**; no `style={{…}}` except computed values.
- [ ] **Step 2: Playwright check** (scratchpad script, as the mock's `check/fs.mjs`): on a local funder profile's Giving
  tab at 1280×720, 1400×860 and 1920×1080, enter full screen: `scrollWidth - clientWidth == 0`, the legend's rect inside
  the viewport, exit restores the card, no console errors.
- [ ] **Step 3: Run everything.** `cd frontend && npm test && npm run lint && npm run build`; `cd backend && pytest -m "not integration" && ruff check .`.
  Expected: all green.
- [ ] **Step 4: Sync the design system** per `docs/DESIGN_SYSTEM.md` and `.design-sync/NOTES.md` (Artifact publish).
- [ ] **Step 5: Commit** `feat(registry): spend map styles, docs and design-system sync`.
