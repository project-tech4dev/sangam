"use client";

import { useRef, useState } from "react";
import { OrgMembersList } from "./OrgMembersCard";
import { Button } from "@/components/ui/button";
import { OrgPicker, type OrgOption } from "@/components/ui/OrgPicker";
import { membersRequest, orgsRequest, type OrgMember } from "./members-api";

export function StaffMembersCard({ orgs, meId }: { orgs: OrgOption[]; meId: string }) {
  const [org, setOrg] = useState<OrgOption | null>(null);
  const [members, setMembers] = useState<OrgMember[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const picked = useRef<number | null>(null);

  async function pick(next: OrgOption) {
    setOrg(next);
    setMembers(null);
    setError(null);
    picked.current = next.id;
    const result = await membersRequest(next.id);
    // A slow answer for an organisation no longer picked must not land on the current one.
    if (picked.current !== next.id) return;
    if ("error" in result) setError(result.error);
    else setMembers(result.members);
  }

  return (
    <section className="flex flex-col gap-4 rounded-lg border border-neutral-300 bg-white p-5">
      <div>
        <h2 className="text-lg font-semibold">Organisation members</h2>
        <p className="text-sm text-neutral-600">
          Choose an organisation to manage its members. A person needs to have signed in to Sangam once before
          they can be added.
        </p>
      </div>
      <OrgPicker orgs={orgs} value={org} onPick={pick} search={orgsRequest} />
      {org && error && (
        <div className="flex items-center gap-3">
          <p className="text-sm text-terracotta-750">{error}</p>
          <Button size="sm" variant="secondary" onClick={() => pick(org)}>Try again</Button>
        </div>
      )}
      {org && members && (
        <div className="border-t border-neutral-200 pt-4">
          <OrgMembersList key={org.id} orgId={org.id} meId={meId} initialMembers={members} />
        </div>
      )}
    </section>
  );
}
