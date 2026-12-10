import { dayMonthYear } from "@/lib/format";

const SITE = "https://projecttech4dev.org/";
const API = `${SITE}wp-json/wp/v2`;
const CATEGORY = 759146843; // the "sangam" category
export const BLOG_URL = `${SITE}blogs/?category=sangam`;
const EXCERPT_MAX = 180;

export type Article = { title: string; url: string; date: string; author: string; excerpt: string; image: string | null };

type Post = {
  date?: string;
  link?: string;
  author?: number;
  title?: { rendered?: string };
  excerpt?: { rendered?: string };
  jetpack_featured_media_url?: string;
};
type Author = { id?: number; name?: string };

const ENTITIES: Record<string, string> = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " ", hellip: "…" };

// An out-of-range reference stays as written rather than throwing.
const char = (code: number, raw: string) => (code <= 0x10ffff ? String.fromCodePoint(code) : raw);

/** WordPress HTML to one line of plain text. */
export function plain(html: string | undefined): string {
  return (html ?? "")
    .replace(/<[^>]*>/g, " ")
    .replace(/&#x([0-9a-f]+);/gi, (m, h) => char(parseInt(h, 16), m))
    .replace(/&#(\d+);/g, (m, d) => char(Number(d), m))
    .replace(/&([a-z]+);/gi, (m, n) => ENTITIES[n.toLowerCase()] ?? m)
    .replace(/\s*\[…\]\s*$/, "…")
    .replace(/\s+/g, " ")
    .trim();
}

function clip(text: string): string {
  if (text.length <= EXCERPT_MAX) return text;
  const cut = text.slice(0, EXCERPT_MAX);
  return `${cut.slice(0, cut.lastIndexOf(" ") > 0 ? cut.lastIndexOf(" ") : EXCERPT_MAX).replace(/[\s,.;:]+$/, "")}…`;
}

// Only links and images on the Tech4Dev site (or Jetpack's copy of its images) are shown.
const HOSTS = new Set(["projecttech4dev.org", "www.projecttech4dev.org"]);
function onsite(url: string | undefined, image = false): string | null {
  try {
    const u = new URL(url ?? "");
    if (u.protocol !== "https:") return null;
    if (HOSTS.has(u.hostname)) return u.href;
    return image && /^i\d\.wp\.com$/.test(u.hostname) && u.pathname.startsWith("/projecttech4dev.org/") ? u.href : null;
  } catch {
    return null;
  }
}

export function toArticles(posts: Post[], authors: Author[]): Article[] {
  const names = new Map(authors.map((a) => [a.id, a.name ?? ""]));
  const seen = new Set<string>();
  return posts.flatMap((p) => {
    const url = onsite(p.link);
    const title = plain(p.title?.rendered);
    if (!url || !title || seen.has(url)) return [];
    seen.add(url);
    return [{
      title,
      url,
      date: dayMonthYear(p.date),
      author: names.get(p.author) ?? "",
      excerpt: clip(plain(p.excerpt?.rendered)),
      image: onsite(p.jetpack_featured_media_url, true),
    }];
  });
}

async function getJson(path: string): Promise<unknown> {
  const res = await fetch(`${API}${path}`, { next: { revalidate: 3600 }, signal: AbortSignal.timeout(5000) });
  if (!res.ok) throw new Error(`${res.status}`);
  return res.json();
}

/** The latest posts in the Sangam category, or [] when the blog can't be read; a failed fetch is not cached. */
export async function fetchArticles(): Promise<Article[]> {
  try {
    const posts = await getJson(
      `/posts?categories=${CATEGORY}&per_page=12&_fields=date,link,title,excerpt,author,jetpack_featured_media_url`,
    );
    if (!Array.isArray(posts)) return [];
    const ids = [...new Set(posts.map((p: Post) => p.author).filter(Number.isInteger))];
    const authors = ids.length ? await getJson(`/users?include=${ids.join(",")}&_fields=id,name`).catch(() => []) : [];
    return toArticles(posts, Array.isArray(authors) ? authors : []);
  } catch {
    return [];
  }
}
