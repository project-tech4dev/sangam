# A funder's Giving tab: CSR by year as a chart, and where the money went

A funder's profile, Giving tab, draws two charts. Each card switches between **Chart** and **Table**; the table holds the
same figures and is what a screen reader and a print read.

1. **CSR by year.** A bar for what was spent and a tick for what the law asked (2% of average net profit), from the
   statutory CSR reports (`funder_csr_years`). A year with the obligation on file but no spend read says "not read",
   never an empty bar that looks like zero.
2. **Where the money went.** Each of the latest five years' CSR spend lines split by domain (Education, Livelihoods,
   Others, Environment, Health, and Not classified), as shares of that year. Below it, the top themes over those years,
   each as a share of all spend in them, with its amount and the years it appears in.

The code is `frontend/features/registry/profile/GivingCharts.tsx` (Recharts) and, for the data,
`_DOMAIN_SPEND` / `_THEME_SPEND` in `backend/app/repositories/profile_facts.py` (`FunderFacts.domain_spend`,
`theme_spend`).

## Why shares, not amounts, for domains

A year's project-wise spend lines need not add up to the annual report's own total: lines can repeat a multi-year
project or carry ongoing amounts. Drawn as amounts, the domain card and "CSR by year" would show two totals for one
year. As shares, each bar answers "what did it spend on?" and never contradicts "did it spend what it owed?". Amounts
stay in the tooltip and the table. CSR by year keeps amounts, since its question needs them.

## Which lines count

- **CSR spend lines only, one source a year.** A year's MCA filing lines when it has any, else research lines. Two
  sources' lines for one year describe the same money under different project names and would count it twice; 2,931
  funder-years held both when this was built.
- **No IATI lines.** They hold loans, equity and worldwide project totals (₹7.2 lakh crore across 121 funders), not
  CSR spend; `_INDIA_MONEY` reads them with its own filters.
- **Public, non-duplicate lines** (`is_public`, `duplicate_of IS NULL`), read on the caller's RLS pool like the rest of
  the profile.
- **A line with no domain is "Not classified"**, shown hatched and never spread across the domains. "Others" is a real
  domain (a line whose project name maps to none of the four), and across all funders it is the largest; improving it
  is a data task, not a chart one.
- **A theme is one row per theme tag**, its sub-themes' lines counted under it and placed under its domain in the
  taxonomy, so one theme never splits into two rows and two themes with the same label never merge.

## Design

- **Colours.** Five domain hues in a fixed stack order, chosen to sit beside Sangam's sage and clay and checked with
  the data-viz validator: lightness band, chroma floor, adjacent colour-blind separation (ΔE ≥ 8), normal-vision
  separation (≥ 15) and contrast against the surface (≥ 3:1). They are tokens (`--chart-*` in `globals.css`), and every
  mark is coloured by a class, never inline. Text stays in the text tokens.
- **Marks.** Bars with 4px rounded tops and a 2px surface gap between stacked segments; a share of 12% or more is
  printed inside its segment; a legend for the domains; one Y axis.
- **The obligation tick** is drawn as a bar's shape on a hidden second X axis, so it is always as wide as its year's
  bar, whatever the screen.
- **Narrow screens** (plot under 480px) show the latest four CSR years and label years "24-25", so labels and "not read"
  never collide.

## Not in this

- **The map and timeline** belong in the Reach tab, replacing "Where its projects are": districts shaded by spend
  (joined on LGD codes), a year slider, and a table of the same figures. MapLibre GL is the likely library; Indian maps
  must show the official boundaries.
- **The design system.** The `--chart-*` tokens and `.chart-*` classes are new and are not yet in Sangam Design System
  v2; they are to be added in a later sync.
