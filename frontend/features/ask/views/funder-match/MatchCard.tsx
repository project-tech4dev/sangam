"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Eye, EyeOff } from "lucide-react";
import type { MatchDetail, MatchRow } from "@/lib/api";
import { startProposal } from "../proposals/api";
import { COMING_SOON } from "../../lib/comingSoon";
import type { ProposalTarget } from "../ProposalsView";
import { getDetail, hideMatch, restoreMatch } from "./api";
import { CheckChips } from "./CheckChips";

export type MatchOrg = { slug: string; name: string };
type Open = (target: NonNullable<ProposalTarget>) => void;

function Delta({ now, before }: { now: number | null; before: number | null }) {
  if (now === null || before === null || now === before) return null;
  const up = now > before;
  return (
    <span className="fm-delta" data-up={up}>
      {up ? "▲" : "▼"} {Math.abs(now - before)} since the last run
    </span>
  );
}

/* Open the proposal(s) already started for this funder, or start one; a member can only open. */
function ProposalAction({ orgSlug, funderId, funderName, proposals, mayRun, onOpen }: {
  orgSlug: string;
  funderId: number;
  funderName: string;
  proposals: { id: number }[];
  mayRun: boolean;
  onOpen: Open;
}) {
  const [naming, setNaming] = useState(false);
  const [title, setTitle] = useState(`${funderName} proposal`);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function start(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      onOpen({ id: await startProposal(orgSlug, funderId, title.trim()) });
    } catch (error) {
      setProblem(error instanceof Error ? error.message : "The proposal was not started.");
      setBusy(false);
    }
  }

  if (proposals.length)
    return (
      <button className="btn" type="button" onClick={() => onOpen(proposals.length === 1 ? { id: proposals[0].id } : { funderId })}>
        Open proposal →
      </button>
    );
  if (!mayRun) return null;
  if (naming)
    return (
      <form className="fm-start" onSubmit={start}>
        <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Proposal name" maxLength={200} autoFocus />
        <button className="btn" type="submit" disabled={busy || !title.trim()}>
          {busy ? "Starting…" : "Start"}
        </button>
        <button className="btn btn-ghost" type="button" onClick={() => setNaming(false)}>
          Cancel
        </button>
        {problem && <span className="import-error">{problem}</span>}
      </form>
    );
  return (
    <button className="btn" type="button" onClick={() => setNaming(true)}>
      Start a proposal brief
    </button>
  );
}

/* The open row's body: what Sangam holds, then the score and its criteria, then what to do with this funder. */
export function MatchCard({ match, org, proposals, mayRun, onOpen, onMoved }: {
  match: MatchRow;
  org: MatchOrg;
  proposals: { id: number; funder: { id: number } }[];
  mayRun: boolean;
  onOpen: Open;
  onMoved: (hidden: boolean) => void;
}) {
  const [detail, setDetail] = useState<MatchDetail | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [moveProblem, setMoveProblem] = useState<string | null>(null);
  const [moving, setMoving] = useState(false);

  useEffect(() => {
    getDetail(match.id).then(setDetail, (error: Error) => setProblem(error.message));
  }, [match.id]);

  async function move(hide: boolean) {
    setMoving(true);
    setMoveProblem(null);
    try {
      await (hide ? hideMatch : restoreMatch)(org.slug, match.funder.id);
      onMoved(hide);
    } catch (error) {
      setMoveProblem(error instanceof Error ? error.message : "That did not save.");
      setMoving(false);
    }
  }

  const d = detail?.detail;
  const judged = match.card.judged;
  const checks = d?.checks ?? [];
  // The criterion lines in not_judged already show beside each blank criterion; keep the funder's bars and the like.
  const blank = new Set(d?.criteria.filter((c) => c.points === null).map((c) => `${c.label}: ${c.note}.`));
  const others = (d?.not_judged ?? []).filter((line) => !blank.has(line));
  const mine = proposals.filter((p) => p.funder.id === match.funder.id);
  const HideIcon = match.hidden ? Eye : EyeOff;

  return (
    <article className="fm-card" aria-label={match.funder.name}>
      {(checks.length > 0 || others.length > 0) && (
        <section className="fm-box">
          <div className="fm-box-head">
            <span className="eyebrow">Checks on record</span>
            <span className="muted fm-meta">What Sangam holds for this organisation, not a verdict. Checks do not change the score.</span>
          </div>
          {checks.length > 0 && <div className="fm-check-grid">
            {checks.map((c) => (
              <div key={c.key} className="fm-check">
                <CheckChips checks={[c]} />
                <span>{c.note}</span>
                {c.action && <span className="muted">{c.action}</span>}
              </div>
            ))}
          </div>}
          {others.map((line) => (
            <span key={line} className="muted fm-meta">{line}</span>
          ))}
        </section>
      )}

      <section className="fm-box">
        <div className="fm-box-head">
          <span className="eyebrow">Fit score</span>
          <Delta now={match.score} before={match.prev_score} />
        </div>
        {match.score === null ? (
          <span className="muted">Not scored</span>
        ) : (
          <div className="fm-score">
            <b>{match.score}</b>
            <span className="muted">/100</span>
            <div className="fm-bar">
              <i style={{ width: `${match.score}%` }} />
            </div>
          </div>
        )}
        {!d ? (
          <span className={problem ? "import-error" : "muted"}>{problem ?? "Loading…"}</span>
        ) : (
          <>
            <div className="fm-crit">
              {d.criteria.map((c) => (
                <div key={c.code} className="fm-crit-row">
                  <span>{c.label}</span>
                  <span className="fm-crit-pts">{c.points === null ? "–" : `${c.points}/${c.max}`}</span>
                  <span className="muted">
                    {c.points === null ? "Not recorded, left out of the score: " : ""}
                    {c.note} {c.cites.join(" ")}
                  </span>
                </div>
              ))}
            </div>
            {judged !== null && (
              <div className="fm-judged">
                <span>Judged on {judged} of 100 points</span>
              </div>
            )}
            {d.improve.length > 0 && (
              <div className="fm-improve">
                <h4 className="eyebrow">What would make this match stronger</h4>
                <p className="fm-meta">
                  Sangam doesn&apos;t have everything this match needs yet. Each gap filled lets more of it be judged, and the score can move either way.
                </p>
                <ul>
                  {d.improve.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </section>

      <div className="fm-actions">
        {COMING_SOON.has("proposals") ? (
          <>
            <button className="btn" type="button" disabled title="Proposals are coming soon">
              Start a proposal brief
            </button>
            <span className="tag tag-outline">Coming soon</span>
          </>
        ) : (
          <ProposalAction
            orgSlug={org.slug}
            funderId={match.funder.id}
            funderName={match.funder.name}
            proposals={mine}
            mayRun={mayRun}
            onOpen={onOpen}
          />
        )}
        <Link href={`/registry/funders/${match.funder.slug}`} className="fm-profile">
          Open funder profile
        </Link>
        {mayRun && (
          <button className="btn btn-ghost fm-hide" type="button" disabled={moving} onClick={() => move(!match.hidden)}>
            <HideIcon className="icon icon-sm" aria-hidden />
            {match.hidden ? "Restore" : "Hide"}
          </button>
        )}
      </div>
      {moveProblem && <p className="import-error">{moveProblem}</p>}
    </article>
  );
}
