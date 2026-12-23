# Frontend

Facts (routes, features, workspace views): `openwiki/architecture/frontend.md`; per feature also `ask-sangam.md`, `sangam-import-scout.md`, `funder-match.md`, `media-and-signals.md` in the same folder. Rules: `docs/ARCHITECTURE.md` §9.
For any UI change, read `docs/DESIGN_SYSTEM.md`.

```
frontend/
  app/             routes ONLY — pages, layouts, route handlers
  features/        one folder per screen: ask/ auth/ home/ ingest/ registry/ resources/ settings/ taxonomy/ terms/
  components/      ui/ (display primitives) · layout/ (site chrome)
  lib/             api/ (client, types, auth headers) · supabase/ · AgentProviders · useAgentChat · format.ts
```

**The frontend talks to the backend two ways.** Server components use
`frontend/lib/api/client.ts` (reads `AGENT_URL`, strips the `/agent` suffix to derive the REST
base). The chat UI posts to `/api/copilotkit/[[...slug]]/route.ts`, which proxies to the
backend's `/agent` over AG-UI. `AGENT_URL` therefore ends in `/agent` while
`NEXT_PUBLIC_API_URL` does not — the asymmetry is deliberate.

Frontend: `npm run lint` (ESLint, flat config in `frontend/eslint.config.mjs`), `npm test` (Vitest;
`npm run coverage` as CI runs it) and `npm run build`. `*.test.ts` run in node; `*.test.tsx` run in jsdom with
`frontend/tests/setup.ts` (jest-dom, mocked `next/navigation` and `next/link`), so a test that renders needs `.tsx`. Run the build before pushing — type errors surface there and never in
`next dev`.

## Look and feel

**Design changes start in the design system, and the design system never drifts from the
repo.** The Claude Design project "Sangam Design System v2" is the system of record for colours,
type, corners, spacing and component looks. Do not add a token, size or colour to `globals.css`
that the design system lacks — reuse one, or change the design system first. And **any PR that
changes a component in `frontend/components/`, the classes or tokens in `globals.css`, or a
screen the UI kit recreates (Home, Registry, profiles, Ask, Import) updates the design system in
the same PR** — its components, their `.d.ts`/`.prompt.md`, and the matching
`ui_kits/sangam-web/` page. `docs/DESIGN_SYSTEM.md` has the link, the file-by-file mapping and
the step-by-step sync; `.design-sync/NOTES.md` has what a sync agent needs to know (the
`/design-sync` converter does not fit this repo — sync by hand).

**Styles go in classes, not `style={{…}}`.** A look belongs in a named class in `globals.css`
(or a Tailwind utility), built from the design system's tokens, and mirrored in its
`tokens/base.css`. Inline styles can't carry hover, focus or media queries, can't be reused,
and can't be kept in step with the design system. An inline style needs a real reason: a value
computed at runtime (a progress width, a measured height, a per-row colour from data). Some
300 older ones remain; a PR that touches a component moves that component's styles to classes,
as `features/ask/components/Sidebar.tsx` and the `.rail-*` classes did.

**List pages share one pattern** (`frontend/components/ui/ListPage.tsx`): `BucketCards` (lean cards,
one always selected, dark sage), one `FilterRow` of dropdowns (dark sage once moved off their default),
a `SearchBox`, and `ListMore`/`useShowMore` for a list that grows as you scroll. Funder Match,
Proposals and Media & Signals use them; a new list page does too rather than its own pills or stats.

**Icons come from Lucide (`lucide-react`); never draw an SVG by hand.** Size, stroke and colour
are set by the `.icon` classes in `globals.css`, never as props: one stroke weight everywhere,
and the colour follows the surrounding text. Text-like marks stay as glyphs (⟨ ⟩ ✓ → ⌘↵), as
the design system's iconography page says.
