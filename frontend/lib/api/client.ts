/* Transport to the FastAPI backend, used from server components. */

import { serverAuthHeaders } from "./auth-headers.server";

const BASE =
  process.env.AGENT_URL?.replace(/\/agent$/, "") ??
  process.env.NEXT_PUBLIC_API_URL ??
  "http://localhost:8010";

export class NotFoundError extends Error {
  constructor(path: string) {
    super(`not found: ${path}`);
  }
}

// A signed-out read is the same for every visitor (RLS as anon), so it can come from Next's data
// cache, refreshed in the background, instead of waiting on a backend that may be starting cold.
// Not in development, where nobody is signed in and a fresh Import save should show at once.
const ANON_REVALIDATE_SECONDS = 300;
const CACHE_ANON = process.env.NODE_ENV === "production";
// Headers are part of the cache key, so each deploy starts clean instead of serving the last one's shapes.
// Shared with the backend's RATE_LIMIT_FRONTEND_TOKEN so these reads, which all leave from one address, are not counted as one visitor.
const FRONTEND_TOKEN = process.env.RATE_LIMIT_FRONTEND_TOKEN ?? "";
const BUILD = process.env.VERCEL_DEPLOYMENT_ID ?? process.env.VERCEL_GIT_COMMIT_SHA ?? "";

export async function apiGet<T>(path: string): Promise<T> {
  const headers = await serverAuthHeaders();
  const anon = !headers.Authorization;
  const token: Record<string, string> = anon && FRONTEND_TOKEN ? { "x-sangam-frontend-token": FRONTEND_TOKEN } : {};
  const res = await fetch(`${BASE}${path}`, CACHE_ANON && anon
    ? { headers: { "x-sangam-build": BUILD, ...token }, next: { revalidate: ANON_REVALIDATE_SECONDS } }
    : { headers: { ...headers, ...token }, cache: "no-store" });
  if (res.status === 404) throw new NotFoundError(path);
  if (!res.ok) throw new Error(`GET ${path} failed: ${res.status}`);
  return res.json();
}
