import { authHeaders } from "@/lib/api/auth-headers";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8010";

export type AskMemory = {
  id: number;
  org_id: number | null;
  org_name: string | null;
  kind: "org_profile" | "funder_status" | "preference";
  text: string;
  saved_at: string;
  can_change: boolean;
};

/** PATCH returns the row, DELETE nothing; a 404 means it is gone or no longer the caller's to change. */
export async function memoryRequest(
  id: number,
  method: "PATCH" | "DELETE",
  text?: string,
): Promise<{ row: AskMemory | null } | { error: string }> {
  try {
    const res = await fetch(`${API}/api/ask-memory/${id}`, {
      method,
      headers: { ...(await authHeaders()), "Content-Type": "application/json" },
      body: text === undefined ? undefined : JSON.stringify({ text }),
    });
    if (res.status === 404) return { error: "That memory is gone, or you can no longer change it." };
    if (!res.ok) return { error: res.status === 422 ? "Write 1 to 500 characters." : "Something went wrong." };
    return { row: method === "PATCH" ? await res.json() : null };
  } catch {
    return { error: "Could not reach Sangam. Try again." };
  }
}
