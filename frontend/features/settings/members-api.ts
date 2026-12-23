import { authHeaders } from "@/lib/api/auth-headers";
import { call } from "@/lib/api/rest";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8010";

export const ROLES = ["admin", "member", "steward"] as const;

export type OrgMember = { user_id: string; display_name: string | null; email: string; role: string };

export const selectClass = "h-8 rounded-full border border-neutral-300 bg-white px-2 text-sm";

export async function membersRequest(
  orgId: number,
  method = "GET",
  path = "",
  body?: object,
): Promise<{ members: OrgMember[] } | { error: string }> {
  try {
    const res = await fetch(`${API}/api/orgs/${orgId}/members${path}`, {
      method,
      headers: { ...(await authHeaders()), "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    const payload = await res.json();
    if (!res.ok) return { error: typeof payload.detail === "string" ? payload.detail : "Something went wrong." };
    return { members: payload };
  } catch {
    return { error: "Could not reach Sangam. Try again." };
  }
}

export type OrgOption = { id: number; name: string; slug?: string };

export const ORG_LIST_LIMIT = 10;
export const ORG_SEARCH_LIMIT = 50;

export async function orgsRequest(q: string): Promise<{ orgs: OrgOption[]; more: boolean } | { error: string }> {
  try {
    const rows = await call<Required<OrgOption>[]>(`/api/orgs?limit=${ORG_SEARCH_LIMIT + 1}&q=${encodeURIComponent(q)}`);
    const orgs = rows.slice(0, ORG_SEARCH_LIMIT).map((o) => ({ id: o.id, name: o.name, slug: o.slug }));
    return { orgs, more: rows.length > ORG_SEARCH_LIMIT };
  } catch {
    return { error: "Could not search organisations. Try again." };
  }
}
