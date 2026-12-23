"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { RefreshCw } from "lucide-react";
import { BucketCards, FilterRow, ListMore, SearchBox, useShowMore } from "@/components/ui";
import type { MatchList, MatchRow, MeOut } from "@/lib/api";
import { useOrgChoices } from "../lib/useOrgChoices";
import { getMatches, runMatch } from "./funder-match/api";
import { funderTypeGroup, funderTypeLabel } from "./funder-match/funderType";
import { shortDate } from "@/lib/format";
import { setUrlParams } from "@/lib/url";
import { MatchCard } from "./funder-match/MatchCard";
import { MatchRow as Row, PLACE_UNKNOWN } from "./funder-match/MatchRow";
import { useProposals } from "./proposals/api";
import { COMING_SOON } from "../lib/comingSoon";
import { OrgSwitch } from "../components/OrgSwitch";
import type { OrgOption } from "@/components/ui/OrgPicker";

export type ProposalNav = { open: (id: number) => void; list: (funderId: number) => void };

type Bucket = "shortlist" | "strong" | "medium" | "unknown" | "hidden";

const SHORTLIST = 15;

// An address can name an organisation that was renamed or removed; say so, not the server's "org x not found".
const NOT_FOUND = "We couldn't find this organisation. It may have been renamed or removed. Choose one from the list above.";
const loadProblem = (error: Error & { status?: number }) => (error.status === 404 ? NOT_FOUND : error.message);

// What search reads: the funder's name and type, and every reason on its card.
const haystack = (m: MatchRow) =>
  [m.funder.name, funderTypeLabel(m.funder.funder_type), ...m.card.reasons.map((r) => r.text), m.card.look === "place_unknown" ? PLACE_UNKNOWN : ""].join(" ").toLowerCase();

/* Every funder ranked for one organisation from its latest saved run; staff, stewards and admins can rerun it. */
export function FunderMatchView({
  orgs,
  nav,
  me: seed = null,
}: {
  orgs: { id: number; slug: string; name: string }[];
  nav: ProposalNav;
  me?: MeOut | null;
}) {
  // In the address, so Back from a proposal opened here returns to the same organisation.
  const orgParam = useSearchParams().get("org") ?? "";
  const [list, setList] = useState<MatchList | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [bucket, setBucket] = useState<Bucket>("shortlist");
  const [type, setType] = useState("all");
  const [proposal, setProposal] = useState("any");
  const [checks, setChecks] = useState("any");
  const [openId, setOpenId] = useState<number | null>(null);
  const [query, setQuery] = useState("");
  const [running, setRunning] = useState(false);
  const [saved, setSaved] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [picked, setPicked] = useState<OrgOption | null>(null);

  const { me, choices, label, problem: meProblem } = useOrgChoices(orgs, seed);
  const isStaff = !!me?.is_staff;

  // The first organisation until one is picked; a slug from the address counts only if it is one of yours.
  // Staff may open any organisation, since search reaches past the ones listed.
  const orgSlug = isStaff || choices.some((c) => c.slug === orgParam) ? orgParam : "";
  const active = orgSlug || choices[0]?.slug || "";
  // The pick itself first: one found by search may be in neither `choices` nor a loaded list.
  const activeOrg: OrgOption | null =
    (picked?.slug === active ? picked : null) ??
    choices.find((c) => c.slug === active) ??
    (list?.org.slug === active ? list.org : null);

  useEffect(() => {
    if (!active) return;
    getMatches(active).then(
      (next) => {
        setProblem(null);
        setList(next);
      },
      (error: Error) => setProblem(loadProblem(error)),
    );
  }, [active, reload]);

  // A change of bucket, filter or search closes the open row.
  const closing = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setOpenId(null);
  };

  function pick(org: OrgOption) {
    const { slug } = org;
    if (!slug) return;
    setPicked(org);
    setList(null);
    setProblem(null);
    setSaved(null);
    setBucket("shortlist");
    setType("all");
    setProposal("any");
    setChecks("any");
    setOpenId(null);
    setQuery("");
    // The address already names it when its first load failed, so ask again.
    if (slug === active) setReload((n) => n + 1);
    else setUrlParams({ org: slug }, "replace");
  }

  async function rerun() {
    setRunning(true);
    setProblem(null);
    setSaved(null);
    try {
      const run = await runMatch(active);
      const t = run.tiers;
      setSaved(`Saved · ${run.funders_checked} funders checked · ${t.strong} strong, ${t.medium} medium`);
      setReload((n) => n + 1);
    } catch (error) {
      setProblem(error instanceof Error ? error.message : "The run was not saved.");
    } finally {
      setRunning(false);
    }
  }

  // The row moves between the list and Hidden at once; the next load carries who hid it.
  function moved(id: number, hidden: boolean) {
    setList((l) => l && { ...l, matches: l.matches.map((m) => (m.id === id ? { ...m, hidden, hidden_at: hidden ? new Date().toISOString() : null, hidden_by: null } : m)) });
    setOpenId(null);
  }

  const proposals = useProposals();
  const forOrg = proposals.filter((p) => p.org.slug === list?.org.slug);
  const started = new Set(forOrg.map((p) => p.funder.id));
  const all = list?.matches ?? [];
  // Rank counts the visible rows only, in the order the route sends them.
  const visible = all.filter((m) => !m.hidden);
  const q = query.trim().toLowerCase();
  const passes = (m: MatchRow) =>
    (type === "all" || funderTypeGroup(m.funder.funder_type) === type) &&
    (proposal === "any" || (proposal === "has") === started.has(m.funder.id)) &&
    (checks === "any" ||
      (checks === "held" ? m.card.checks.length > 0 && m.card.checks.every((c) => c.state === "held")
        : m.card.checks.some((c) => c.state === "short" || c.state === "not_recorded"))) &&
    (!q || haystack(m).includes(q));
  const narrowed = visible.filter(passes);
  const inBucket: Record<Bucket, MatchRow[]> = {
    shortlist: narrowed.slice(0, SHORTLIST),
    strong: narrowed.filter((m) => m.tier === "strong"),
    medium: narrowed.filter((m) => m.tier === "medium"),
    unknown: narrowed.filter((m) => m.card.look === "place_unknown"),
    hidden: all.filter((m) => m.hidden && passes(m)),
  };
  // Typed text looks across every bucket, so any funder the run kept is found by name.
  const shown = q && bucket !== "hidden" ? narrowed : inBucket[bucket];
  const [limit, showMore] = useShowMore(`${active}|${bucket}|${type}|${proposal}|${checks}|${q}`, SHORTLIST);
  const types = [...new Set(all.map((m) => funderTypeGroup(m.funder.funder_type)))].sort();
  const run = list?.run ?? null;
  // A run saved before match-v5 never computed the Place unknown flag.
  const beforeV5 = Number(run?.rubric_version?.replace("match-v", "") ?? 5) < 5;

  return (
    <div className="view">
      <div className="fm-head">
        <div className="fm-head-text">
          <div className="eyebrow">Use Cases</div>
          <h2 className="view-title">Funder Match</h2>
          {list && (
            <div className="fm-run-line">
              <span>
                {run
                  ? `Latest run ${shortDate(run.run_at)} · ${run.funders_checked} funders checked · ${
                      run.earlier_runs ? `${run.earlier_runs} earlier run${run.earlier_runs > 1 ? "s" : ""}` : "first run"
                    }`
                  : "Not run yet"}
              </span>
              {list.may_run && (
                <button className="btn btn-ghost fm-rerun" type="button" onClick={rerun} disabled={running}>
                  <RefreshCw className="icon icon-sm" />
                  {running ? "Running…" : run ? "Rerun match" : "Run the first match"}
                </button>
              )}
              {saved && (
                <span className="fm-saved" role="status" aria-live="polite">
                  {saved}
                </span>
              )}
            </div>
          )}
        </div>
        <OrgSwitch choices={choices} label={label} staff={isStaff} value={activeOrg} onPick={pick} />
      </div>

      {(problem ?? meProblem) && <p className="import-error" role="alert">{problem ?? meProblem}</p>}

      {me && choices.length === 0 ? (
        <div className="card view-measure">
          <div className="card-title">Funder Match works for an organisation</div>
          <div className="card-body">
            You are signed in but not a member of an organisation yet. Ask your organisation&apos;s admin to add you, or
            ask Sangam staff. Once you belong to one, its matches appear here.
          </div>
        </div>
      ) : !list ? (
        !problem && <div className="muted">Loading…</div>
      ) : !run ? (
        <div className="card view-measure">
          <div className="card-title">No match saved for {list.org.name} yet</div>
          <div className="card-body">
            {list.may_run
              ? "Run the first match to score every funder in the base against this organisation."
              : "Its stewards, admins or Sangam staff can run the first match."}
          </div>
        </div>
      ) : (
        <>
          <BucketCards<Bucket>
            items={[
              { key: "shortlist", label: "Shortlist", count: inBucket.shortlist.length, sub: "Best first" },
              { key: "strong", label: "Strong", count: inBucket.strong.length, sub: "75 and above, on 65+ judged points" },
              { key: "medium", label: "Medium", count: inBucket.medium.length, sub: "55 to 74, or thin evidence" },
              { key: "unknown", label: "Place unknown", count: inBucket.unknown.length, sub: "Theme fits; where they fund isn't recorded" },
              { key: "hidden", label: "Hidden", count: inBucket.hidden.length, sub: "Set aside by your team" },
            ]}
            active={bucket}
            onPick={closing(setBucket)}
          />
          <p className="muted">
            Funders scoring under 55 aren&apos;t kept. Ask Sangam can tell you why any one of them doesn&apos;t fit.
          </p>
          <FilterRow
            filters={[
              {
                key: "type",
                label: "Funder type",
                value: type,
                defaultValue: "all",
                options: [["all", "All funder types"], ...types.map((t): [string, string] => [t, t])],
                onChange: closing(setType),
              },
              {
                key: "checks",
                label: "Checks",
                value: checks,
                defaultValue: "any",
                options: [["any", "Any check state"], ["held", "All held"], ["missing", "Something missing"]],
                onChange: closing(setChecks),
              },
              ...(COMING_SOON.has("proposals")
                ? []
                : [
                    {
                      key: "proposal",
                      label: "Proposal",
                      value: proposal,
                      defaultValue: "any",
                      options: [
                        ["any", "Any proposal status"],
                        ["has", "Has a proposal"],
                        ["none", "No proposal yet"],
                      ] as [string, string][],
                      onChange: closing(setProposal),
                    },
                  ]),
            ]}
          />
          <SearchBox value={query} onChange={closing(setQuery)} placeholder="Search funders and reasons…" />
          {shown.length === 0 ? (
            <div className="muted">
              {bucket === "unknown" && !q && !all.some((m) => m.card.look === "place_unknown")
                ? beforeV5
                  ? "Run the match again to see funders whose place isn't recorded."
                  : "Every funder whose theme fits has a place recorded."
                : `No funders match these filters for ${list.org.name}.`}
            </div>
          ) : (
            <div className="match-list">
              {shown.slice(0, limit).map((m) => (
                <Row
                  key={m.id}
                  match={m}
                  rank={m.hidden ? null : visible.indexOf(m) + 1}
                  open={openId === m.id}
                  onToggle={() => setOpenId(openId === m.id ? null : m.id)}
                  proposals={forOrg}
                >
                  <MatchCard
                    match={m}
                    org={list.org}
                    proposals={forOrg}
                    mayRun={list.may_run}
                    onOpen={(t) => ("id" in t ? nav.open(t.id) : nav.list(t.funderId))}
                    onMoved={(hidden) => moved(m.id, hidden)}
                  />
                </Row>
              ))}
            </div>
          )}
          <ListMore shown={Math.min(limit, shown.length)} total={shown.length} onMore={showMore} page={SHORTLIST} />
        </>
      )}
    </div>
  );
}
