# Design sync notes

Read `docs/DESIGN_SYSTEM.md` first; it has the mapping tables and the step-by-step procedure.

- **Target:** the artifact "Sangam Design System v2", https://claude.ai/artifact/DbvyXkhouc8YSvr3tfEE55
  (type "Design System"). The Claude Design project it came from (`3b0e9aeb…`, still in `config.json`)
  and the older "Sangam Design System" (`aeaa7276…`) are no longer written to.
- **Publishing:** the `Artifact` tool, `url` = the artifact, `root` = a scratch folder holding the files at
  their served paths (`project/tokens/...`, `project/ui_kits/sangam-web/...`), `file_path` = any one of
  them, `files` = each changed path with its `contentType`. Files left out are kept. A publish refused
  for a newer version hands back the live one: re-apply onto it.
- **Write access is V's to grant**: the artifact is shared with specific people.
- **Do not run the `/design-sync` converter.** It builds a design system from a compiled
  component package (`dist/` + `.d.ts`) and replaces the project's components wholesale. Sangam
  has no package: most of its look is the classes in `frontend/app/globals.css`, and `Nav`,
  `AnswerCard`, `ScoreCard` and `UserMenu` need Next, Supabase or the live API. The project is
  hand-authored — plain-JSX reference components with inline styles over the tokens — and the
  UI-kit pages are written against that API. Sync by hand, file by file.
- **Layout is flat, not the converter's:** `components/<group>/<Name>.{jsx,d.ts,prompt.md}` with
  one `<group>.card.html` per group (`dialog.card.html` is a second surfaces card). Every card
  and UI-kit page starts with a `<!-- @dsCard group="…" -->` line.
- **Don't write `_ds_bundle.js`, `_ds_manifest.json`, `_adherence.oxlintrc.json` or
  `_ds_sync.json`.** UI-kit pages load their `.jsx` through Babel, so a kit change shows on publish.
  A component `.jsx` change does **not** rebuild `_ds_bundle.js`: on 23 Dec 2026 it still lacked `ArticleCard`,
  published on 10 Dec. A page that uses a component missing from the bundle renders blank, so load its source
  in the page, as `forms.card.html`, `index.html` and `import.html` do for `OrgPicker`.
- **Bundle global:** `window.SangamDesignSystemV2_3b0e9a` (Claude Design derives it from the
  project name and id). Every card and UI-kit page reads the components from it.
- **Fonts:** `fonts/PublicSans-*.woff2` come from `@fontsource/public-sans` (npm), latin and
  latin-ext, 400/500/600/700 and 400 italic. The app itself loads Public Sans via `next/font`.
- **Values come from the repo, not from rules of thumb:** read the repo component behind each
  design-system file before snapping a size or radius.

## Re-sync risks

- No render check runs (the converter's `package-validate` only applies to its own layout).
  Verification is opening the project, then the cards you touched and
  `ui_kits/sangam-web/index.html`, or rendering the kit locally (below) before uploading.
- **Render the kit locally with Playwright** (done 22 Oct 2026): fetch `index.html`, `styles.css`, `tokens/*`
  and the kit's `.jsx` into one folder, serve it, and open `index.html` with `window.SANGAM_START_ROUTE`
  (`home`, `ask`, `import`) and `window.SANGAM_START_USER` set by an init script. `get_file` stops at
  256 KiB, which cuts `_ds_bundle.js` short: keep its component modules (they end at `Hero.jsx`'s), close
  it with `Object.assign(__ds_ns, __ds_scope); })();`, and take `data.js` / `importData.js` from their
  modules inside it. The woff2 files can come from Google Fonts for a local check.
- **Subagents may lack the Artifact tool.** One that recreates a screen writes local files only; fetch what it
  needs and upload its work yourself.
- **The app's workspace is behind Supabase sign-in**, so a headless check of `localhost:3000/ask` sees
  the signed-out preview. Compare the kit with the app's CSS rules instead.
- Off-scale values that remain on purpose: `EntityMark` sizes its initials at `size × 0.34`;
  `tweaks-panel.jsx` is a Claude Design scaffold with its own literal sizes.
