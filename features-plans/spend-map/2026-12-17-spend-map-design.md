# Funder spend map: design

Issue #626. Mock signed off 2026-12-17: https://claude.ai/artifact/7Eqhq5bwvyfwEXfqnPfVv7 (synthetic data).

## Intent

A fundraiser looking at a funder wants to know *where* it spends and whether that has changed. Today the
Giving tab answers "how much" (CSR by year) and "on what" (domain shares), and Reach lists footprint states,
but nothing shows the place of the money over time. The map shows a funder's CSR spend by state and
district, year by year, so "does this funder spend in my district, and is that growing?" is answered at a glance.

## Goals

- A choropleth of India on the funder's Giving tab: states, click a state for its districts.
- One fiscal year at a time, with a timeline to step or play through the years, and a cumulative view.
- Spend that has no place on the map (PAN India, no place given) is visible beside it, never silently dropped.
- The same figures as a table, for screen readers and for people who want numbers.
- Domain and theme filters that recompute the map, the panel and the table.

## Non-goals (v1)

- A Schedule VII clause filter (domain and theme are in v1).
- Comparing two funders on one map, or an organisation's own footprint overlaid.
- A basemap (roads, terrain, city labels).
- IATI spend lines: they carry no place and are not CSR.

## Anti-goals

- A map that implies precision the data lacks: a state shaded from one PAN India line, or a district coloured
  when the filing only named the state.
- Shades that mean different things on different funders. A darker state must always mean a larger share.
- A heavy page: the map library and boundaries must not load for anyone who does not open Giving.

## Constraints

- Public repo: no real funder names in tests, fixtures or docs.
- Design system is the record for colours and type; new tokens go into "Sangam Design System v2" first.
- Lucide icons only; styles in classes, not `style={{…}}` (a computed fill or width is the exception).
- Profiles show catalog data only: no "held"/"gap" chips.
- Files under 800 lines (R4); no dead code (R6).

## Approaches

**Rendering.** (a) MapLibre GL with no basemap, (b) SVG paths drawn with d3-geo, (c) a pre-rendered
image per year. Picked **(a) MapLibre**: drilling into 700+ districts with hover and smooth recolouring per
year is what it is built for, colours change through feature state without re-drawing geometry, and it keeps
working if a basemap or a second layer is wanted later. Cost: ~220 KB gzipped, so it is loaded only when the
card mounts (`next/dynamic`, `ssr: false`). (b) was close for states alone but gets slow and fiddly at district
level; (c) has no hover or drill-down.

**Shading.** (A) a place's share of the funder's *whole* yearly CSR spend, PAN India and no-place included,
or (B) its share of only the spend that has a place. Picked **(A)**: it never overstates a place, and the
same steps mean the same thing on every funder. B's figure is kept as the second line of the hover.

## Decisions (as signed off in the mock)

- **Shade = share of the year's total CSR spend**, fixed steps, the same for every funder:
  states 2%, 5%, 10%, 25%; districts 0.5%, 1%, 2.5%, 5%. Five buckets plus "none". An **Amount** toggle
  shades by rupees instead, also fixed for every funder so two funders compare directly: states ₹10 lakh,
  ₹1 crore, ₹5 crore, ₹25 crore; districts ₹1 lakh, ₹10 lakh, ₹1 crore, ₹5 crore.
- **Colours**: the existing `--color-accent-2-200/300/500/700/900` ramp, no new tokens.
- **Filters**: domain and theme dropdowns (the `FilterRow` look, dark sage once moved). They change the
  numbers only: the map, panel and table recompute, and the share is of the filtered total.
- **Hover**: place name; `₹x · y% of the funder's spend in FYxx-yy`; `z% of the spend that is not PAN India or
  no place given` (denominator: total − PAN India − no place); `Funded in n of m years · click for districts`.
- **Panel beside the map**, in this order: *On the map* (down to a district; state only, no district),
  *Not on the map* (PAN India; no place given), then the top states by amount.
- **Drill-down**: clicking a state (or its name in the panel) fits to it and shows its districts; a back
  control returns to India. Spend recorded only at state level is listed under the state, never spread over
  its districts. A **States / Districts across India** switch shows every district nationally.
- **Timeline**: one fiscal year at a time, step or play. **"Add up the years"** shows the running total
  from the first year on record to the chosen year; shares and "n of m years" use that span.
- **Zoom**: no scroll-zoom unless Ctrl/⌘ is held, so the page still scrolls.
- **Full screen**: an icon-only round button (Lucide `maximize-2` / `minimize-2`), title "Full screen" /
  "Exit full screen (Esc)". Fullscreen API where allowed, else a fixed overlay. The card becomes a flex
  column that fits the window; the map refits to India or the drilled state after each toggle.
- **Chart / Table** switch, the same `ViewSwitch` and sr-only table pattern as "Where the money went".
- **Placement**: a card on the Giving tab after "Where the money went", shown only when the funder has
  at least one CSR line with a state.

## Data (checked against production, aggregates only)

`funder_activity` kind `spend` already has what the map needs: `fiscal_year`, `amount`,
`state_location_id`, and `location_id` (a district, or India itself for PAN India lines). All 36 states and
784 of 786 districts in `locations` carry an LGD code. Of MCA CSR spend by amount: 68.8% names a state,
42.1% a district, 31.0% is PAN India, 0.2% has no place. Research lines are 94% without a place and IATI
lines 100%, so they sit almost entirely in "no place given".

**Which lines** (my call): exactly `_CSR_LINES`, the set "Where the money went" already uses: MCA lines, and
research lines only for a year with no MCA filing. Such a year shows on the timeline with most of its spend
under "no place given", which is honest, and the map's yearly totals match the domain chart. The card shows
when at least one of those lines has a state.

## Backend shape (small)

Mostly frontend work. The backend adds:

1. **One query** in `repositories/profile_facts.py` over the existing `_CSR_LINES` CTE (same public,
   non-duplicate, dated, MCA-first rules), grouped by `fiscal_year`, state LGD, district LGD, and a bucket
   for PAN India / no place, plus domain code and theme (as `_THEME_SPEND` rolls sub-themes up) for the
   filters. Rows: `{fiscal_year, state_lgd, district_lgd, place: "district"|"state"|"pan_india"|"none", domain, theme, amount}`.
2. **A separate route** `GET /api/funders/{slug}/spend-map`, fetched when the card mounts, rather than a
   field on the profile: a large funder has thousands of district-year rows, which the profile payload should
   not carry for everyone. Schema in `schemas/`, type in `frontend/lib/api/types.ts`. Same public-read RLS
   as the profile.
3. **Boundaries**: simplified state and district outlines keyed by LGD code, shipped as static files under
   `frontend/public/geo/` (target under ~1.5 MB for districts, gzipped). **Source: Bharat Atlas**
   (bharatlas.com), decided 2026-12-17: it is keyed by the same LGD codes `locations` holds. The plan's
   first task confirms its licence (CC0 / CC BY 4.0 expected; credit in the card's footer if CC BY) and that
   its national outline is India's official one, before any map code is written. A district in `locations`
   with no polygon is counted under its state.

## What's left to the builder

- Component split inside `features/registry/profile/` (map, panel, timeline, table), keeping each file small.
- The Amount toggle's step rule; the play speed; easing.
- How the two districts without an LGD code, and any line whose district has no polygon, are shown
  (counted under "state only, no district" is the natural fallback).
- Testing approach: pure functions (bucketing, shares, panel groups) unit-tested in node; MapLibre mocked in
  jsdom; one Playwright check of full screen at 1280×720.
