import labels from "./toolLabels.json";

/** What a person reads while a tool runs. The words live beside each tool; `make tool-labels` copies them here. */
type Entry = { label: string; detail: string | null } | { hidden: true };
const LABELS = labels as Record<string, Entry>;

export type StepLabel = { label: string; detail: string };

/** Tools whose result opens "<what it did> · <name> · …", so a step shows the name rather than an id. */
const NAMED_IN_RESULT = new Set(["compare_fit", "quick_scan_funder", "quick_scan_org"]);

/** The host, which is what a reader wants to see — not the whole URL. */
export function host(url?: string): string {
  if (!url) return "";
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export function fileLabel(name?: string): string {
  return (name ?? "").replace(/\.pdf$/i, "").replace(/[-_]+/g, " ");
}

function fill(value: unknown, filter: string | undefined): string {
  if (filter === "count") return Array.isArray(value) && value.length ? String(value.length) : "";
  if (Array.isArray(value)) return value.map(String).join(", ");
  if (typeof value !== "string" && typeof value !== "number") return "";
  const text = String(value).trim();
  if (filter === "host") return host(text);
  if (filter === "file") return fileLabel(text);
  return text;
}

/** Fills `{arg}` placeholders; a " · " part whose argument is missing is left out. */
function detailFrom(template: string | null, args: Record<string, unknown>): string {
  if (!template) return "";
  return template
    .split(" · ")
    .map((part) => {
      let missing = false;
      const text = part.replace(/\{(\w+)(?:\|(\w+))?\}/g, (_, arg: string, filter?: string) => {
        const value = fill(args[arg], filter);
        if (!value) missing = true;
        return value;
      });
      return missing ? "" : text;
    })
    .filter(Boolean)
    .join(" · ");
}

function nameIn(tool: string, result?: string | null): string {
  if (!result || !NAMED_IN_RESULT.has(tool)) return "";
  // A saved run's date line comes before the header.
  const parts = (result.split("\n").find((line) => line.includes(" · ")) ?? "").split(" · ");
  // The name carries its citation marker ("Example Trust [org:12]"); a reader wants only the name.
  return parts.length > 1 ? parts[1]!.replace(/\s*\[\w+:[^\]]+\]/g, "").trim() : "";
}

/** The step's label and detail, or null for a step nobody needs to see. An unknown tool reads "Working". */
export function stepLabel(tool: string, args?: unknown, result?: string | null): StepLabel | null {
  const entry = LABELS[tool];
  if (entry && "hidden" in entry) return null;
  if (!entry) return { label: "Working", detail: "" };
  // Mid-stream, args can still be a partial JSON string.
  const given = args && typeof args === "object" ? (args as Record<string, unknown>) : {};
  return { label: entry.label, detail: nameIn(tool, result) || detailFrom(entry.detail, given) };
}

export function labelFor(tool: string, args?: unknown, result?: string | null): string | null {
  const step = stepLabel(tool, args, result);
  return step && [step.label, step.detail].filter(Boolean).join(" · ");
}

/** A status code, timeout or exception in words; null when the message is none of them. */
export function siteReason(message: string): string | null {
  const code = message.match(/'(\d{3}) [^']+'/)?.[1] ?? message.match(/\bHTTP (\d{3})\b/)?.[1];
  if (code) {
    if (["401", "403", "429", "451"].includes(code)) return "the site refused";
    if (code === "404" || code === "410") return "page not found";
    if (code.startsWith("5")) return "the site was down";
    return "the site returned an error";
  }
  if (/timeout|timed out/i.test(message)) return "it timed out";
  // An exception's type name means nothing to a reader.
  if (/\b[A-Z]\w*(Error|Exception)\b/.test(message)) return "could not finish";
  return null;
}

/** The URL and the tool's name are already in the label beside the note; what is left is the reason. */
function reason(message: string): string {
  const plain = siteReason(message);
  if (plain) return plain;
  const text = message
    .replace(/^(ERROR:|\w+ failed:)\s*/, "")
    .replace(/https?:\/\/\S+/g, "")
    .replace(/\s+/g, " ")
    .trim();
  // A tool or argument name means nothing to a reader.
  if (/\b[a-z]+_[a-z_]+\b/.test(text)) return "Sangam stopped this step";
  return text.length > 110 ? `${text.slice(0, 110)}…` : text;
}

/** Refusals and failures are the one thing worth surfacing from a result. */
export function stepNote(result: string | null): string | null {
  if (!result) return null;
  const first = (result.trim().split("\n")[0] ?? "").trim();
  // A refusal is already a written sentence; an error is a traceback fragment.
  if (first.startsWith("REFUSED:")) return reason(first.slice("REFUSED:".length));
  if (first.startsWith("ERROR:") || first.includes("failed:")) return reason(first);
  return null;
}
