"use client";

import { OrgPicker } from "@/features/settings/OrgPicker";
import { ORG_LIST_LIMIT, type OrgOption } from "@/features/settings/members-api";
import type { OrgChoice } from "../lib/useOrgChoices";

/* Which organisation a use-case view shows: fixed when you have one; staff list 10 and search every one. */
export function OrgSwitch({
  choices,
  label,
  staff,
  value,
  onPick,
}: {
  choices: OrgChoice[];
  label: string;
  staff: boolean;
  value: OrgOption | null;
  onPick: (org: OrgOption) => void;
}) {
  if (choices.length === 0) return null;
  if (choices.length === 1) {
    return (
      <div className="fm-org-pick">
        <span className="eyebrow">Your organisation</span>
        <span className="fm-org-fixed">{choices[0].name}</span>
      </div>
    );
  }
  return (
    <div className="fm-org-pick w-80 max-w-full">
      <span className="eyebrow">{label}</span>
      <OrgPicker
        orgs={staff ? choices.slice(0, ORG_LIST_LIMIT) : choices}
        value={value}
        onPick={onPick}
        label={label}
        searchAll={staff}
        boxClass="input focus-within:border-(--color-accent-2-600)"
      />
    </div>
  );
}
