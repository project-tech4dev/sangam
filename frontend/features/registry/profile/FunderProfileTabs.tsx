"use client";

import { PillTabs } from "@/components/ui";
import { useUrlTab } from "@/lib/useUrlTab";
import type { FunderProfile } from "@/lib/api";
import { FunderGiving } from "./FunderGiving";
import { FunderMandate } from "./FunderMandate";
import { FunderPartners } from "./FunderPartners";
import { FunderReach } from "./FunderReach";
import { NewsSocial } from "./NewsSocial";
import { ResearchSources } from "./ResearchSources";

const TABS = [
  { id: "mandate", label: "Mandate" },
  { id: "giving", label: "Giving" },
  { id: "reach", label: "Reach" },
  { id: "news", label: "News & social" },
  { id: "research", label: "Research & sources" },
];

export function FunderProfileTabs({ profile, briefHref }: { profile: FunderProfile; briefHref: string | null }) {
  const { funder, partners } = profile;
  const hasPartners = partners.total > 0;
  const tabs = hasPartners
    ? [...TABS.slice(0, 2), { id: "partners", label: `Partners · ${partners.total}` }, ...TABS.slice(2)]
    : TABS;
  const [urlTab, setTab] = useUrlTab([...TABS.map((t) => t.id), "partners"]);
  // Partners has a tab only when there are some; an old ?tab=partners link opens Giving instead.
  const tab = urlTab === "partners" && !hasPartners ? "giving" : urlTab;
  return (
    <div className="profile-tabs">
      <PillTabs tabs={tabs} active={tab} onPick={setTab} variant="board" label="Profile sections" />
      {tab === "mandate" && (
        <FunderMandate
          funder={funder} eligibility={profile.eligibility} openCalls={profile.open_calls}
          programs={profile.programs} hiddenContacts={profile.hidden_contacts}
        />
      )}
      {tab === "giving" && (
        <FunderGiving
          spend={profile.spend} csrYears={profile.csr_years}
          domainSpend={profile.domain_spend} themeSpend={profile.theme_spend} programs={profile.programs}
          parent={funder.parent} indiaCsr={funder.india_csr} partnerCount={partners.total}
          onPartners={() => setTab("partners")} indiaMoney={profile.india_money}
          filings={profile.filings} projects={profile.projects} projectCounts={profile.project_counts}
        />
      )}
      {tab === "partners" && <FunderPartners slug={funder.slug} partners={partners} />}
      {tab === "reach" && (
        <FunderReach metrics={profile.metrics} footprint={profile.footprint} stated={profile.stated}
          slug={funder.slug} hasPlacedSpend={profile.has_placed_spend} />
      )}
      {tab === "news" && <NewsSocial stories={profile.news} counts={profile.stories} name={funder.name} />}
      {tab === "research" && (
        <ResearchSources documents={profile.documents} research={profile.research} briefHref={briefHref} />
      )}
    </div>
  );
}
