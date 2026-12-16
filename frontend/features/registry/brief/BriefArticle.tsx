import ReactMarkdown, { defaultUrlTransform } from "react-markdown";
import remarkGfm from "remark-gfm";
import { Breadcrumbs, Tag } from "@/components/ui";
import { SectionIndex } from "@/components/ui/SectionIndex";
import type { Brief, Finding } from "./parseBrief";
import { PrintButton } from "./PrintButton";
import { noImages } from "@/lib/markdown";

const STATUS_TONE: Record<string, "accent" | "accent-2" | "neutral"> = { complete: "accent-2", partial: "accent" };

// Every URL here was saved by a model from the open web: only http(s) becomes a link.
function safeHref(href?: string) {
  try {
    const url = new URL(href ?? "");
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : undefined;
  } catch {
    return undefined;
  }
}

function External({ href, children }: { href?: string; children: React.ReactNode }) {
  return (
    <a href={safeHref(href)} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  );
}

// A funder brief's summary ends in "TEN FIELDS: (1) … (10) …", the intake skill's ten answers: show them as a list.
function splitSummary(summary: string): { intro: string; fields: string[] } {
  const at = summary.search(/TEN FIELDS:/i);
  if (at < 0) return { intro: summary, fields: [] };
  const fields = summary
    .slice(at)
    .replace(/^TEN FIELDS:\s*/i, "")
    .split(/\s*\(\d{1,2}\)\s+/)
    .map((f) => f.trim())
    .filter(Boolean);
  return fields.length > 1 ? { intro: summary.slice(0, at).trim(), fields } : { intro: summary, fields: [] };
}

const CITE = /(\[s\d+\])/;

// "[sN]" in a summary becomes a link to source N on this page; an id no source carries stays as text.
function Cited({ text, ids }: { text: string; ids: Set<number> }) {
  return text.split(CITE).map((part, i) => {
    const id = Number(part.match(/^\[s(\d+)\]$/)?.[1]);
    return ids.has(id) ? (
      <sup key={i}>
        <a href={`#source-${id}`}>{id}</a>
      </sup>
    ) : (
      part
    );
  });
}

function CiteLink({ href, children }: { href?: string; children: React.ReactNode }) {
  return href?.startsWith("#source-") ? (
    <sup>
      <a href={href}>{children}</a>
    </sup>
  ) : (
    <External href={href}>{children}</External>
  );
}

function paragraphs(text: string) {
  return text.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);
}

function FindingRow({ finding }: { finding: Finding }) {
  const { headlines, year, basis, evidence, source, details } = finding;
  return (
    <li className="brief-finding">
      <div className="brief-finding-head">
        {headlines.map((h) => (
          <strong key={h}>{h}</strong>
        ))}
        {(year || basis) && (
          <span className="brief-finding-when">
            {year}
            {year && basis && " · "}
            {basis && <em>{basis}</em>}
          </span>
        )}
      </div>
      {evidence && <blockquote className="brief-quote">{evidence}</blockquote>}
      {source && (
        <div className="brief-source">
          Source:{" "}
          {safeHref(source.url) ? <External href={source.url}>{source.name} ↗</External> : <span>{source.name}</span>}
        </div>
      )}
      {details && (
        <ul className="brief-sources">
          {details.map((d) => (
            <li key={d.label}>
              <strong>{d.label}:</strong> {d.value}
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

/** A research brief as a page: the summary, then each finding with the sentence and source behind it. */
export function BriefArticle({ brief, slug, kind = "funder" }: { brief: Brief; slug: string; kind?: "org" | "funder" }) {
  const summary = splitSummary(brief.summary);
  const notes = splitSummary(brief.notes ?? "");
  const ids = new Set(brief.sources.flatMap((s) => (s.id ? [s.id] : [])));
  const data = brief.dataSummary?.replace(/\[s(\d+)\]/g, (m, n) => (ids.has(Number(n)) ? `[${n}](#source-${n})` : m));
  const index = [{ id: "summary", label: "Summary" }, ...brief.sections.map((s) => ({ id: s.id, label: s.title }))];
  if (brief.notFound || brief.sources.length) index.push({ id: "gaps", label: "Gaps and sources" });
  if (data) index.push({ id: "data-summary", label: "Data summary" });

  return (
    <div className="page reading brief">
      <nav className="brief-crumbs">
        <Breadcrumbs
          items={[
            { label: "Registry", href: "/registry" },
            kind === "funder"
              ? { label: "Funders", href: "/registry?type=funder" }
              : { label: "CSOs", href: "/registry?type=cso" },
            { label: brief.name, href: kind === "funder" ? `/registry/funders/${slug}` : `/registry/${slug}` },
            { label: "Research brief" },
          ]}
        />
      </nav>
      <header className="brief-head">
        <div className="brief-title">
          <div>
            <div className="eyebrow">Research brief</div>
            <h1>{brief.name}</h1>
          </div>
          <PrintButton title={`${brief.name} — research brief`} />
        </div>
        <div className="brief-meta">
          {brief.researched && <span>Researched {brief.researched}</span>}
          {brief.status && <Tag tone={STATUS_TONE[brief.status] ?? "neutral"}>{brief.status}</Tag>}
          {brief.website && <External href={brief.website}>{brief.website.replace(/^https?:\/\/(www\.)?/, "")}</External>}
        </div>
      </header>

      <div className="brief-layout">
        <SectionIndex sections={index} title="In this brief" />
        <article className="brief-body">
          <section id="summary" className="brief-section">
            {paragraphs(summary.intro).map((p, i) => (
              <p key={i} className="measure">
                <Cited text={p} ids={ids} />
              </p>
            ))}
            {summary.fields.length > 0 && (
              <ol className="brief-fields measure">
                {summary.fields.map((f, i) => (
                  <li key={i}>{f}</li>
                ))}
              </ol>
            )}
            {brief.goals.length > 0 && (
              <details className="brief-goals">
                <summary>What it set out to find ({brief.goals.length})</summary>
                <ul>
                  {brief.goals.map((g) => (
                    <li key={g}>{g}</li>
                  ))}
                </ul>
              </details>
            )}
            {brief.notes && (
              <details className="brief-goals">
                <summary>Research notes</summary>
                {paragraphs(notes.intro).map((p, i) => (
                  <p key={i} className="measure muted">
                    {p}
                  </p>
                ))}
                {notes.fields.length > 0 && (
                  <ol className="brief-fields measure">
                    {notes.fields.map((f, i) => (
                      <li key={i}>{f}</li>
                    ))}
                  </ol>
                )}
              </details>
            )}
          </section>

          {brief.sections.map((s) => (
            <section key={s.id} id={s.id} className="brief-section">
              <h2>{s.title}</h2>
              {s.findings.length > 0 && (
                <ul className="brief-findings">
                  {s.findings.map((f, i) => (
                    <FindingRow key={i} finding={f} />
                  ))}
                </ul>
              )}
              {s.text && (
                // Text from pages on the open web: never raw HTML, never a javascript: link.
                <div className="answer-md">
                  <ReactMarkdown
                    remarkPlugins={[remarkGfm]}
                    skipHtml
                    urlTransform={defaultUrlTransform}
                    components={{ ...noImages, a: ({ href, children }) => <External href={href}>{children}</External> }}
                  >
                    {s.text}
                  </ReactMarkdown>
                </div>
              )}
            </section>
          ))}

          {(brief.notFound || brief.sources.length > 0) && (
            <section id="gaps" className="brief-section">
              <h2>Gaps and sources</h2>
              {brief.notFound && (
                <p className="measure">
                  <strong>Looked for, not found:</strong> {brief.notFound}
                </p>
              )}
              {brief.sources.length > 0 && (
                <ul className="brief-sources">
                  {brief.sources.map((s) => (
                    <li key={s.url} id={s.id ? `source-${s.id}` : undefined}>
                      {s.id && <span className="muted">{s.id}. </span>}
                      <External href={s.url}>{s.url}</External>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}

          {data && (
            <section id="data-summary" className="brief-section">
              <h2>Data summary</h2>
              <div className="answer-md">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  skipHtml
                  urlTransform={defaultUrlTransform}
                  components={{ ...noImages, a: ({ href, children }) => <CiteLink href={href}>{children}</CiteLink> }}
                >
                  {data}
                </ReactMarkdown>
              </div>
            </section>
          )}

          <footer className="brief-foot">
            <p className="muted">
              Findings, not catalog rows. A fact here is something a source said, with the sentence that says it;
              putting it in the catalog is a separate step.
            </p>
          </footer>
        </article>
      </div>
    </div>
  );
}
