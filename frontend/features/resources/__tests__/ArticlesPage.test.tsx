import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ArticlesPage } from "@/features/resources/ArticlesPage";

const article = (n: number) => ({
  title: `Zz post ${n}`,
  url: `https://projecttech4dev.org/zz-${n}/`,
  date: "8 Dec 2026",
  author: "Zz Writer",
  excerpt: "A short note.",
  image: n === 1 ? "https://projecttech4dev.org/wp-content/uploads/zz.png" : null,
});

describe("ArticlesPage", () => {
  it("leads with the newest post and links every card out to the blog", () => {
    render(<ArticlesPage articles={[article(1), article(2)]} />);
    expect(screen.getByRole("heading", { level: 1, name: "Articles" })).toBeInTheDocument();
    const cards = document.querySelectorAll("article.article-card");
    expect(cards[0]).toHaveClass("article-card-lead");
    expect(cards[1]).not.toHaveClass("article-card-lead");
    expect(cards[0].querySelector("img")).toHaveAttribute("src", article(1).image);
    expect(screen.getAllByText("8 Dec 2026 · Zz Writer")).toHaveLength(2);
    const links = screen.getAllByRole("link", { name: "Read article →" });
    expect(links.map((a) => a.getAttribute("href"))).toEqual([article(1).url, article(2).url]);
    expect(links[0]).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("leaves out the image box when a post has none, the lead included", () => {
    render(<ArticlesPage articles={[article(2), article(1)]} />);
    const cards = document.querySelectorAll("article.article-card");
    expect(cards[0]).toHaveClass("article-card-lead");
    expect(cards[0].querySelector(".article-card-img")).toBeNull();
    expect(cards[1].querySelector(".article-card-img img")).not.toBeNull();
  });

  it("points to the blog when the posts can't be loaded", () => {
    render(<ArticlesPage articles={[]} />);
    expect(screen.getByText("Articles couldn't be loaded")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Tech4Dev blog" })).toHaveAttribute(
      "href",
      "https://projecttech4dev.org/blogs/?category=sangam",
    );
  });
});
