import { BLOG_URL, type Article } from "./articles";

function ArticleCard({ article, lead }: { article: Article; lead: boolean }) {
  const meta = [article.date, article.author].filter(Boolean).join(" · ");
  return (
    <article className={lead ? "article-card article-card-lead" : "article-card"}>
      {article.image && (
        <div className="article-card-img">
          {/* A plain img: the posts' images are on the Tech4Dev site and need no resizing here. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={article.image} alt="" loading={lead ? "eager" : "lazy"} />
        </div>
      )}
      <div className="article-card-body">
        {meta && <div className="article-card-meta">{meta}</div>}
        <h3 className="article-card-title">{article.title}</h3>
        {article.excerpt && <p className="article-card-desc">{article.excerpt}</p>}
      </div>
      <div className="article-card-foot">
        <a href={article.url} target="_blank" rel="noopener noreferrer">
          Read article →
        </a>
      </div>
    </article>
  );
}

export function ArticlesPage({ articles }: { articles: Article[] }) {
  return (
    <div className="page flex flex-col gap-7">
      <div className="articles-head">
        <div className="eyebrow">Resources</div>
        <h1>Articles</h1>
      </div>
      <p className="muted measure m-0">
        What the Project Tech4Dev team writes about building Sangam: field visits, engineering and what we learn
        along the way.
      </p>
      <div className="section-label">
        <span>On the Tech4Dev blog</span>
      </div>
      {articles.length ? (
        <div className="article-grid">
          {articles.map((a, i) => (
            <ArticleCard key={a.url} article={a} lead={i === 0} />
          ))}
        </div>
      ) : (
        <div className="card">
          <div className="card-title">Articles couldn&apos;t be loaded</div>
          <div className="card-body">
            Read them on the{" "}
            <a href={BLOG_URL} target="_blank" rel="noopener noreferrer">
              Tech4Dev blog
            </a>
            .
          </div>
        </div>
      )}
      {articles.length > 0 && (
        <p className="muted m-0">
          More on the{" "}
          <a href={BLOG_URL} target="_blank" rel="noopener noreferrer">
            Tech4Dev blog →
          </a>
        </p>
      )}
    </div>
  );
}
