import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchArticles, plain, toArticles } from "@/features/resources/articles";

const post = (over = {}) => ({
  date: "2026-12-08T10:00:00",
  link: "https://projecttech4dev.org/zz-post/",
  author: 7,
  title: { rendered: "Zz &#8216;agents&#8217; &amp; tracing" },
  excerpt: { rendered: "<p>A short note on Zz.&nbsp;It works [&hellip;]</p>" },
  jetpack_featured_media_url: "https://projecttech4dev.org/wp-content/uploads/zz.png",
  ...over,
});

describe("articles", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("turns WordPress HTML into plain text", () => {
    expect(plain("<p>A &amp; B&#8217;s <b>note</b> [&hellip;]</p>")).toBe("A & B’s note…");
  });

  it("keeps onsite posts, names the author and trims long excerpts at a word", () => {
    const long = "word ".repeat(60);
    const [a, b] = toArticles(
      [post(), post({ link: "https://projecttech4dev.org/zz-2/", excerpt: { rendered: long }, jetpack_featured_media_url: "" })],
      [{ id: 7, name: "Zz Writer" }],
    );
    expect(a).toEqual({
      title: "Zz ‘agents’ & tracing",
      url: "https://projecttech4dev.org/zz-post/",
      date: "8 Dec 2026",
      author: "Zz Writer",
      excerpt: "A short note on Zz. It works…",
      image: "https://projecttech4dev.org/wp-content/uploads/zz.png",
    });
    expect(b.image).toBeNull();
    expect(b.excerpt.length).toBeLessThanOrEqual(181);
    expect(b.excerpt.endsWith("word…")).toBe(true);
  });

  it("drops a post that links or points its image off the Tech4Dev site", () => {
    const out = toArticles(
      [post({ link: "https://example.com/x" }), post({ jetpack_featured_media_url: "https://example.com/x.png" })],
      [],
    );
    expect(out).toHaveLength(1);
    expect(out[0].image).toBeNull();
    expect(out[0].author).toBe("");
  });

  it("keeps a bad character reference as written instead of losing every post", () => {
    expect(plain("Zz &#99999999; &#x110000; ok")).toBe("Zz &#99999999; &#x110000; ok");
    expect(toArticles([post({ title: { rendered: "Zz &#99999999;" } })], [])).toHaveLength(1);
  });

  it("checks the host, not a prefix, and accepts Jetpack's copy of a site image", () => {
    const [a] = toArticles(
      [
        post({
          link: "https://www.projecttech4dev.org/zz-post/",
          jetpack_featured_media_url: "https://i0.wp.com/projecttech4dev.org/wp-content/uploads/zz.png?fit=1",
        }),
      ],
      [],
    );
    expect(a.url).toBe("https://www.projecttech4dev.org/zz-post/");
    expect(a.image).toBe("https://i0.wp.com/projecttech4dev.org/wp-content/uploads/zz.png?fit=1");
    const bad = toArticles(
      [
        post({ link: "https://projecttech4dev.org.zz.example/x/" }),
        post({ link: "http://projecttech4dev.org/zz-http/" }),
        post({ link: "https://projecttech4dev.org/zz-3/", jetpack_featured_media_url: "https://i0.wp.com/zz.example/x.png" }),
      ],
      [],
    );
    expect(bad.map((x) => [x.url, x.image])).toEqual([["https://projecttech4dev.org/zz-3/", null]]);
  });

  it("shows a post once when WordPress repeats it", () => {
    expect(toArticles([post(), post()], [])).toHaveLength(1);
  });

  it("returns no articles when the blog can't be read", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("down")));
    expect(await fetchArticles()).toEqual([]);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("nope", { status: 500 })));
    expect(await fetchArticles()).toEqual([]);
  });

  it("reads posts and then their authors", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(Response.json([post()]))
      .mockResolvedValueOnce(Response.json([{ id: 7, name: "Zz Writer" }]));
    vi.stubGlobal("fetch", fetchMock);
    const [a] = await fetchArticles();
    expect(a.author).toBe("Zz Writer");
    expect(fetchMock.mock.calls[1][0]).toContain("/users?include=7");
  });
});
