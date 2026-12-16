"use client";

import Link from "next/link";
import { ListMore } from "@/components/ui";
import type { PartnerGroupPage } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { countryName } from "./FunderIndiaMoney";
import { distinctLines, usePartnerGroups } from "./partnerGroups";
import { Card, Empty, PTag, SourceLink } from "./shared";

export function FunderPartners({ slug, partners }: { slug: string; partners: PartnerGroupPage }) {
  const { groups, busy, more } = usePartnerGroups(partners, `/api/funders/${slug}/partners`);
  return (
    <div className="profile-tab">
      <Card
        kicker={`Partners · ${partners.total}`}
        aside={partners.total > 0 ? (
          <span className="muted profile-sm">
            {partners.in_registry} in the Registry{partners.has_amounts ? "" : " · no amounts published"}
          </span>
        ) : undefined}
      >
        {partners.total === 0 && <Empty>No partners recorded yet.</Empty>}
        {groups.map((g) => {
          return (
            <div key={g.key} className="profile-line profile-line-tight">
              <div className="profile-row">
                {g.org_slug ? (
                  <Link href={`/registry/${g.org_slug}`} className="profile-strong">{g.name}</Link>
                ) : (
                  <strong>{g.name}</strong>
                )}
              </div>
              {distinctLines(g).map((line) => (
                <div key={line.id} className="profile-row profile-metric">
                  <PTag>{line.fy_is_dated ? line.fiscal_year : "undated"}</PTag>
                  {line.recipient_country && line.recipient_country !== "IN" && <PTag>{countryName(line.recipient_country)}</PTag>}
                  {line.duplicate_of != null && <PTag>repeats a filed grant · not counted</PTag>}
                  {line.amount != null && <span className="muted">{formatMoney(Number(line.amount), line.amount_original, line.currency)}</span>}
                  {(line.project_name || line.program_name) && (
                    <span className="muted profile-sm">{line.project_name ?? line.program_name}</span>
                  )}
                  <SourceLink url={line.source_url} />
                </div>
              ))}
            </div>
          );
        })}
        {partners.total > groups.length && (
          <ListMore shown={groups.length} total={partners.total} onMore={more} page={20} busy={busy} />
        )}
      </Card>
    </div>
  );
}
