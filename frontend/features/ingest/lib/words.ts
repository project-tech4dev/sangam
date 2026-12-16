import { siteReason, stepNote } from "@/lib/stepLabels";
import type { ResearchRecord } from "./types";

/** Staff never see engine words; every Import label for one comes from here. */
export const KIND_LABEL: Record<string, string> = { funder: "Funder", org: "NGO" };

export const kindLabel = (kind: string) => KIND_LABEL[kind] ?? "Organisation";

type Shelf = { label: string; tag: string };

/** How a refresh row's stopped_reason starts: REFRESH_REASON in backend/app/ingest/refresh/delta.py. */
export const REFRESH_REASON = "A refresh";

/** What happened to one research row, as staff read it. */
export function researchState(r: ResearchRecord): Shelf {
  if (r.status === "not_found") return { label: "Couldn't find it", tag: "tag-outline" };
  if (r.status === "wrong_entity") return { label: "Found a different organisation", tag: "tag-outline" };
  if (r.saved_at && !savedSinceResearch(r)) return { label: "New research, not saved", tag: "tag-neutral" };
  // A refresh row inherits the profile it updates, so only its own save makes it saved.
  const refresh = r.stopped_reason?.startsWith(REFRESH_REASON) ?? false;
  if (r.saved_at || (!refresh && (r.resolved_funder_id || r.resolved_org_id))) {
    return { label: "Saved", tag: "tag-accent-2" };
  }
  return { label: "Not saved", tag: "tag-neutral" };
}

/** Whether the save covers the row's findings: a same-day re-run rewrites the row after it (#222). */
export function savedSinceResearch(r: ResearchRecord): boolean {
  if (!r.saved_at) return false;
  const saved = Date.parse(r.saved_at);
  const researched = Date.parse(r.researched_at);
  return Number.isNaN(saved) || Number.isNaN(researched) || saved >= researched;
}

/** The profile a saved row became, or null when it has none yet. */
export function profileHref(r: ResearchRecord): string | null {
  if (r.resolved_funder_id) return `/registry/funders/${r.resolved_funder_id}`;
  if (r.resolved_org_id) return `/registry/${r.resolved_org_id}`;
  return null;
}

export type PageOutcome = "opening" | "read" | "blocked" | "scanned";

/** How one page or document went, in words with no status codes in them. */
export function pageOutcome(result: string | null, running: boolean): { state: PageOutcome; text: string } {
  if (result === null) return running ? { state: "opening", text: "Opening…" } : { state: "blocked", text: "Couldn't open" };
  if (/most likely scanned/i.test(result)) return { state: "scanned", text: "Scanned — no text to read" };
  const note = stepNote(result);
  if (note === null) return { state: "read", text: "Read" };
  const why = siteReason(result.trim().split("\n")[0] ?? "");
  return { state: "blocked", text: why ? `Couldn't open — ${why}` : "Couldn't open" };
}
