import { ChevronDown, ChevronUp } from "lucide-react";
import { EntityMark } from "@/components/ui";
import type { MatchRow as Match, MatchTier } from "@/lib/api";
import { shortDate } from "@/lib/format";
import { CheckChips } from "./CheckChips";
import { funderTypeLabel } from "./funderType";

export const PLACE_UNKNOWN = "Place not recorded — check their site";

const TIER_WORD: Record<MatchTier, string> = { strong: "Strong", medium: "Medium", weak: "Low", not_scored: "Not scored" };

/* One funder as a compact row; `children` (the detail) show below it while it is open. */
export function MatchRow({
  match,
  rank,
  open,
  onToggle,
  proposals,
  children,
}: {
  match: Match;
  rank: number | null;
  open: boolean;
  onToggle: () => void;
  proposals: { funder: { id: number } }[];
  children?: React.ReactNode;
}) {
  const hasProposal = proposals.some((p) => p.funder.id === match.funder.id);
  const when = match.hidden_at ? ` ${shortDate(match.hidden_at)}` : "";
  const Chevron = open ? ChevronUp : ChevronDown;
  return (
    <>
      <button type="button" className="match-row" aria-expanded={open} onClick={onToggle}>
        <span className="match-row-rank">{rank}</span>
        <EntityMark name={match.funder.name} size={32} />
        <span className="match-row-name">
          <b>{match.funder.name}</b>
          <span className="muted">{funderTypeLabel(match.funder.funder_type)}</span>
          {hasProposal && <span className="tag tag-accent">Proposal</span>}
          {match.held_back && (
            <span className="tag match-row-thin">
              Judged on {match.card.judged} of 100
            </span>
          )}
          {match.card.look === "place_unknown" && <span className="muted">{PLACE_UNKNOWN}</span>}
        </span>
        <span className="match-row-tier">
          <span className="tag" data-tier={match.tier}>{TIER_WORD[match.tier]}</span>
          {match.score !== null && <span className="match-row-score">{match.score}</span>}
        </span>
        {match.hidden ? (
          <span className="muted match-row-hidden">
            {match.hidden_by ? `Hidden by ${match.hidden_by},${when}` : `Hidden${when}`}
          </span>
        ) : (
          <CheckChips checks={match.card.checks} />
        )}
        <Chevron className="icon icon-sm match-row-chevron" aria-hidden />
      </button>
      {open && children}
    </>
  );
}
