---
type: architecture
title: Frontend
description: How the Next.js app in frontend/ is laid out, how screens live in the address bar (URL state hooks), how it reaches the backend (server-component REST versus the CopilotKit/AG-UI chat proxy and its route and thread-owner gate), how the Ask workspace (sidebar, All Chats, answer citations and the cited-index lookup, plain-words step labels, Remember cards, free-question limit, the now-empty coming-soon gate, Funder Match, RFP Watch and the five-step server-backed Proposals view), home page, navbar and Resources (methodology, taxonomy, Tech4Dev articles), Import/Scout (role-gated tasks, approval cards, staff change checks) and registry screens (server-paged list, profiles with Giving, Partners and the spend map) work, the Settings memory card, markdown rendering, and the auth, caching, testing and design rules that govern it.
tags: [frontend, nextjs, copilotkit, ag-ui, url-state, ask-workspace, citations, step-labels, ask-memory, markdown, sidebar, coming-soon, funder-match, rfp-watch, home-page, resources, articles, registry-profiles, spend-map, proposals, scout, supabase-auth, design-system, vitest]
sources:
  - id: openwiki-source-2dc2262235c0fa8bd81f1205
    resource: repo://backend/app/api/routes/profiles.py
  - id: openwiki-source-e962a60de608d42004eac41b
    resource: repo://backend/app/api/routes/registry.py
  - id: openwiki-source-424eb6e9128a678a28e6d5ca
    resource: repo://backend/app/api/routes/threads.py
  - id: openwiki-source-75dfe6dd359f71f41900608d
    resource: repo://backend/app/repositories/registry.py
  - id: openwiki-source-3a1ba64c8c007888274945aa
    resource: repo://backend/tests/test_tool_labels.py
  - id: openwiki-source-a2371d6362e5db4bc834ad03
    resource: repo://CLAUDE.md
  - id: openwiki-source-b79fbbd921df689b4bbdc82f
    resource: repo://docker-compose.yml
  - id: openwiki-source-e8e61d605125cac4d909755e
    resource: repo://docs/ARCHITECTURE.md
  - id: openwiki-source-88fdf568b0f25b1d21f041da
    resource: repo://docs/CHANGELOG.md
  - id: openwiki-source-7164e8c3090e91d412ae129e
    resource: repo://docs/DESIGN_SYSTEM.md
  - id: openwiki-source-abde02372fc231c2e51b3965
    resource: repo://docs/features/2026-10-11-drop-copilotkit.md
  - id: openwiki-source-f84363c621a4edc6d5d59da3
    resource: repo://frontend/app/(agent)/ask/page.tsx
  - id: openwiki-source-6ff4467947fe927166d7dd36
    resource: repo://frontend/app/(agent)/import/check/%5Bslug%5D/page.tsx
  - id: openwiki-source-303dd07ac803119a7ba0c97a
    resource: repo://frontend/app/(agent)/import/page.tsx
  - id: openwiki-source-e2b923750735c644bf0f22f5
    resource: repo://frontend/app/api/copilotkit/%5B%5B...slug%5D%5D/route.ts
  - id: openwiki-source-9d51502f630f736efd19aaac
    resource: repo://frontend/app/auth/callback/route.ts
  - id: openwiki-source-818e6dd74925cde5ad25313d
    resource: repo://frontend/app/funders/page.tsx
  - id: openwiki-source-c9293c6315710ae53851f90d
    resource: repo://frontend/app/globals.css
  - id: openwiki-source-d43949c7c2fe932f5db5271d
    resource: repo://frontend/app/methodology/page.tsx
  - id: openwiki-source-591105b8befabaaf027979cf
    resource: repo://frontend/app/orgs/page.tsx
  - id: openwiki-source-8c042cb3c17efe62134801ac
    resource: repo://frontend/app/page.tsx
  - id: openwiki-source-f0ebef983c08ce3e6f45dd10
    resource: repo://frontend/app/privacy/page.tsx
  - id: openwiki-source-c8af3fe6387756d6a6a90d2e
    resource: repo://frontend/app/registry/%5Bslug%5D/brief/page.tsx
  - id: openwiki-source-518d61c9800d7c96d527a889
    resource: repo://frontend/app/registry/%5Bslug%5D/page.tsx
  - id: openwiki-source-b61250120b4e8e3e33bb1b9d
    resource: repo://frontend/app/registry/funders/%5Bslug%5D/page.tsx
  - id: openwiki-source-f09d2c2b0811988ee19eac23
    resource: repo://frontend/app/registry/page.tsx
  - id: openwiki-source-4a9ead0dfdfec57a9643dd33
    resource: repo://frontend/app/resources/%5Btab%5D/page.tsx
  - id: openwiki-source-3bce1fbbc38511015088287d
    resource: repo://frontend/app/resources/articles/page.tsx
  - id: openwiki-source-6e222c26c42e9986b4a6b4f1
    resource: repo://frontend/app/resources/page.tsx
  - id: openwiki-source-e3295956b00e36a38af8bd9a
    resource: repo://frontend/app/taxonomy/page.tsx
  - id: openwiki-source-d6c6ed097e58eeed72eb07a9
    resource: repo://frontend/components/layout/Nav.tsx
  - id: openwiki-source-8a730a31d9601b8167c21bdf
    resource: repo://frontend/components/layout/NavBar.tsx
  - id: openwiki-source-0fdaa6836f51e708a4ee3903
    resource: repo://frontend/components/ui/__tests__/ListPage.test.tsx
  - id: openwiki-source-a4bca626c20b13a635ed5933
    resource: repo://frontend/components/ui/ListPage.tsx
  - id: openwiki-source-24408c4513e55a7d3b655c58
    resource: repo://frontend/features/ask/AskWorkspace.tsx
  - id: openwiki-source-dc12c9438de8bd128641b154
    resource: repo://frontend/features/ask/components/AnswerCard.tsx
  - id: openwiki-source-0950e76d611a7feed075f231
    resource: repo://frontend/features/ask/components/ChatPane.tsx
  - id: openwiki-source-da7573027af58da625bc555f
    resource: repo://frontend/features/ask/components/EvidenceRail.tsx
  - id: openwiki-source-a8cb8c6501d1ca2503e5bdb0
    resource: repo://frontend/features/ask/components/FreeQuestions.tsx
  - id: openwiki-source-1fd0bda2f8797f9076cc3a88
    resource: repo://frontend/features/ask/components/RememberCard.tsx
  - id: openwiki-source-8a14a7e8f9ace991ee819039
    resource: repo://frontend/features/ask/components/Sidebar.tsx
  - id: openwiki-source-ec4848eb2e7809055ac45204
    resource: repo://frontend/features/ask/components/TraceCard.tsx
  - id: openwiki-source-5be5f93fb875f4c0d789e8cd
    resource: repo://frontend/features/ask/lib/citations.ts
  - id: openwiki-source-5f1c5aeea988fa7c1bfcd4ea
    resource: repo://frontend/features/ask/lib/comingSoon.ts
  - id: openwiki-source-2e0a58168f5f8380d443d207
    resource: repo://frontend/features/ask/lib/pendingQuestion.ts
  - id: openwiki-source-1d96a86ed43ecb447d801851
    resource: repo://frontend/features/ask/lib/phases.ts
  - id: openwiki-source-a16dba5c681382ec4e6646a7
    resource: repo://frontend/features/ask/lib/sources.ts
  - id: openwiki-source-2b36bea836157065e381133d
    resource: repo://frontend/features/ask/lib/threads.ts
  - id: openwiki-source-39cced7f96ed59f61e290c16
    resource: repo://frontend/features/ask/lib/useCitedIndex.ts
  - id: openwiki-source-81e0c7a3ac82a15a5b95fb39
    resource: repo://frontend/features/ask/lib/useOrgChoices.ts
  - id: openwiki-source-0253ddf7b06c66385c0ba7fd
    resource: repo://frontend/features/ask/lib/useSangamChat.ts
  - id: openwiki-source-adf150393b377b51e2ee0611
    resource: repo://frontend/features/ask/lib/vault.ts
  - id: openwiki-source-71622aa7e652e92007842d8b
    resource: repo://frontend/features/ask/lib/workspaceUrl.ts
  - id: openwiki-source-1652ab6ec1c54478170100a8
    resource: repo://frontend/features/ask/preview/AskPreview.tsx
  - id: openwiki-source-d3c30a0ff0d44141bb4d20ec
    resource: repo://frontend/features/ask/SignedInWorkspace.tsx
  - id: openwiki-source-ac74206ec97198d6e21f0b05
    resource: repo://frontend/features/ask/views/ComingSoonView.tsx
  - id: openwiki-source-6f60a62e50bf4cca50bd6002
    resource: repo://frontend/features/ask/views/funder-match/api.ts
  - id: openwiki-source-14705a3866e29a5d7c9df8ee
    resource: repo://frontend/features/ask/views/funder-match/MatchCard.tsx
  - id: openwiki-source-e5e8d90d6aaf511d1d880bfb
    resource: repo://frontend/features/ask/views/funder-match/MatchRow.tsx
  - id: openwiki-source-46b81f1c20a0d436a481779f
    resource: repo://frontend/features/ask/views/FunderMatchView.tsx
  - id: openwiki-source-6403fe71e82889a42a2c9674
    resource: repo://frontend/features/ask/views/media/MediaView.tsx
  - id: openwiki-source-a6acd51674a7bb40ec0a9785
    resource: repo://frontend/features/ask/views/proposals/api.ts
  - id: openwiki-source-9cc887a15e7c8cad20fab1bc
    resource: repo://frontend/features/ask/views/proposals/FinishCard.tsx
  - id: openwiki-source-b5a20695e60b4a18dc687d13
    resource: repo://frontend/features/ask/views/proposals/ProposalList.tsx
  - id: openwiki-source-8cacc219834a1a9bfcb026c2
    resource: repo://frontend/features/ask/views/proposals/ProposalShell.tsx
  - id: openwiki-source-06a29b607574f6671b63dd92
    resource: repo://frontend/features/ask/views/proposals/QuestionCard.tsx
  - id: openwiki-source-d953d84f5b5f8a6eb807001c
    resource: repo://frontend/features/ask/views/proposals/steps.ts
  - id: openwiki-source-1c5ff24a7a4f522e613606c4
    resource: repo://frontend/features/ask/views/proposals/TellSangam.tsx
  - id: openwiki-source-35350e0dc059500b267ff454
    resource: repo://frontend/features/ask/views/proposals/WriteCard.tsx
  - id: openwiki-source-8f39f670b063502ade6e3399
    resource: repo://frontend/features/ask/views/ProposalsView.tsx
  - id: openwiki-source-d9832bbe5d3063927e7f4e88
    resource: repo://frontend/features/ask/views/rfp-watch/api.ts
  - id: openwiki-source-d32a39579c6a596157860696
    resource: repo://frontend/features/ask/views/rfp-watch/CallCard.tsx
  - id: openwiki-source-d9a884d0a22ed50f19bac516
    resource: repo://frontend/features/ask/views/RfpWatchView.tsx
  - id: openwiki-source-f2943d27c9a7d159a96b5ff4
    resource: repo://frontend/features/ask/views/VaultView.tsx
  - id: openwiki-source-54e0a4963b12532d9999108a
    resource: repo://frontend/features/ask/WorkspaceLoader.tsx
  - id: openwiki-source-ef35cee0ffde7a46037f224c
    resource: repo://frontend/features/auth/login-form.tsx
  - id: openwiki-source-af56efdb84ebc79c4f42a9bd
    resource: repo://frontend/features/auth/sign-in-button.tsx
  - id: openwiki-source-2c6ca12873a9ca05783659cc
    resource: repo://frontend/features/home/HeroSlides.tsx
  - id: openwiki-source-c62f3e2bd1e15132ae4fb57e
    resource: repo://frontend/features/home/HomePage.tsx
  - id: openwiki-source-d6037beaa11ae38e613a17e5
    resource: repo://frontend/features/ingest/components/ImportApproval.tsx
  - id: openwiki-source-9a5ac4ea23d52a520ef178cf
    resource: repo://frontend/features/ingest/components/ReviewFields.tsx
  - id: openwiki-source-0111aa0f484890cd4026750c
    resource: repo://frontend/features/ingest/components/SaveQuestions.tsx
  - id: openwiki-source-25626eda4197b2017e477b62
    resource: repo://frontend/features/ingest/components/ScoutRail.tsx
  - id: openwiki-source-e44321816e21ba3359ca4d14
    resource: repo://frontend/features/ingest/components/ScoutReply.tsx
  - id: openwiki-source-4f4832956948ce1575465560
    resource: repo://frontend/features/ingest/components/SourcesCard.tsx
  - id: openwiki-source-5a0d0bafe2640dfe88c94e90
    resource: repo://frontend/features/ingest/ImportLoader.tsx
  - id: openwiki-source-6b64d3f398649ce8bfbf09fc
    resource: repo://frontend/features/ingest/ImportPage.tsx
  - id: openwiki-source-bd46ad9eddc92ab8d716768e
    resource: repo://frontend/features/ingest/ImportView.tsx
  - id: openwiki-source-43adf5265fe8e731c1f8b3a1
    resource: repo://frontend/features/ingest/lib/access.ts
  - id: openwiki-source-4f6489eed13203fcc0433e06
    resource: repo://frontend/features/ingest/lib/changeCheck.ts
  - id: openwiki-source-90816ca6a54766af00a876ed
    resource: repo://frontend/features/ingest/lib/composePrompt.ts
  - id: openwiki-source-92b7e5c09e58cf181eb30255
    resource: repo://frontend/features/ingest/lib/threads.ts
  - id: openwiki-source-99c6ce986942cb958dd244db
    resource: repo://frontend/features/ingest/lib/useRunPause.ts
  - id: openwiki-source-9e86dbac2cec46334e85282e
    resource: repo://frontend/features/ingest/ScoutChat.tsx
  - id: openwiki-source-38d04c2b4bf88d756b2dc190
    resource: repo://frontend/features/registry/api.ts
  - id: openwiki-source-77a12daf51b09d0cd0ea7fd9
    resource: repo://frontend/features/registry/brief/BriefArticle.tsx
  - id: openwiki-source-e5fc790dec21bd0006a245a5
    resource: repo://frontend/features/registry/brief/parseBrief.ts
  - id: openwiki-source-5262cd09f4d6c80a75191a96
    resource: repo://frontend/features/registry/filtersUrl.ts
  - id: openwiki-source-f14da76e3cb4f1ef162e5043
    resource: repo://frontend/features/registry/identifierStatus.ts
  - id: openwiki-source-c73ad4b264a1c3cc0e9452bc
    resource: repo://frontend/features/registry/profile/FunderGiving.tsx
  - id: openwiki-source-ee2b727aaaa7dd04ff7e3ea8
    resource: repo://frontend/features/registry/profile/FunderIndiaMoney.tsx
  - id: openwiki-source-f7e037be10a44a70cb80e990
    resource: repo://frontend/features/registry/profile/FunderPartners.tsx
  - id: openwiki-source-2df03770fc98883975cdb28c
    resource: repo://frontend/features/registry/profile/FunderProfileTabs.tsx
  - id: openwiki-source-2e3f6ef2231baeb8efa45c7e
    resource: repo://frontend/features/registry/profile/FunderReach.tsx
  - id: openwiki-source-757cf2d78029452ed91fa205
    resource: repo://frontend/features/registry/profile/GivingCharts.tsx
  - id: openwiki-source-c8967bfdc2bc851a0af9cc52
    resource: repo://frontend/features/registry/profile/OrgFunding.tsx
  - id: openwiki-source-5e4d0cccdff4cde6e08dc265
    resource: repo://frontend/features/registry/profile/OrgOverview.tsx
  - id: openwiki-source-f33c385003e437ae3c6fd25e
    resource: repo://frontend/features/registry/profile/OrgProfileTabs.tsx
  - id: openwiki-source-8da8d5c4aecdd3dfea33d897
    resource: repo://frontend/features/registry/profile/partnerGroups.ts
  - id: openwiki-source-c49d3da1b06f1064ddd24f6c
    resource: repo://frontend/features/registry/profile/ProfileHero.tsx
  - id: openwiki-source-32bf8f12cb315155d287b854
    resource: repo://frontend/features/registry/profile/shared.tsx
  - id: openwiki-source-78acfd4c0f9f64ed76a0c49a
    resource: repo://frontend/features/registry/profile/spend-map/shares.ts
  - id: openwiki-source-4ee6b8906b15c8228e4201ab
    resource: repo://frontend/features/registry/profile/spend-map/SpendMapCard.tsx
  - id: openwiki-source-d00b9130cff1698b068d2efb
    resource: repo://frontend/features/registry/profile/spend-map/SpendMapView.tsx
  - id: openwiki-source-8da633985292d1a6b9512b5d
    resource: repo://frontend/features/registry/RegistryClient.tsx
  - id: openwiki-source-02fc76822c208a99b1c0eb4f
    resource: repo://frontend/features/registry/rows.ts
  - id: openwiki-source-fa4f1d511cdabd65feed71c6
    resource: repo://frontend/features/resources/articles.ts
  - id: openwiki-source-1ab5071fc300c939b7485b54
    resource: repo://frontend/features/resources/ArticlesPage.tsx
  - id: openwiki-source-fc0ae970132c0d3579a135aa
    resource: repo://frontend/features/resources/tabs.ts
  - id: openwiki-source-13178ec4924af2d8c3a1207a
    resource: repo://frontend/features/settings/ask-memory-api.ts
  - id: openwiki-source-8f3df7600a61104504a81112
    resource: repo://frontend/features/settings/AskMemoryCard.tsx
  - id: openwiki-source-6612c739414eaca5aae8b7c9
    resource: repo://frontend/features/settings/members-api.ts
  - id: openwiki-source-c006d6912585c30e3499a892
    resource: repo://frontend/features/settings/SettingsPage.tsx
  - id: openwiki-source-828538a9ea6aef9375a0fe34
    resource: repo://frontend/features/settings/StaffMembersCard.tsx
  - id: openwiki-source-c9c13fdeecd45503101539a2
    resource: repo://frontend/lib/__tests__/back-navigation.test.ts
  - id: openwiki-source-03d33fb20823ee4186633581
    resource: repo://frontend/lib/__tests__/copilotkit-access.test.ts
  - id: openwiki-source-ec40dba29c88d8042db4a610
    resource: repo://frontend/lib/__tests__/copilotkit-gate.test.ts
  - id: openwiki-source-e4af856e58088d89162ea421
    resource: repo://frontend/lib/__tests__/markdown.test.tsx
  - id: openwiki-source-a5933f65f22c3b5d1fa53c69
    resource: repo://frontend/lib/__tests__/url-hooks.test.tsx
  - id: openwiki-source-29a6b6ddc50c3eb6e06ad5c0
    resource: repo://frontend/lib/AgentProviders.tsx
  - id: openwiki-source-060d794a25568b4384788e86
    resource: repo://frontend/lib/api/auth-headers.server.ts
  - id: openwiki-source-5aab7733935be9ebdc565c78
    resource: repo://frontend/lib/api/auth-headers.ts
  - id: openwiki-source-a7ad07fd0be7b9dc7a997ff0
    resource: repo://frontend/lib/api/client.ts
  - id: openwiki-source-2d49b42b08914606aa9caf47
    resource: repo://frontend/lib/api/rest.ts
  - id: openwiki-source-0e36de0775c7002217233ff1
    resource: repo://frontend/lib/api/types.ts
  - id: openwiki-source-4c6b88fce133b6d2e3039743
    resource: repo://frontend/lib/copilotkit-access.ts
  - id: openwiki-source-7eb95d6c297eb5602d7d1c77
    resource: repo://frontend/lib/devAuth.ts
  - id: openwiki-source-1d7facbcf81e8a4db0ed86da
    resource: repo://frontend/lib/markdown.tsx
  - id: openwiki-source-8c6e4d60041461bdb9dad75c
    resource: repo://frontend/lib/stepLabels.ts
  - id: openwiki-source-f92593a15af29a6fd1dcc83a
    resource: repo://frontend/lib/supabase/middleware.ts
  - id: openwiki-source-649393b68414683fbde5dbc8
    resource: repo://frontend/lib/supabase/server.ts
  - id: openwiki-source-56c8c240c17d0ab0ca7b7ae6
    resource: repo://frontend/lib/toolLabels.json
  - id: openwiki-source-d15e59ed05efed5b6fe6d73e
    resource: repo://frontend/lib/url.ts
  - id: openwiki-source-bd8e22234eeb56b120efd22c
    resource: repo://frontend/lib/useAgentChat.ts
  - id: openwiki-source-cd6bf9112495913b67442054
    resource: repo://frontend/lib/useUrlTab.ts
  - id: openwiki-source-5ce1cf2256674c5b805f4649
    resource: repo://frontend/lib/useUrlThread.ts
  - id: openwiki-source-1047363cf615000e4c9bb694
    resource: repo://frontend/package.json
  - id: openwiki-source-06ab5e05c59e3ddb17628f5f
    resource: repo://frontend/proxy.ts
  - id: openwiki-source-aa45754762425e69546840b0
    resource: repo://frontend/tests/setup.ts
  - id: openwiki-source-1d581b0a43d33a40ea0876c7
    resource: repo://frontend/vitest.config.mts
  - id: openwiki-source-012f2c78e3b1446dfc35803f
    resource: repo://Makefile
generated: { by: "openwiki/0.7.2", at: "2026-12-21T13:34:21.062Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-12-21T13:34:21.062Z
---

# Frontend

The frontend is a Next.js 16 / React 19 app (`frontend/`, deployed as the Vercel project `sangam`, region `bom1`; see `frontend/vercel.json`). It has **two separate paths to the FastAPI backend**, and which one a screen uses decides how auth, caching and failure behave. Backend counterparts are described in [Ask Sangam](ask-sangam.md), [Sangam Import / Scout](sangam-import-scout.md), [Funder Match](funder-match.md), [Proposal Copilot](proposal-copilot.md) and [Auth, roles and RLS](auth-roles-rls.md); the end-to-end turns are in [Ask turn](../workflows/ask-turn.md), [Import turn](../workflows/import-turn.md) and [Proposal lifecycle](../workflows/proposal-lifecycle.md).

> **The chat wire is still CopilotKit, despite the drop-CopilotKit plan.** `docs/features/2026-10-11-drop-copilotkit.md` plans to remove CopilotKit and have the browser speak AG-UI straight to the backend. `docs/CHANGELOG.md` ("Not finished") records that only M1 (restart policy) and M2 (slimmer events, later regressed by #178) shipped; **M3 (drop CopilotKit from the frontend) and M4 (backend package) have not started**. `package.json` still depends on `@copilotkit/react-core` and `@copilotkit/runtime` (both `~1.75.2`, beside `@ag-ui/client` pinned at `0.0.59`), `AgentProviders` still mounts `CopilotKitProvider`, and `app/api/copilotkit/[[...slug]]/route.ts` still exists. Everything below describes the current wire; the plan is summarised at the end.

## Layout and ownership rules

| Folder | Holds |
|---|---|
| `app/` | Routes only: pages, layouts, route handlers. Nothing that is not a route belongs here. |
| `features/` | One folder per screen: `ask`, `auth`, `home`, `ingest`, `registry`, `resources`, `settings`, `taxonomy`, `terms`. |
| `components/` | `ui/` display primitives (and the `ListPage.tsx` list pattern) and `layout/` site chrome (`Nav`, `NavBar`, `Footer`). |
| `lib/` | `api/` (server REST client `client.ts`, browser REST helper `rest.ts`, types, auth headers), `supabase/`, `devAuth.ts`, `AgentProviders.tsx`, `useAgentChat.ts`, the URL-state helpers `url.ts`, `useUrlTab.ts` and `useUrlThread.ts`, `stepLabels.ts` with its generated `toolLabels.json` (the plain words for a running tool), `format.ts`, `safe-next-path.ts`. |

`docs/ARCHITECTURE.md` §9 states the rule: `app/` holds routes only and everything else goes in `features/`. (The same section's "Proposals live in `localStorage`" bullet is out of date: proposals are server-backed, as described under [Proposals](#proposals).) Cross-folder imports use the `@/` alias. `frontend/CLAUDE.md` is only a pointer: to this page for facts, to `docs/ARCHITECTURE.md` §9 for rules and to `docs/DESIGN_SYSTEM.md` for any UI change.

Routes: `/` (home), `/ask` (workspace when signed in, preview when not), `/import` (Scout) and `/import/check/[slug]` (a staff-only change check of one researched organisation; anyone else is redirected to `/import`), `/registry`, `/registry/[slug]` and its `/brief`, `/registry/funders/[slug]` and its `/brief`, `/resources/[tab]` (methodology, taxonomy), `/resources/articles`, `/settings`, `/terms`, `/auth/*`, plus `/api/copilotkit/[[...slug]]`. Several legacy paths are bare redirects: `/funders` → `/registry?type=funder`, `/orgs` → `/registry?type=cso`, `/methodology` and `/resources` → `/resources/methodology`, `/taxonomy` → `/resources/taxonomy` (keeping its anchor), `/privacy` → `/terms#t-collect`. The root layout (`app/layout.tsx`) loads Public Sans through `next/font` and only renders `NavBar`, `<main>` and `Footer`; there is no global provider, so the agent provider is mounted per screen.

`/settings` (`features/settings/SettingsPage.tsx`) is a server component that reads the Supabase user (`createClient().auth.getUser()`) and `/api/me` together (`/api/me` only counts when there is a user). It then shows the account, a "My organisations" list of memberships for non-staff, the **"What Ask remembers" card** (see below), an `OrgMembersCard` for each organisation the person administers (non-staff admins only) and, for staff, a `StaffMembersCard` that picks any organisation and lists its members (it ignores a slow answer for an organisation that is no longer picked). Members are read and changed from the browser through `members-api.ts` (`/api/orgs/{id}/members`). Unlike `/ask`, the page does not catch a failed Supabase client, so it has no signed-out fallback of its own when the keys are missing.

**Settings memory card.** For any signed-in person with a usable `/api/me`, the page also reads `GET /api/ask-memory` on the server (a failure becomes `null`, which hides the card rather than failing the page) and hands the rows to `AskMemoryCard` (`features/settings/AskMemoryCard.tsx`). Each row shows its kind (`org_profile`, `funder_status` or `preference`), who it is for (the organisation's name, or "Only you") and the save date. Only rows with `can_change` (the server's mirror of the database's update and delete policies) show Edit and Delete; an edit is a `PATCH /api/ask-memory/{id}` and a delete a `DELETE`, both from the browser through `memoryRequest` in `ask-memory-api.ts`, which maps a 404 to "gone, or you can no longer change it" and a 422 to "Write 1 to 500 characters". The card updates its local list from the answer and never re-reads. The store, its RLS and the `remember` tool behind it are in [Ask Memory](ask-memory.md).

## Screens in the address bar

A screen that Back should return to lives in the URL, and the helpers are native `history` calls rather than `router.push`: `/ask` is `force-dynamic`, so a router navigation would refetch it. `lib/url.ts` is the base: `withParams` (pure: a null, undefined or empty value drops a param), `setUrlParams(patch, mode)` (`push` by default, so Back undoes a screen change; `replace` for a filter or fill-in, so Back skips it; it writes nothing when the address would not change), plus `idParam` (a positive integer or null) and `oneOf` (a value that names one of the ids, else the first). Two hooks sit on it:

- `useUrlTab(ids)` reads `?tab=`, falls back to the first id, and writes the first tab as the bare URL. The two registry profile tab bars use it.
- `useUrlThread(newId, {valid, active})` owns the open chat as `?thread=`. A missing or invalid value means an unsent *draft* with a client-generated id; `markSent()` names the draft in the address with a replace (no Back step); `renew()` makes a fresh draft; `resume` is true when the id came from the address, which tells the chat to load saved messages. Once a sent draft is left it is replaced by a new one. Ask validates with `isAskThreadId` (a bare UUID) and Import with `isImportId` (`import-<uuid>`), so anything else in `?thread=` is ignored rather than sent to the backend.

What is pushed and what is replaced: Ask's `?view=`, `?proposal=` and the open `?thread=` are pushes; the Registry's filters and Funder Match's `?org=` are replaces; a profile's `?tab=` is a push. `features/ask/lib/workspaceUrl.ts` and `features/registry/filtersUrl.ts` hold the pure parse and write rules, and `lib/__tests__/back-navigation.test.ts` pins that each screen round-trips through its address. An in-app "back" link names its parent URL instead of calling `history.back()` (`docs/ARCHITECTURE.md` §9).

### Home page and navbar

`/` (`app/page.tsx`) just renders `features/home/HomePage.tsx`, a static server component: a hero ("Where funders and NGOs actually meet") with "Ask Sangam" (`/ask`) and "Explore the Registry" (`/registry`) buttons beside `HeroSlides` (a client component that cross-fades between "For NGOs / For funders / For ecosystem players" every 8 s and pauses on hover), the five-step "how the agent works" list, "What feeds the base" source cards, partner logos (a partner without a logo file renders a dashed placeholder) and a "Stay updated" card. The page makes no backend call, and the newsletter card's Subscribe button is a plain `type="button"` with no submit handler, so it stores nothing. Its copy is marketing text, so it says "NGO" rather than "CSO".

**The steps card.** The five steps ("You ask Sangam" through "Returns an answer") are a constant `STEPS` array rendered as one `<ol class="home-steps">` card, each `li.home-step` with a zero-padded number and a connector line (`.home-step-num`, `.home-step-line`). The layout is pure CSS in `globals.css`: below 900 px it is a single numbered vertical timeline; from 900 px up the same markup becomes five equal columns divided by hairlines, with the connector running horizontally from each number. There is no step state or script.

`components/layout/Nav.tsx` is the sticky, translucent sage navbar. It has three destinations plus the `SignInButton`: two plain links, Registry and Ask Sangam (`/registry`, `/ask`, the `LINKS` array), and **Resources, which is a dropdown of two pages** (`RESOURCES`): "How Sangam works" (`/resources/methodology`, "Methodology and taxonomy") and "Articles" (`/resources/articles`, "From the Tech4Dev blog"). `ResourcesMenu` keeps, like the phone menu below, the pathname it was opened on (`openOn`) so it counts as open only on that page; it closes on an outside mouse-down or focus, on Escape (returning focus to its button) and on picking an item, and marks the item for the current page with `aria-current` (`resourceOn`: "Articles" only under `/resources/articles`, "How Sangam works" for the other Resources paths).

**Phone menu.** Below 640 px the inline `.nav-links` (the two links and the Resources dropdown) are hidden and the bar reads wordmark, Sign in, then a 44 px menu button (`.nav-menu-button`, Lucide `Menu`/`X`, `aria-expanded`, `aria-controls="nav-menu"`). Opening it shows `.nav-menu` under the bar: the two `LINKS`, then a "Resources" group label with the two Resources pages listed beneath it, indented (`.nav-menu-group`, `.nav-menu-sub`), with `aria-current` on the current one; from 640 px up the button and menu are hidden by CSS. `Nav` stores not a boolean but the pathname the menu was opened on (`openOn`), and the menu counts as open only while `openOn === pathname`, so any navigation closes it, and clicking a link also closes it explicitly. `/import` is deliberately absent: Scout is reached from the workspace sidebar's Tools section. `NavBar.tsx` picks the highlighted section by the first matching path prefix (`/ask`, `/registry`, `/resources`; the legacy `/orgs`, `/funders`, `/methodology` and `/taxonomy` paths still highlight Registry or Resources), and any unmatched path (including `/`) counts as `home`.

### Resources

`/resources` redirects to `/resources/methodology`. `/resources/[tab]` (`app/resources/[tab]/page.tsx`) is statically generated for exactly the ids in `features/resources/tabs.ts` (`dynamicParams = false`, anything else is a 404): `ResourcesShell` draws the "How Sangam works" title, a row of tab links (one URL each) and a `SectionIndex` of that tab's sections beside `MethodologyArticle` or `TaxonomyArticle` (the taxonomy index is built from `features/taxonomy/data`'s domains). `/resources/articles` is a separate static route beside it, rendered per request (`await connection()`) so that a blog outage is never cached as the page. `features/resources/articles.ts` reads the latest 12 posts of the "sangam" category from the Project Tech4Dev WordPress REST API (`next: { revalidate: 3600 }`, 5 s timeout), plus the authors, and turns them into `Article`s: HTML is flattened to plain text and clipped to 180 characters, a post is dropped unless its link is `https` on `projecttech4dev.org`, and an image shows only from that host or Jetpack's `iN.wp.com/projecttech4dev.org/…` copy of it. Any failure returns `[]`, which `ArticlesPage` shows as an "Articles couldn't be loaded" card pointing at the blog; every article link opens in a new tab with `rel="noopener noreferrer"`.

## The two paths to the backend

```mermaid
flowchart LR
  B["Browser"]
  N["Next.js on Vercel"]
  F["FastAPI backend"]
  B -- "RSC HTML" --> N
  N -- "1 apiGet REST via AGENT_URL minus /agent" --> F
  B -- "2 chat: CopilotKit hooks" --> N
  N -- "api/copilotkit AG-UI over SSE" --> F
  B -- "3 client fetch with Bearer to NEXT_PUBLIC_API_URL" --> F
```

Caption: server components call REST directly, chat goes through the Next proxy route, and client components also call REST straight from the browser.

1. **Server components, REST.** `lib/api/client.ts` exports `apiGet`, used by pages such as `/ask`, `/import`, `/registry` and the profile pages. Its base URL is `AGENT_URL` with the trailing `/agent` stripped, falling back to `NEXT_PUBLIC_API_URL`, then `http://localhost:8010`. It attaches the signed-in user's token (`serverAuthHeaders()` in `auth-headers.server.ts`: the Supabase session's access token, or the dev cookie in local dev-login mode) and throws `NotFoundError` on 404, which pages turn into `notFound()`.
2. **Chat, via the proxy route.** The chat UI never calls the backend itself. `AgentProviders` points CopilotKit at `/api/copilotkit`; the route's `CopilotRuntime` registers three `HttpAgent`s from `@ag-ui/client`: `sangam_agent` → `AGENT_URL` (Ask, `/agent`), `sangam_ingest` → the same URL with `/agent` replaced by `/ingest` (Import) and `sangam_proposal` → `/proposal` (the per-proposal Sangam Pitch chat). The route uses an `InMemoryAgentRunner` and declares `maxDuration = 1800` to match `backend/vercel.json`, because an Import turn streams for 15–20 minutes. `GET`, `POST`, `PATCH` and `DELETE` all go to one `createCopilotRuntimeHandler` mounted at `basePath: "/api/copilotkit"`.

   **Only the routes the chat client calls are served, and replay is owner-gated.** The runtime would also answer for its in-memory store of every thread (`threads/*`, `memories/*`, `inspector/*`) to any caller, and the route is not behind the session gate. The handler's `onBeforeHandler` hook therefore runs `gateRoute` (`lib/copilotkit-access.ts`). Its first step is `allowRoute`, an allow-list of exactly `info`, `agent/run`, `agent/connect`, `agent/stop` and `agent/suggest`; anything else throws a `404` `Response`, which the runtime returns as is (`transcribe`, `annotate` and `cpk-debug-events` included). Its second step covers `agent/connect` and `agent/stop`, which replay or stop a run held in this instance's memory by thread id alone: `gateRoute` takes the thread id (from a cloned connect body, or the stop URL), the caller's token (the request's `Authorization` header, else the dev/Supabase cookie via `serverAuthHeaders()`) and asks the backend's `GET /api/threads/{id}/owned` (`backendOwnerCheck`, `no-store`). The backend answers 204 when the thread is the caller's or not yet claimed, 401 signed out, 404 otherwise (staff and teammates included, because it is the *post* rule). The proxy maps this to 400 (no thread id), 401 (no token or a 401 answer) and 404 (any other non-2xx, or an unreachable backend). `run` and `suggest` skip the check. Chat history is read from the backend's `/api/threads`, never from the relay. `lib/__tests__/copilotkit-access.test.ts` pins both route lists and `copilotkit-gate.test.ts` pins the owner rule, so a CopilotKit upgrade that adds a route stays closed until someone opens it on purpose.
3. **Client-side REST.** Anything a browser component needs after load (thread lists, history, Import panels, Funder Match, proposals, vault, settings) is a plain `fetch` to `NEXT_PUBLIC_API_URL` (default `http://localhost:8010`) with `authHeaders()`. Some modules re-declare the `API` constant locally; the shared browser helper is `lib/api/rest.ts` (it moved there from `features/ask/lib/rest.ts`, which no longer exists, so the Registry and Ask views share one module). It exports `API` (`NEXT_PUBLIC_API_URL`), `call()` (JSON in/out, with `authHeaders()` attached) which throws `ApiError` carrying `status` and `body` so callers can act on a 409's detail, and `getMe()` (`/api/me`). Funder Match, RFP Watch, Media, proposals, Import approval cards and the Registry's paged fetch (`features/registry/api.ts`) all go through `call()`; Doc Vault uses `API` and `authHeaders()` directly because it also talks to Supabase Storage.

### The `AGENT_URL` convention

`AGENT_URL` must **end in `/agent`** because the proxy route uses it verbatim for Ask and derives the Import and Proposal URLs by swapping the suffix; the REST client strips that suffix to get its base. `NEXT_PUBLIC_API_URL` has **no** `/agent` suffix and is the browser-side REST base. The asymmetry is deliberate (`CLAUDE.md`). In Docker compose `AGENT_URL=http://backend:8000/agent` (server-to-server) while `NEXT_PUBLIC_API_URL=http://localhost:8010` (what the browser can reach); `make dev-frontend` sets `AGENT_URL=http://localhost:8000/agent`. `AGENT_URL` is read only on the server; it is never exposed to the browser.

## Auth and headers

- **Session refresh and gating.** `proxy.ts` (the Next 16 replacement for middleware) runs `updateSession` from `lib/supabase/middleware.ts` on all paths except static assets and images. It creates a fresh Supabase server client per request, calls `getClaims()`, and redirects a signed-out visitor on `/import` (the only entry in `PROTECTED_PREFIXES`) to `/auth/login?next=…`. `/ask` is public by design.
- **Missing Supabase keys.** If `NEXT_PUBLIC_SUPABASE_URL` or `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` is absent (a bare local run), `lib/supabase/middleware.ts` passes requests through when keys are absent (`updateSession` returns `NextResponse.next` at once), so the proxy never redirects and never fails on its own. Nobody can sign in, and the failure shows up downstream, consistently as "signed out": `/ask` treats a failed Supabase client as signed out (`isSignedIn()` catches the error and returns false) and renders the preview; the proxy's `/import` guard is skipped in this mode, but the page's `apiGet("/api/me")` rejects (no Supabase server client can be built, or the backend refuses the anonymous call), the page's `.catch` turns that into `null`, and it redirects to `/ask`; and the sign-in dialog (`features/auth/login-form.tsx`) says the Supabase keys are not set and hides the Google button.
- **Local dev login.** `DEV_LOGIN` in `lib/devAuth.ts` is true only when `NEXT_PUBLIC_SUPABASE_URL` is unset **and** `NEXT_PUBLIC_DEV_AUTH=1`. The navbar sign-in button then becomes a `<select>` of the seeded `admin`/`steward`/`member`/`stranger@local.test` users, which writes the `sangam-dev-as` cookie, and `/ask`, `serverAuthHeaders()`, `authHeaders()` and `AgentProviders` use `Bearer dev:<email>` instead of a Supabase token (no cookie means no header). A backend honours it only with `SUPABASE_URL` unset and `DEV_AUTH` on; see [Auth, roles and RLS](auth-roles-rls.md).
- **Where the token goes.** Server REST uses `serverAuthHeaders()`; browser REST uses `authHeaders()`; chat uses the token held by `AgentProviders`, which reads the session once, follows `onAuthStateChange`, and passes `Authorization: Bearer <token>` as the `CopilotKitProvider` `headers`. The backend validates this one bearer token everywhere.
- **Open-redirect guard.** `/auth/callback` exchanges the OAuth `code` for a session and uses `safeNextPath` so only same-origin paths are honoured.
- **Route-level role gate.** `/import` also calls `/api/me` on the server: a visitor who is neither staff nor a steward of any org (`canUseScout`) is redirected to `/ask`. The screen only shapes itself from this; the backend checks again.

## Caching

`apiGet` makes signed-out reads cacheable: in production (`NODE_ENV === "production"`), when no `Authorization` header exists, it fetches with `next: { revalidate: 300 }`, so anonymous registry pages come from Next's data cache and survive a cold backend. That request carries an `x-sangam-build` header (the Vercel deployment id or commit SHA) so the cache key changes on every deploy and a new deploy never renders the previous one's API shapes. Signed-in requests, and all development requests, use `cache: "no-store"`. Pages that depend on the session (`/ask`, `/import`) set `dynamic = "force-dynamic"`. Client-side fetches are always `no-store`. The Registry list follows the same rule: its server-rendered first page is a plain `apiGet` (so it is cached for signed-out visitors and uncached when signed in), and every later page is a browser `call()`. A profile page loads with one server-side backend call (`/api/funders/{slug}/profile` or `/api/orgs/{slug}/profile`); only the partner groups behind "show more" and a funder's spend-map rows are fetched later from the browser (see [Registry profiles](#registry-profiles)). `/resources/articles` is the other fetch outside `apiGet`: a server-side read of the Tech4Dev blog, cached for an hour per post list and never cached on failure.

## Registry list and rows

The Registry is **paged, filtered and searched on the server** (plan: `docs/features/2026-11-03-registry-server-paging.md`, part of the registry-speed work). The browser no longer receives every organisation and funder; it gets 25 rows at a time. The old every-row response (`RegistryOut`) is gone, `GET /api/registry` returns a `RegistryPage`, and the backend runs one SQL query (`registry_page_sql` in `backend/app/repositories/registry.py`) that applies the filters and search, orders CSOs first and then funders, each A→Z, and adds research counts to the returned rows only. Schema and migration background is in [Data and migrations](data-and-migrations.md).

```mermaid
sequenceDiagram
  participant P as app/registry/page.tsx (server)
  participant C as RegistryClient (browser)
  participant H as usePagedList
  participant B as GET /api/registry
  P->>B: apiGet registryQuery(filters from URL, offset 0, limit 25)
  B-->>P: items, total, counts, facets
  P->>C: first
  C->>H: resetKey, load, idOf, {limit 25, first}
  Note over H: opening key uses first, no fetch
  C->>H: filter pick, or search after 250 ms
  H->>B: call() via fetchRegistryPage (offset 0, new key)
  C->>H: scroll near the end (ListMore)
  H->>B: call() with offset = rows fetched
```

- **Server first page.** `app/registry/page.tsx` reads the filters from `searchParams` (`filtersFrom(firstParams(...))`), calls `apiGet<RegistryPage>("/api/registry?" + registryQuery(f, 0, PAGE))` and passes the result to `RegistryClient` as `first`, so the HTML holds `PAGE` = 25 rows (the constant is in `filtersUrl.ts`). A link such as `/registry?type=funder&theme=Education` therefore renders already filtered. Only a signed-in visitor (an `Authorization` header from `serverAuthHeaders()`) also costs a second, parallel `apiGet("/api/me")`, whose `is_staff` becomes the `staff` prop; a public view makes the one call. `app/registry/loading.tsx` shows a "Loading the Registry…" line while the server reads that first page.
- **Staff change-check links.** When `staff` is true, `RegistryClient` also fetches `/api/ingest/tracked` (`fetchTracked`; a refusal reads as none) and, for each row Scout has tracked sources for, shows a "Check for changes · N sources tracked · last checked …" link beside the row (not inside it, since a link cannot hold a link) to `/import/check/<research slug>`. The match is by the row research was saved to (`kind-id`), because a research slug and a Registry slug can differ. That route's `ChangeCheck` screen loads the baseline (the versions of each source the facts were read from) and past runs, runs a free no-AI check or, behind a cost confirm, a judged or update run, and ends by pointing back to Scout to review and save; the backend side is in [Sangam Import / Scout](sangam-import-scout.md).
- **Client paging.** `RegistryClient` feeds `usePagedList` (the offset sibling of `useCursorList`, in `components/ui/ListPage.tsx`). The reset key is the query string for the filters being asked, so a change starts again from offset 0 and an answer for an older key is dropped; `first` is used for the opening key without a second fetch. Later batches come from `fetchRegistryPage` (`features/registry/api.ts`, a `call()` from `lib/api/rest.ts`) with the bearer token. Duplicate ids are not shown twice, and `ListMore` counts `fetched` rather than `items` so a dropped duplicate cannot strand the "load more" trigger. A failed batch shows its message in a `role="alert"` block.
- **Counts and dropdown options come from the server, once.** The backend sends `counts` (the bucket cards) and `facets` (each dropdown's options, as `{value, count}`) only on the first page (`offset` 0), and they cover the whole Registry whatever the filters. `RegistryClient` reads them from `first`, so they stay fixed while the person filters or scrolls. The "Works in" list is the eight North-East states that appear in the `where` facet, and the "How to approach" filter exists only when the `approach` facet has `open` or `invites` (and only on the Funders bucket).
- **Filters are URL state**, so Back from a profile returns to the same list: `filtersFrom(useSearchParams())` reads them (`?type=cso|funder` is the bucket, which keeps the old `/orgs` and `/funders` links working; every other filter keeps its own name) and each change goes through `setUrlParams(filterParams(patch), "replace")`, where a default value drops its param. `registryQuery` builds the API query from the same names with defaults left out and the search text trimmed.
- **Search delay.** Typed text is kept in local state (and copied to the address) so the caret never waits; the server is asked about it once typing pauses for `SEARCH_DELAY_MS` = 250 ms. A dropdown pick, bucket pick or "Clear filters" is asked at once. Search is a substring match anywhere in the entity's name, aliases, districts, states, programme and partner names, so a fragment like "dalgu" finds Udalguri.
- **Which filters apply to whom.** The Registrations filter appears only on the CSOs bucket; Funder type and How to approach only on Funders. Picking a bucket resets those three (`reg`, `ftype`, `approach`) to their defaults.
- **Presentation only in `rows.ts`.** `features/registry/rows.ts` holds `kindLine`, the one-line `signal` and `NORTH_EAST` (kept in step with the backend's list by a test); it re-exports `Filters` and `DEFAULTS` from `filtersUrl.ts`. The in-browser `matches` and `present` rules are gone, so a filter change is made in the backend SQL (`_where`), not in the frontend.
- **Types.** `lib/api/types.ts` defines `Page<T>` (`items`, `total`, `limit`, `offset`), `Facet`, `FacetedPage<T>` (adds `counts` and `facets`) and `RegistryPage = FacetedPage<RegistryRow>`; `RegistryRow` no longer carries `search`, which the route excludes from the response.

A row (`Row` in `RegistryClient.tsx`) carries what the filters read:

- **Domains first.** The tag line shows each theme domain the row reaches, in the backend's order (most programmes first), with "Others" forced last; a row with none shows an italic "Themes not tagged yet" gap tag. Domain tags and SDG chips share the line.
- **Theme filter explains itself.** With a Theme set, an extra "In <domain>:" line lists the sub-themes that put the row in the results (first three, then "+N more"), and the matching domain tag gets `data-active`.
- **Serves line.** Up to three population tags (`.reg-tag[data-tone="population"]`) with "+N more"; a filtered population is moved to the front and marked `data-active`.
- **Approach signals.** For funders, the one-line `signal` can read "open call now" and "invites partners" (from `RegistryRow.open_call` and `intake_mode === "invitation_only"`), and the "How to approach" filter (Open call now / Invites partners) is offered only when the server's `approach` facet reports at least one funder with that property. The funder profile's Mandate tab lists `open_calls` from the single profile payload; when eligibility text exists but no call does it says "No open call found".
- Styling for these (`.reg-row-line`, `.reg-row-label`, `.reg-more`, the `data-active` edge) is the `tokens/registry-row.css` slice of `globals.css`.

## Registry profiles

`/registry/[slug]` (CSO) and `/registry/funders/[slug]` (funder) are server components that fetch the single profile payload with `apiGet`, turn `NotFoundError` into `notFound()`, and `permanentRedirect` to the canonical slug when the profile was asked for by id. Each renders a shared `ProfileHero` (with an "Ask Sangam about…" link into `/ask?q=…` and a brief link when a brief exists). The hero draws the profile's tags as a facet list: `splitTags` (in `profile/shared.tsx`) separates themes (`theme` and `sub_theme` kinds, shown as "Theme › Sub-theme" in the tooltip), the population tags (labelled by `whoLabel`), and `lens` tags, and each group gets its own labelled line (Themes, who, **Lenses**, SDGs) rather than lenses being mixed into the population pills. It sits above a client tab component in `features/registry/profile/`: `OrgProfileTabs` (Overview, Programmes & places, Funding, News & social, Research & sources) or `FunderProfileTabs` (Mandate, Giving, a **Partners · N** tab, Reach, News & social, Research & sources). The Partners tab exists only when the profile's `partners.total` is above zero; an old `?tab=partners` link on a funder with no partners opens Giving instead, and Giving's "See Partners" link switches tabs in place. The active tab is URL state (`useUrlTab`, `?tab=`, first tab is the bare URL, a pick is a Back step), and the tabs only receive slices of the already-loaded profile, so switching tabs makes no request. The exceptions are the partner lists and the spend map. For the partner lists (an org's funders on the Funding tab, a funder's partners on the Partners tab) the profile carries only the first `PartnerGroupPage`, and `usePartnerGroups` (`profile/partnerGroups.ts`) fetches the next page from the browser with `authHeaders()` and the `next_cursor` (`/api/orgs/{slug}/funders?cursor=` or `/api/funders/{slug}/partners?cursor=`), appending groups and flagging an error if a page fails; `distinctLines` shows two catalog rows that say the same thing (year, project, amount, status) once, and a line that repeats a filed grant is tagged "not counted".

Several profile tabs carry more than a list of facts. A funder's **Giving** tab renders `FunderIndiaMoney` from `india_money`, `filings` and `projects`: per fiscal year one figure that counts, taken by source precedence IRS filing, then IATI projects, then research (the sources are never summed across IATI and the rest), the filing's India share in its own currency, countries it gives to, and project lines. Below it, when the data exists, come the foundation's own spend by programme component (`SpendTable`), "CSR by year" (prescribed against spent, from statutory CSR reports) and "Where the money went" (each year's project-wise CSR spend split by domain, with a theme list). The two CSR cards are `recharts` charts from `GivingCharts.tsx` with a **Chart / Table** switch (`useView`, default chart), and the chart's figures are also rendered as a screen-reader-only table.

**Spend map.** A funder's **Reach** tab, after the foundation's own metrics, shows the "Where the money was spent" card (`profile/spend-map/SpendMapCard.tsx`) only when the profile's `has_placed_spend` says some CSR spend line names a state. The card is the other browser-side fetch of a profile: `GET /api/funders/{slug}/spend-map` (a list of `SpendMapRow`: fiscal year, how precisely it was placed (`district`, `state`, `pan_india`, `none`), LGD codes, domain, theme, amount) with `authHeaders()`, together with the static `/geo/districts.geojson`. The map itself, `SpendMapView`, is loaded with `next/dynamic` (`ssr: false`) and drawn with `maplibre-gl` over `/geo/states.geojson` and the district polygons (it needs WebGL2: if the map cannot be created it calls `onFail` and the card falls back to its table). `shares.ts` holds the pure rules: `slice` sums the chosen years, counts a district without a polygon on its state, and keeps `pan_india` and unplaced spend out of the map and beside it; `bucket` shades a place against fixed share or amount steps that are the same for every funder. The reader can filter by domain and theme, shade by Share or Amount, switch States and Districts, drill into a state (with an "India ›" crumb), move a timeline over fiscal years or tick cumulative, view the same figures as a table, and take the card full screen. Boundary credit (LGD and NIC Bharatmaps via Bharat Atlas) is printed on the card. Without data it shows "Loading the map…" or "The map could not load." The org Overview shows registrations through `features/registry/identifierStatus.ts`: `pickIdentifier` chooses one identifier per type (current first, then the stronger source, so an aggregator never hides the org's own "applied"), and `statusLabel` / `statusTone` label it, with a claimed status marked "(claimed)" and "Check blocked" never read as valid. A private registration is on file with no number (`number_withheld`).

**Research briefs.** `/registry/[slug]/brief` and `/registry/funders/[slug]/brief` call `apiGet` for a `BriefLink` (`/api/orgs/{slug}/brief`, a signed URL that lasts an hour; `NotFoundError` is a 404 and an id-shaped slug is redirected to the canonical one), fetch the markdown fresh with `cache: "no-store"` and throw if that fetch fails, then render `BriefArticle` from `parseBrief` (`features/registry/brief/parseBrief.ts`). `parseBrief` is a line parser for the exact markdown that the backend's `app/ingest/brief.py::entity_markdown` writes, so the two must change together. It first strips `<!-- -->` comments with a loop that also catches a comment rejoined by the removal and drops an unclosed one, then reads the title, the "Researched … · status …" line, the website, the summary, the five special sections ("What it set out to find", "Looked for, not found", "Sources read", and the free text of "Research notes" and "Data summary") and every other `##` section as findings (`- **headline** (year) _basis_`, a `>` quote, a `<sub>` source line with a trailing `confidence`, and indented detail lines). Findings that quote the same sentence from the same source and year are folded into one, with shared headline tails merged ("Bihar · Odisha — Creches"). A source line may carry an `[sN]` id once a summary cites it; `BriefArticle` turns a `[sN]` in the summary into a superscript link to that source on the page (an id no source carries stays as text) and links only `http(s)` URLs. A `---` line ends parsing, since the closing note is fixed copy written by the page.

## Ask workspace

`/ask` (`app/(agent)/ask/page.tsx`) checks the session server-side (`getClaims()`, or the dev cookie in dev-login mode). Signed out, it renders `AskPreview`: canned sample answers that cost no agent call; asking anything opens sign-in and parks the question in `sessionStorage` (`features/ask/lib/pendingQuestion.ts`, read-once) so the workspace prefills it, never auto-sends. `?view=import` redirects to `/import`; `?q=` (trimmed, capped at 500 characters; e.g. from a Registry "Ask Sangam about…" button) seeds a fresh chat and is stripped from the URL after mount. Signed in, the page fetches orgs, funders, scores (first 100), partner lines (first 100), stats and `/api/me` in parallel with `apiGet` and hands them to the workspace as an `IndexPayload` (rows mapped by `features/ask/lib/indexRows.ts`, which the browser reuses for later lookups); the workspace uses it to resolve citations and show provenance without another round trip, and `canScout` (from `/api/me`, failure treated as false) decides whether the sidebar offers Scout. The payload also carries `me`, which Funder Match, RFP Watch, Media and the Vault read instead of asking `/api/me` again.

**Citations in answers.** The agent marks evidence in its answer text as `[kind:id]` (kinds `org`, `funder`, `activity`, `grant`, `score`, `news`, `mca`, `graph`). `features/ask/lib/citations.ts` owns the rules: `linkifyCitations` rewrites the markers into private-scheme links (`sangam://kind/id`) while skipping fenced and inline code, `extractCitations` lists each distinct marker once, `chipText` gives the label (the entity's name, or a plain word such as "Organisation's record", "Funder Match" or "MCA filing" when the index lacks the row; never the raw code) and `citationTarget` gives the Registry link (`/registry/<slug>` or `/registry/funders/<slug>`; `activity` links to the row's own `href`; `grant` is retired, `news`, `mca` and `graph` have no page, so those chips are unlinked). `AnswerCard` renders the answer with `react-markdown` and `remark-gfm`, lets only the `sangam://` scheme past `defaultUrlTransform` (which would otherwise blank it), draws each such link as a `CitationChip`, opens every other link in a new tab with `rel="noreferrer"`, and wraps tables for scrolling. A `words` prop lets a screen that must show no codes (Sangam Pitch) substitute a plain word per kind.

**Citations the page did not load.** The index is only what the page loaded, so `useCitedIndex` (`features/ask/lib/useCitedIndex.ts`) wraps it: after each finished answer (`!isRunning`) `ChatPane` hands over every answer's text (`onAnswers`), `missingCitations` names the org, funder, score and activity ids the index lacks, and the hook fetches only those through the browser `call()` from `/api/orgs`, `/api/funders`, `/api/scores` and `/api/funder-activity`, each with repeated `ids=` parameters (at most 100 ids per lookup, each id asked once per page) and merges the rows into the index (a score's funder slug is resolved from the merged funders). A failed lookup is swallowed: the citation chip simply keeps its generic label.

**Memory cards in the chat.** `ChatPane` mounts `RememberCard` (`features/ask/components/RememberCard.tsx`) as soon as the agent is registered, always, so a first-question run already has its listener. It uses CopilotKit's `useInterrupt` (`renderInChat: false`) and is enabled only when the interrupt's value is made entirely of `remember` calls (`proposedMemories` accepts the payload as an object or a JSON string and returns `null` otherwise). Each proposed memory gets its own card ("Remember this for next time?") with its kind, an editable text box capped at `MAX_TEXT` = 500 characters and a line saying who will see it: "Only you" for a personal memory, or "Everyone in <org> … its stewards and admins can change it" when `org_id` is set. The person answers Save (`approve` if the text is unchanged, otherwise `edit` with `edited_action` carrying the new text), or "No, don't save" (`reject`); the run resumes with `{decisions}` only once every card has an answer, in order. While a card is open it reports `onPaused(true)`; `ChatPane` then refuses to send ("Answer Save or No above first"), because a question sent while the run waits is dropped by the server. The card says the memory can be changed or deleted in Settings; see the Settings memory card above and [Ask Memory](ask-memory.md).

**Free questions.** `MeOut.free_questions` (`{used, limit}`) is set only for someone outside every organisation. `ChatPane` then shows a "N of M free questions used" line (`FreeQuestionsLine`, inside the composer card), and once `used >= limit` replaces the box with a "used your free questions" notice (`FreeQuestionsSpent`) while past chats stay readable. After every run, refused ones too (`onRunEnd` runs in a `finally`, and a refused send's error is swallowed), the workspace re-reads `/api/me` (`refreshFreeQuestions`), because the server's count decides.

`WorkspaceLoader` wraps `SignedInWorkspace` in `next/dynamic`, so the workspace and the CopilotKit runtime under it download only when rendered; `SignedInWorkspace` mounts `AgentProviders` around `AskWorkspace`.

**The view is in the address.** `AskWorkspace` derives its screen from `?view=` (`viewFrom`: `ask`, `chats`, `funder-match`, `proposals`, `rfpwatch`, `vault`, `media`, defaulting to the chat; the `WorkspaceView` type lives in `lib/workspaceUrl.ts` and is re-exported by `Sidebar.tsx`), the open proposal from `?proposal=` and the Funder Match funder filter from `?funder=` (both `idParam`), and the chat from `?thread=` via `useUrlThread`. The thread list and the latest turn stay in component state. A sidebar pick writes `viewParams(view)`: the chat is the bare URL, and the previous screen's `proposal`, `funder` and `org` ids are cleared while `?thread=` is kept; picking the screen you are already on does nothing, except that inside one proposal it returns to the proposals list. Each view is a plain conditional in the render, so switching views unmounts the previous one and its local state. `ChatPane` is keyed by `threadId`, so picking or starting a chat remounts it (picking a thread or starting a new chat also switches back to `ask`). The first send of an unsent draft calls `markSent()`, writing the thread id into the address without a Back step. Reload and a shared link therefore land on the same screen. The right-hand `EvidenceRail` (hidden on narrow screens via `.evidence-rail-slot`) shows the latest turn: the phases of work, the sources behind the answer, and the SQL each `db_query` ran. `features/ask/lib/sources.ts` (`sourcesFor`) builds the source list from three grains and de-duplicates it by URL (or label when there is none): `fact` rows parsed from the `sources:` block that `db_query` appends to its result (a backend text contract), `web` entries from a `fetch_url` step's own `url` argument, and `entity` entries for the org, funder, activity or score that a citation marker in the answer points at, resolved through the `IndexPayload` (a score is labelled as Sangam's own rubric rather than a missing source). The rail shows at most `MAX_SOURCES` (10) and states the remainder as a count, and when a query carried no per-row source it says why and names the tables read. The sidebar shows the proposal count from `useProposals()`, and a Funder Match card can jump into Proposals with a `{id}` or `{funderId}` target, which `openProposals` writes as a pushed `?view=proposals&proposal=` or `&funder=`; inside `ProposalsView` the shell is keyed by the proposal id and the list by the funder filter, so a changed target remounts them. Choosing "Proposals" in the sidebar opens it with no target. RFP Watch gets two hooks back into the workspace: `onAsk` starts a fresh chat seeded with a question (`newChat(q)`), and `onFunderMatch` switches to the Funder Match view.

**Plain-words steps.** What a person reads while a tool runs comes from one shared module, `lib/stepLabels.ts`, over `lib/toolLabels.json`, which is generated: the words live beside each backend tool and `make tool-labels` copies them here (a backend test fails when the file is stale; see [Ask Sangam](ask-sangam.md)). `stepLabel(tool, args, result)` returns a `{label, detail}` pair, `null` for a hidden tool (`ls`), and `"Working"` for a tool with no entry; the detail fills `{arg}` placeholders from the call's arguments (with `host`, `file` and `count` filters, a " · " part whose argument is missing is dropped) and, for `compare_fit` and the quick scans, takes the funder or organisation name from the result's header instead of an id. `stepNote(result)` surfaces only a `REFUSED:` or `ERROR:` first line and turns it into words through `siteReason` ("the site refused", "page not found", "it timed out", "could not finish"). Three screens read it: Ask's `TraceCard` (folded to one line until opened, listing only visible steps), the `EvidenceRail`'s "What Sangam is doing" list (`phasesFor` in `lib/phases.ts` makes one phase per run of consecutive steps on the same tool, titled by its label and noted by the last step's detail; only phases that happened are shown), and Scout's `WorkingBoard`, failure and change-check summaries (`labelFor`, `stepNote`, `siteReason`). Because the labels are generic, an Import `run_import_now` step now reads "Importing · <funders> · <years>"; the open-calls and news distinctions live only in the approval card below.

### Sidebar and "coming soon" views

`features/ask/components/Sidebar.tsx` is the workspace rail. Expanded, it has a "+ New Chat" button and a scrolling area with three collapsible sections: **Recent Chats** (the first 5 threads, then "Show All N Chats →" which opens the `chats` view: `ChatsView`, every saved chat newest first, grouped by month, with a search that matches titles only because the conversations themselves live in the backend's checkpointer), **Use Cases** (Funder Match, Proposals, RFP Watch, Media & Signals) and **Context** (Doc Vault). Section open/closed state lives in the sidebar, not in each section, so the collapsed rail can reopen the sidebar already expanded at a chosen section. Collapsed (the default on viewports up to 768 px wide), it shows icon-only buttons (Lucide, styled by `.icon`). A **Tools** section pinned at the foot, with a link to `/import` ("Sangam Scout"), renders only when `canScout` is true; it is a real navigation, not an in-app view.

A feature that has not shipped is gated by the single set in `features/ask/lib/comingSoon.ts` (`COMING_SOON`, typed on `WorkspaceView`). A name in the set gets a "Soon" tag in the sidebar instead of its count, and `AskWorkspace` renders `ComingSoonView` (a title plus a "Coming soon" card) in place of the real view; deleting the name turns the feature on. **The set is currently empty** (`new Set<WorkspaceView>([])`): the mechanism and its branches remain, but nothing is gated. `proposals` was gated on 2026-10-15 and removed on 2026-10-16 ("Proposals are on for everyone", `docs/CHANGELOG.md`); `rfpwatch` was the last entry, and the RFP Watch screen (#232) is now the live view, so every signed-in user gets real Proposals and RFP Watch. The gate is still read in four places for Proposals: the `AskWorkspace` view branch, the sidebar tag, the Funder Match "Proposal" status filter (hidden while gated) and `MatchCard` (a disabled "Start a proposal" button with a "Coming soon" tag instead of `ProposalAction`), so re-adding `proposals` to the set switches all of them off together. RFP Watch is read in only two (the `AskWorkspace` branch and the sidebar tag). The signed-out `AskPreview` is static copy and still lists "RFP watch … Coming soon" by hand in its `SIGNED_IN_EXTRAS`; it does not read `COMING_SOON`, so that preview line is now out of date relative to the workspace.

**Threads.** Each chat has a client-generated UUID (the draft id from `useUrlThread`, or the one in `?thread=`). The thread list comes from `GET /api/threads` (`fetchThreads`), with `localStorage` (`sangam_threads_v1`) kept only as a title fallback and to show a just-started chat before its first turn reaches the server. A reopened chat loads `GET /api/threads/{id}/messages`; a 404 means an empty chat.

**One chat hook, three agents.** `lib/useAgentChat.ts` is shared by Ask (`useSangamChat` → `sangam_agent`, local agent id `sangam-chat-<thread>`), Scout (`sangam_ingest`, `sangam-import-<thread>`) and the proposal chat (`sangam_proposal`, `proposal-chat-<thread>`). It takes `(threadId, runtimeAgentId, prefix, loadHistory?)`, wraps CopilotKit's `useAgent` (80 ms throttle) and returns `turns`, `send`, `stop`, `isRunning`, `isReady`, `isLoadingHistory`, `laneOwners`. Behaviour worth knowing:

- Messages are folded into `Turn`s: a user message opens a turn; assistant tool calls become `TraceStep`s whose result is the matching `tool` message (a step with no result while the run is live is "running"); assistant prose is the answer — **except** prose from a message with a `subagentRunId`, which is a subagent's working and is dropped from the answer.
- `laneOwners` maps a subagent run to the `task` tool call that spawned it, built from `onSubagentStartedEvent`; it exists only for live runs, not for reloaded threads.
- History is loaded only after the agent is `isReady` and only if it has no messages, because messages set on the provisional agent are dropped. Composers are disabled until ready and history loaded.
- `send` adds the user message locally and calls `copilotkit.runAgent`; `stop` calls `copilotkit.stopAgent`.

### Funder Match, RFP Watch, Vault, Media

These views use client REST (`call()`), not the agent. Funder Match and RFP Watch both pick an organisation through `useOrgChoices` (`features/ask/lib/useOrgChoices.ts`): the page's `/api/me` result (`payload.me`) is passed down as a seed, so `getMe()` is called only when there is no seed; staff choose from every organisation in the payload, everyone else from their memberships, and a signed-in person with no organisation sees an explanatory card instead of data. A selector shows only when there is more than one choice. Funder Match keeps the chosen organisation in `?org=` (replace; a slug that is not one of the person's choices is ignored, so the first organisation is used), whereas RFP Watch keeps it in local state. `MediaView` (Media & Signals) takes the same seed through `useOrgChoices`, pages stories from `/api/news/stories` and hides a story for an organisation or funder through `/api/news/stories/{id}/hide`; `VaultView` lists and uploads the organisation's Doc Vault files (see below).

**Doc Vault (`VaultView`, `lib/vault.ts`).** `AskWorkspace` renders `VaultView` with the payload's organisations and `isStaff` from `payload.me`. The view loads `GET /api/documents?org=&limit=100` for the selected organisation (a failed or non-OK read shows the empty card rather than an error), uploads through a hidden file input limited to `VAULT_ACCEPT` (the extensions the backend's `storage.VAULT_TYPES` takes), and shows each row with its type, source and fetch date. **An upload never passes through the backend**: `uploadToVault` makes three calls, `POST /api/documents/uploads` (which returns a signed `upload_url`, `storage_path` and `content_type`), a `PUT` of the file straight to Supabase Storage, then `POST /api/documents` to record the landed file, because a Vercel Function's request-body cap is well below the size of an audited-accounts PDF. Refusals become plain messages: 503 "Document storage is not configured on this deployment", 403 no upload access, 415 a file type the vault cannot take (the backend's detail is appended). Deleting is **staff only and only for `doc_type === "vault_upload"` rows**: the Delete button appears for those, behind a confirm dialog, and `deleteFromVault` (`DELETE /api/documents/{id}`) maps 403, 404 and 409 ("still being used") to friendly text; this mirrors the backend rule that only staff delete an upload, and the backend still checks. `lib/vault.ts` is shared: step 2 of the proposal shell uses the same `listVault` and `uploadToVault` for the funder's form and for the files Sangam may read.

**Funder Match** (`FunderMatchView`, `views/funder-match/api.ts`) calls `GET /api/funder-matches?org=` for the org's latest saved run and `POST /api/funder-matches/runs?org=` to rerun it. The backend decides who may run it and who may hide funders; the list's `may_run` flag shows the "Rerun match" / "Run the first match" button and is passed to each card as `mayRun`, so members only view and open proposals. With no saved run the view shows a "No match saved … yet" card. Every funder is a compact `MatchRow` (rank among the visible rows, mark, funder type, a "Proposal" tag when one exists, a "Judged on N of 100" tag when the backend `held_back` a strong score on thin evidence, tier tag and score, and `CheckChips` for the 12A / 80G / audits / CSR-1 / FCRA registrations), all computed client-side from the one list. Bucket cards are Shortlist (the best 15 that pass the filters), Strong ("75 and above, on 65+ judged points"), Medium ("55 to 74, or thin evidence"), **Place unknown** (rows whose `card.look` is `place_unknown`: the theme fits but where the funder gives is not recorded, shown with "Place not recorded — check their site"; for a run saved before `match-v5`, which never computed the flag, the empty state says to run the match again) and Hidden (rows the org team set aside, which are left out of the visible ranking); there is no Low bucket in the view because funders scoring under 55 are not kept (a row's tier tag can still read "Low" or "Not scored"). Typed search looks across every bucket except Hidden. Filters are funder type, a Checks filter (all held / something missing) and, unless `proposals` is in `COMING_SOON`, a Proposal-status filter, plus a search over funder name, type and reasons; `useShowMore` pages the visible rows 15 at a time. Opening a row mounts `MatchCard`, which only then loads `GET /api/funder-matches/{id}/detail` (checks on record, the criteria with points or "not recorded, left out of the score", "judged on N of 100 points" and what would make the match stronger) and offers the proposal action, a link to the funder profile and, when `mayRun`, Hide / Restore (`PUT` / `DELETE /api/funder-matches/hidden/{funderId}?org=`), after which the row moves between the list and Hidden at once.

**RFP Watch** (`RfpWatchView`, `views/rfp-watch/`) is the Ask view for open calls for proposals, matched by the backend to the chosen organisation's theme domains. It loads `GET /api/rfps/feed?org=` and changes a call's state with `PATCH /api/rfps/{rfp_id}/matches/{org_id}` (`flagged`, `saved` or `dismissed`). The feed carries `can_act`, so people who cannot act (only the org's members and admins and staff can) see a read-only note instead of Save / "Not for us". Buckets are For you (open calls), Closing soon (deadline within `SOON_DAYS` = 30 days) and Saved (kept even after the deadline), narrowed by search and a theme filter and sorted soonest deadline first. A dismissed call, or an unsaved closed one, is removed locally; saved ones stay. Empty states point to Funder Match ("Most CSR money is given without an open call"), and an organisation with no theme domains is told no call can be matched. `CallCard` shows days left (urgent at 14 days), amount band, places and matching themes, only renders an `http(s)` link from model-extracted URLs (`safeHref`), and "Ask about this call" calls `onAsk` with a prepared question, opening a new Ask chat. Calls arrive in the feed from Scout's open-calls pull (see [Import / Scout UI](#import--scout-ui) and [RFP Watch](rfp-watch.md)).

Lists across the app use the pattern in `components/ui/ListPage.tsx`: `BucketCards`, one `FilterRow` of dropdowns, a `SearchBox`, and `ListMore` with `useShowMore` (client-side paging, used by the proposals list), `useCursorList` (server keyset paging, used by Media & Signals) or `usePagedList` (server limit/offset paging with an optional server-rendered `first` page, used by the Registry). `CLAUDE.md` and `docs/ARCHITECTURE.md` §9 require a new list page to reuse it rather than invent its own pills or stats.

### Proposals

Proposals are **server-backed**, shared by everyone in the organisation, and drafted through the `/proposal` agent; the earlier browser-only version (`store.ts`, `start.ts`, `localStorage`) no longer exists. The backend side is described in [Proposal Copilot](proposal-copilot.md) and [Proposal lifecycle](../workflows/proposal-lifecycle.md).

**State.** `views/proposals/api.ts` is the one client module. It keeps a module-level list of `ProposalItem` rows loaded from `GET /api/proposals` (every proposal the caller may read) behind `useSyncExternalStore`: the first subscriber triggers `reloadProposals()`, a failed load leaves an empty list, and every mutation (`startProposal`, `saveWork`, `rename`, `deleteProposal`, `advance`, `saveVersion`) calls it again. The workspace count, Funder Match cards and the list all read this one cache. The only browser storage left is `hadBrowserProposals()`, which reads the legacy `sangam.proposals.v1` key; if it holds anything, `ProposalsView` shows a notice that those proposals are not shown and must be started again from Funder Match. Nothing is migrated.

**Start and list.** A proposal is started from an open Funder Match card: when `mayRun` is true and the funder has no proposal yet, `MatchCard`'s "Start a proposal brief" asks for a name (prefilled "<funder> proposal") and calls `startProposal(org, funderId, title)` (`POST /api/proposals`), then opens it. If the funder already has proposals the button is "Open proposal →" (the one proposal, or the list filtered to that funder); a member with no proposal sees no button. `ProposalList` filters the cached rows client-side (bucket All / In progress / Ready, funder, organisation, started-in-last-N-days, search) with `useShowMore`.

**The shell and its steps.** `ProposalShell` loads one proposal with `GET /api/proposals/{id}` and renders a five-step stepper (`steps.ts`: *Can you apply?*, *Your documents and style*, *Make a case*, *Make a plan*, *Before you send it*; `CASE_STEP` = 3 and `PLAN_STEP` = 4). Which proposal is open comes from `?proposal=`, and "← All proposals" clears it. The server owns the step number (`work.stage`); the screen never advances itself. Every edit is a `PATCH /api/proposals/{id}/work` with dotted keys (`gates.<key>`, `sources`, `style`, `sections.<code>.text`, `facts.<k>.status`, …) and the response replaces `work` and `summary`. "Continue" calls `POST …/advance`; it is disabled while `summary.to_continue` is non-empty, and a 409 whose detail lists `missing` is shown as "To continue: …". A stepper button is enabled only for an editor, for a step other than the current one, and up to `summary.furthest`: an earlier step is a `stage` save, a later one is `POST …/advance?to=N`. An editor can also rename the proposal (`PATCH /api/proposals/{id}`) and delete it (`DELETE`, after a confirm dialog; its saved Word versions go with it while the Doc Vault files it read stay), which returns to the list.

- Step 1 (`GatesStep`): each funder requirement is answered Yes / We'll have it / No; a hard requirement answered No shows a stop line.
- Step 2 (`SourcesStep`): the funder's form (uploaded to the Doc Vault, accepted only as `.pdf` or `.docx` because that is what the backend's form reader opens, or "use Sangam's usual order"), the org's vault files to tick (a vault row that is only a web link, `has_file === false`, is not offered unless already ticked, with a note to upload the file), and the writing style (saved on blur). Uploading through this step reuses `lib/vault.ts`: a form upload saves `template` with `from: "upload"`, an ordinary one appends the new document id to `sources`. A file a reader flags as `looks_like_form` shows "Not read" and, when no form is set, a "Use it as the funder's form" button that moves it from `sources` to `template` in one save. The `Reading` card lists each file's reader (running / done with a fact count / failed with "Try again", plus the funder's own reader and public research); "Write the first draft" and "Read the files again" (shown as "Read the new files" once some files are read) are fixed messages (`WRITE_FIRST_DRAFT`, `READ_AGAIN`) sent to the proposal chat, which calls the reading tool. They are disabled while no send function is available (the chat is not ready, a turn is running or a question is open), and a failed reader's retry is also disabled while another reader runs. Steps 3 and 4's "Write <tab>" (and "Write the Summary") and step 5's "Rewrite those parts" are likewise fixed chat messages.
- Steps 3 and 4 (`SectionsStep`, one instance per step, each showing the template tabs and parts whose `step` matches; the Summary part is written last and stays locked until every other part has text): each part is a text box with numbered `[1]` source marks that `PartEditor` maps back to fact keys (`⟦k7⟧`), autosaved about 1.5 s after typing together with the part's `rev`. A 409 means someone else (a teammate or Sangam Pitch) saved first: the box takes their text and the person's own is kept beneath it to copy from. Elsewhere in the shell a 409 shows "<name> changed this … Showing their version" and reloads the proposal. Facts for the part are in a disclosure (`FactList`); a "Write <tab>" button asks the agent to draft it. Step 3 also carries the **Secondary research** card, whose buttons call REST directly rather than the chat (`POST …/research` to search, `DELETE …/research` to delete or start fresh), because a search can outlast the chat's stream; it shows the running readers, the brief (`ResearchBrief`) and the facts found by topic, each topic used or dropped whole. "Research deeper from your case" first fetches editable angles (`GET …/research/angles`; the person can remove them or add their own, up to 8, and angles the server dropped because they name the organisation or a person are listed) and then sends them to the chat as a `Research deeper: …` message, and only once parts A2 and A3 are marked done.
- Step 5 (`FinishStep`): *Fix first* and *Worth checking* lists, every fact the text uses with Confirm all, and `FinishCard`: "Smooth the language" (`POST …/polish`, refused with a 409 list of differences when a figure, place, name or gap changed), "Download as a Word file" and, when the funder's form is known, "Download in the <funder> form" (`POST …/versions`, with `{shape: "form"}` for the form; it saves the next version to the Doc Vault and opens a short-lived link from `/api/documents/{id}/file`). Sangam never sends anything to the funder.

**Concurrency and roles.** `can_edit` from the server turns the whole screen read-only for members ("Ask your organisation's admin…") and hides the chat. While any reader is running, or an editor is at step 2+ and the chat is not yet ready to send (`send === null`, because readers are claimed and parts saved mid-turn), the shell polls the proposal every 5 s so teammates see reading progress; `TellSangam` also reloads it when a chat turn ends, since a turn may have saved or moved the step.

**The proposal chat (`TellSangam`, "Sangam Pitch").** It floats over the page in a panel opened by a "Sangam Pitch" button (an editor-only control; the panel is hidden rather than unmounted, so a turn keeps streaming while it is closed, and a step button that sends a message opens it). It uses `useAgentChat(proposal.thread_id, "sangam_proposal", "proposal-chat", …)`. The thread id is per user (`proposal-<id>-<user id>`), so each editor has a private chat; history comes from `GET /api/proposals/{id}/messages` (404 → empty). It sends the current screen (step, selected text and, on steps 3 and 4, the open part) as AG-UI context under the exact description `"What the person is looking at"`, which the backend's `ProposalContext` looks up, and it hides `⟦k…⟧` fact marks in answers. `QuestionCard` answers the agent's interrupts through `useInterrupt` (`renderInChat: false`) for `proposal_question` and `proposal_suggestion` payloads; a reply comes from the card's buttons ("Later" frees the question) or from the chat box. Step buttons can send fixed messages only while the chat is ready, no turn is running and no question is open.

## Import / Scout UI

`/import` (`app/(agent)/import/page.tsx`) is `force-dynamic`, redirects people who may not use Scout (or whose `/api/me` call fails) to `/ask`, and renders `ImportLoader`, which lazy-loads `ImportPage` with `ssr: false` (it reads the screen width). The route does not read `?thread=`; the browser does. `ImportPage` mounts `AgentProviders` and `ImportShell`, which gets the open thread from `useUrlThread(newImportId, {valid: isImportId})` (`^import-[0-9a-f-]{36}$`, so a malformed `?thread=` becomes a fresh draft), lists past runs (`GET /api/ingest/threads`), and keeps a just-started thread listed until the server lists it (it re-fetches 3 s after the first send, since the server titles the thread when the run starts). Picking a past run is a pushed `?thread=` (a Back step) and "new import" is the bare `/import`; the first send of a draft is named in the address with a replace. The thread list starts collapsed on phones and collapses again after a pick.

`ImportView` loads the page's panels with **one** request, `GET /api/ingest/overview` (research done recently, sources, runs, queue, source proposals, access, vault files), because separate calls could each hit a cold backend instance. It derives `ImportAccess` (`{staff, stewardOf, orgs}`, built by `accessOf` in `lib/access.ts`) from the overview's `me` and passes it to `ScoutChat`; until the overview answers the access is empty (`NO_ACCESS`), so no task cards are offered. `lib/access.ts` is the one place the screen's role rules live, and it only shapes the screen (the backend refuses again): `canUseScout(me)` (staff, or a steward of any org) is the route and sidebar gate, and `tasksFor(access)` gives **staff four tasks (funder, NGO, news, calls), stewards funder / NGO, anyone else none**. `access.orgs` (every membership) drives the organisation selector in the source picker, which appears only with more than one organisation. Staff additionally see "Team tools" (source groups, run history, source proposals — unrelated to grant Proposals) and the `WaitingForYou` queue in the right rail.

`ScoutChat` is the one component that holds the Import conversation:

- **Task cards and pulls.** Before the first turn it shows task cards (research a funder, check an NGO, get the latest news, check open calls; filtered by `tasksFor(access)`) over the composer. Picking a card only writes `leadIn(task)` into the draft (`lib/composePrompt.ts`). `news` and `calls` are *pulls* (`isPull`): fixed pulls that read no chosen sources, so no source picker is required before sending, whereas funder and NGO research blocks Send until something is ticked (`nothingChosen`) and shows the picker in the right `ScoutRail` (inline on narrow screens). After the first turn the rail instead shows "Reading from" and, for staff, the waiting queue.
- **Start → Working → Review → Done.** Once a turn has started, the step shown in `ScoutRunPanel` is derived on the client: working while `isRunning` (stays on review once a review was answered, so the save does not rewind the bar), review while a review card is open or `DoneReport` reports organisations still pending, and done once something was saved or the run produced no organisations. A turn that researched organisations, or read a workbook, Doc Vault or ran `run_import_now`, gets a marker in the thread and the pinned panel. `WorkingBoard` renders researcher lanes from `boardOf(steps, …, laneOwners)`; refusals and failures are surfaced per turn by `failuresOf`.
- **Pause cards.** The backend pauses the run with an interrupt, and three components answer it via CopilotKit's `useInterrupt`: `SourcesCard` (`choose_sources`, or auto-answered from a `preset` chosen on the Start step), `SaveQuestions` (`promote_research`, rendering `ReviewCard`; it resolves with `{decisions, slug}` so several parallel writers paused at once can be addressed by slug), and `ImportApproval` (`run_import_now`). `ImportApproval` renders one of three cards chosen from the pause's `sources` argument: an open-calls card when it contains `funder_calls` ("Check open calls?", with a line naming the funders and the per-funder cost, and a note that the calls are added to RFP Watch), a news card when it contains `tavily_news` (with a plan line fetched from `/api/ingest/news-runs/plan`), and otherwise the generic "Write this import to the catalog?" card. All resolve with `{decisions: [{type: approve|reject}]}`. The review card's rows (`ReviewCard`, and `DoneReport` for what was saved) come from `ReviewFields.tsx`: an `Answer` shows a topic, year and facts (money formatted with `formatInr`) with a "Confirmed", "Claimed" or "Self-reported" toggle whose disclosure shows the quote and a note (a self-reported fact has no certificate behind it; a claimed one is only a third party's word, such as a news site or Wikipedia, and is saved marked unverified); a `Missing` row says "Not mentioned" or "Couldn't read" (a scan or blocked page, worth opening yourself). Findings from a staff workbook cite the made-up host `staff-sources.sangam.invalid` and render as "Your team's spreadsheet" rather than a link; a private finding reads "Your document: …" and, when `held`, is tagged "From your documents · not saved"; only `http(s)` source URLs become links, re-checked here because they come from the open web. The trace no longer distinguishes these pulls (the shared step label is just "Importing", see Plain-words steps). The cards render with `renderInChat: false` into a single DOM node that `ScoutChat` portals into whichever layout is visible, because a run keeps only the listeners it started with. Each card mounts `PauseSignal`, which tells the parent a question is open.
- **Stuck detection.** `useRunPause` subscribes to the agent for the interrupt custom event and `RunFinished` with outcome `interrupt`, recording the tool awaited (the record is cleared when a new run starts or fails). If the run is idle, no card reported itself open, and a pause is recorded, the composer disables itself with "waiting for you … but the card did not open. Start a new chat".
- **Ticked sources.** Sources ticked before the first message are sent as AG-UI context via `useAgentContext` with the exact description `"Sources the person ticked for this Import run"`; the backend's `TickedSources` middleware matches that string, so changing it silently makes the supervisor re-ask.
- **Mid-run questions.** While the run is going, a message is *not* sent to the agent: `askLive` POSTs `/api/ingest/threads/{id}/ask-live` with the question and the lane/tool state, and the backend answers from run state. If it classifies the text as an instruction, it is held and sent as the next message once the run has ended and no card is open (after a 300 ms settle).

## Markdown rendering

Agent answers, Scout replies, research briefs and funder mandates are model- or web-written markdown, so they all go through `react-markdown` with `remark-gfm` and one shared guard, `noImages` in `lib/markdown.tsx`. It replaces every `img` with its alt text (or nothing), because an `<img>` loads with no click and could carry data out in its URL. Five components render markdown today (`AnswerCard`, `ScoutReply`, `ResearchBrief`, `BriefArticle`, `FunderMandate`) and each spreads `...noImages` into its `components`. `lib/__tests__/markdown.test.tsx` pins this: it renders a planted image through `AnswerCard`, `ResearchBrief` and `ScoutReply` and expects no `<img>`, and it scans the app's `.tsx` sources so that any new `<ReactMarkdown>` without `...noImages` fails. The rest of the policy is per surface: `ScoutReply` also sets `skipHtml` and the default URL transform (no raw HTML, no `javascript:` links) and opens links with `noopener noreferrer`; `AnswerCard` additionally lets the `sangam://` citation scheme through (see Citations in answers). A new markdown renderer must use `noImages`.

## Design rules

- The design system is a claude.ai artifact of the "Design System" type, **"Sangam Design System v2"** (built 8 Oct 2026 from the repo after PR #97; it began as a Claude Design project and replaces the first "Sangam Design System" one). It is the system of record: a new token, size, colour or component look is agreed there first, and the repo never invents one the design system lacks. A PR that changes `frontend/components/` or a screen its UI kit recreates updates the design system in the same PR. `docs/DESIGN_SYSTEM.md` still states there is **no automatic sync**: `/design-sync` does not fit a repo with no compiled component package, so the sync is done by hand (repo → design system in the same PR, or design system → repo after a decision made there, with `.design-sync/NOTES.md` as background), and the doc gives the procedure and mapping tables. Writing to the design system needs its owner's agreement.
- **Tokens map one to one.** They are CSS variables in `app/globals.css` with the same names as the design system's token files, so a token change is a copy of values. `tokens/colors.css` (including the `--chart-*` colours, one per spend domain), `typography.css` and `spacing.css` map to the `:root` ramps, `--fs-*`/`--font-*` and the radii/shadow/`--page-max`/`--page-pad`/`--nav-h` variables; `tokens/base.css` maps to the hand-written classes (`.btn`, `.card`, `.tag`, `.pill`, `.seg`, `.input`, `.dialog`, `.eyebrow`, `.page`, `.measure`, `.reading`, `.nav-link`) and Ask's `.answer-*`, `.trace-*` and `.composer-*`. Five more design-system files cover feature styling and are imported in this order after `base.css` by its `styles.css`; in the repo all of them are sections of the one `globals.css`: `scout.css` (Sangam Scout's classes and the change check's `.check-*`), `registry.css` (the Registry list's `.reg-*`, the profile `.profile-*` and brief `.brief-*` classes, the Giving charts' `.chart*`, `.pill-tabs`, `.btn-ondark`), `registry-row.css` (the Registry row's population chips, `.reg-row-line`, `.reg-row-label`, `.reg-more` and the `data-active` tag edge), `site.css` (the Nav's `.nav-links` and phone menu, Home's `.home-step*`) and `workspace.css`, imported last (the Ask workspace's use-case screens: Funder Match's `.fm-*`, RFP Watch's `.rfp-*`, Sangam Pitch's `.pr-*` and Media & Signals' `.story-*`, which a Registry profile's news also uses). The list-page classes (`.bucket-card`, `.filter-row`, `.search-box`, `.list-*`) belong to `base.css` and `.toast` is there too. The Nav's Resources dropdown (`.nav-dd*`) and the Articles cards (`.article-*`) are further `globals.css` classes, as are the spend map's `.spend-map-*`. The design system also carries tokens the repo does not use yet (`--surface-*`, `--space-*`, motion, …). The `@theme inline` block at the end of `globals.css` re-exposes the repo's tokens as Tailwind utilities and changes only when a token is added or removed. Components, by contrast, are translated rather than copied: the design system holds plain-JSX references, the repo uses TypeScript on Radix and Tailwind, so a component change means matching look and behaviour on both sides. `ProfileHero` is the repo counterpart of the design system's `HeroFacets`; `Home.jsx`, `Registry.jsx` and `Profile.jsx` in its UI kit correspond to `HomePage`/`HeroSlides`, `RegistryClient` and the profile pages.
- Styles go in classes in `globals.css` rather than inline `style={{}}` (older code such as `AskWorkspace` and `AskPreview` still has inline styles). The workspace rail's classes (`.rail-*`, `.ask-sidebar`, `.soon-card`) live there too.
- Corners: pill for buttons/chips/single-line inputs, 14 px (`--radius-surface`) for cards and dialogs, 8 px (`--radius-row`) for rows. Type sizes only 12/14/16/20/24/36 (`--fs-*`). Text must meet WCAG AA; terracotta text is `--color-accent-750`. Icons are Lucide, styled by `.icon` classes. One `--page-max` (1160 px) column.
- Wording: "CSO" in data/registry UI, "NGO" in marketing copy, "vetted" not "hand-vetted".
- Reuse an existing token or component before asking the design system for a new one. Verification for UI changes is `npm run lint`, `npm test`, `npm run build`, then `make smoke`.

## Tests

The frontend has a Vitest suite (`npm test`; `npm run coverage` as CI runs it, gated by `codecov.yml`). `frontend/vitest.config.mts` defines two projects: `*.test.ts` run in node for pure modules (`workspaceUrl`, `filtersUrl`, `rows`, `sources`, `access`, `rest`, the proposal `steps`), and `*.test.tsx` run in jsdom with `frontend/tests/setup.ts`, which mocks `next/navigation` (a mutable `navigation.search`, so a test can set the address) and `next/link`, so a test that renders must be `.tsx`. The tests worth knowing when changing the screens: `lib/__tests__/url-hooks.test.tsx` and `back-navigation.test.ts` (the URL-state contract: push versus replace, defaults out of the address, invalid ids ignored, round trips), `features/ask/__tests__/AskWorkspace.test.tsx` (which view is up and what the sidebar and views write to the address), `features/ask/lib/__tests__/useCitedIndex.test.tsx` and `sources.test.ts`, `lib/__tests__/markdown.test.tsx` (images never load; every `<ReactMarkdown>` uses `noImages`), the Funder Match (`FunderMatchView`, `MatchRow`, `MatchCard`), RFP Watch and proposal tests (`ProposalShell.test.tsx` covers advance, rename, delete, research and conflict handling), `features/ingest/__tests__` (Scout, pause cards, run-pause), `lib/__tests__/copilotkit-access.test.ts` and `copilotkit-gate.test.ts` (the proxy's route allow-list and thread-owner gate), `features/registry/__tests__` (`RegistryClient.test.tsx` mocks `fetchRegistryPage` and feeds a `RegistryPage`, so it pins that picks are asked of the server at once and counts and options come from the response; `filtersUrl.test.ts` covers the URL and query rules), `components/ui/__tests__/ListPage.test.tsx` (`usePagedList`: first page without a fetch, next offset, stale answers dropped, errors) and `features/auth/__tests__` (including a login form with no Supabase keys), `lib/__tests__/stepLabels.test.ts` (labels, details, refusal and failure wording), `features/resources/__tests__` (the article reader's host and excerpt rules, the Articles page and the Resources tabs), and the profile tests under `features/registry/profile/__tests__` (the funder tabs, Giving charts, India money) and `spend-map/__tests__` (share buckets, boundaries, the card and its panels). Type errors surface in `npm run build`, not in `next dev`.

## Planned change: dropping CopilotKit (not shipped)

The plan's motive is operational: the relay's `InMemoryAgentRunner` buffers every event of a running stream, and each event carries a copy of its LangGraph source event, so a 30-minute 8-organisation Import ran the Next.js process out of memory and the backend then cancelled the run on "client disconnected". M3 would add `lib/agui/{AgentProvider,useAgent,useInterrupt}` over `@ag-ui/client`'s `HttpAgent`, point it at `NEXT_PUBLIC_API_URL + "/agent"` or `"/ingest"`, keep `useAgentChat`'s return shape so Ask and Scout do not change, delete the proxy route and both CopilotKit packages, and send ticked sources as the `context` field of a run. The trade-off accepted: a reload mid-run shows the saved checkpoint instead of rejoining a relay buffer. `AGENT_URL` would remain only as the server REST base. The plan predates the proposal chat, so it does not cover `sangam_proposal`, `TellSangam` or `QuestionCard`, which also use CopilotKit hooks. Until M3 lands, any change to the chat path must account for the proxy route, its 1800 s `maxDuration` and the `AGENT_URL` suffix rule.

## Gotchas for changes

- A new route-level page needing the user's data should be `force-dynamic` and use `apiGet`; anonymous-cacheable pages must not depend on the session, because `revalidate: 300` is applied exactly when there is no `Authorization` header.
- New browser fetches should use `call()` from `lib/api/rest.ts` (or `authHeaders()` with `NEXT_PUBLIC_API_URL`); never put the token in a server-cached request.
- A new list that can grow should page on the server: reuse `usePagedList` (offset) or `useCursorList` (cursor) with `ListMore` and put filter rules in the backend, as the Registry does; do not ship every row and filter in the browser. A backend filter added without a matching URL param in `filtersUrl.ts` is invisible to Back and shared links.
- Anything that wraps the agent hooks needs `AgentProviders` above it, and the agent must be registered (`isReady`) before `useInterrupt` cards are mounted — `ScoutChat` and `TellSangam` render them only once `isReady`.
- A new CopilotKit route method the chat client starts calling is a 404 until it is added to `SERVED` in `lib/copilotkit-access.ts` (and the test); do not open the `threads/*` or `memories/*` routes, which would serve other users' runs from the relay's memory. A route that replays or stops a run by thread id must also go through the owner check in `gateRoute`, which depends on the backend's `/api/threads/{id}/owned`.
- A new agent tool needs its plain-words label on the backend and a `make tool-labels` run; the frontend does not edit `lib/toolLabels.json` by hand, and a tool missing from it shows as "Working" in the trace and the rail.
- A new chat agent needs a registration in the proxy route, a matching `prefix`/`runtimeAgentId` pair for `useAgentChat`, and (if it reads screen context) an exact context description string shared with the backend.
- `@ag-ui/client` is pinned at `0.0.59` for CopilotKit's types; bumping it may change `subagentRunId` on messages or the `onSubagentStartedEvent` callback that the lane board depends on.
- A new screen state that Back should undo goes through `setUrlParams` (push) and one that is only a filter goes through `setUrlParams(..., "replace")`; do not use `router.push` on `/ask`, because it is `force-dynamic` and would refetch the whole page. Validate ids read from the address (`idParam`, `oneOf`, `isAskThreadId`, `isImportId`) before using them, and put the parse and write rules in a pure module with a node test, as `workspaceUrl.ts` and `filtersUrl.ts` do.
- A sidebar pick must go through `viewParams`, or the previous screen's `proposal`, `funder` and `org` ids will leak into the next one.
- Thread ids differ by product: Ask uses a bare UUID, Import uses `import-<uuid>`, proposals use `proposal-<id>-<user id>`; the Import URL validator depends on the Import shape.
