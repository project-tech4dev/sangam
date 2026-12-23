"use client";

import { useEffect, useMemo, useState } from "react";
import type { MeOut } from "@/lib/api";
import { getMe } from "@/lib/api/rest";

export type OrgChoice = { id: number; slug: string; name: string };

/** Staff pick from every organisation; everyone else from the ones they belong to. Asks /api/me only without `seed`. */
export function useOrgChoices(orgs: OrgChoice[], seed: MeOut | null = null) {
  const [me, setMe] = useState<MeOut | null>(seed);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    if (seed) return;
    getMe().then(setMe, (error: Error) => setProblem(error.message));
  }, [seed]);

  const choices: OrgChoice[] = useMemo(() => {
    if (!me) return [];
    if (me.is_staff) return orgs.map(({ id, slug, name }) => ({ id, slug, name }));
    return me.memberships.map((m) => ({ id: m.org_id, slug: m.org_slug, name: m.org_name }));
  }, [me, orgs]);

  const stewarded = me?.memberships.filter((m) => m.role === "steward").length ?? 0;
  const label = me?.is_staff ? "Organisation · all" : stewarded > 1 ? `Organisation · ${stewarded} you steward` : "Organisation";

  return { me, choices, label, problem };
}
