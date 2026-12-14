import { connection } from "next/server";
import { ArticlesPage } from "@/features/resources/ArticlesPage";
import { fetchArticles } from "@/features/resources/articles";

export const metadata = { title: "Articles — Resources — Sangam" };

// Rendered per request so a blog outage is never cached as the page; the posts themselves are cached hourly.
export default async function Articles() {
  await connection();
  return <ArticlesPage articles={await fetchArticles()} />;
}
