import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { MatchRow as Match } from "@/lib/api";
import { MatchRow } from "@/features/ask/views/funder-match/MatchRow";

const match = (over: Partial<Match> = {}, card: Partial<Match["card"]> = {}): Match => ({
  id: 5,
  funder: { id: 50, slug: "axis", name: "Example Foundation", funder_type: "csr_foundation" },
  score: 88,
  prev_score: null,
  tier: "strong",
  held_back: false,
  hidden: false,
  hidden_by: null,
  hidden_at: null,
  card: { reasons: [], judged: 100, checks: [{ key: "12a", state: "held" }, { key: "csr1", state: "not_recorded" }], ...card },
  ...over,
});
const proposals = [{ funder: { id: 50 } }] as never[];

describe("MatchRow", () => {
  it("shows rank, name, type, tier with score and the check chips", () => {
    render(<MatchRow match={match()} rank={3} open={false} onToggle={vi.fn()} proposals={[]} />);
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("Example Foundation")).toBeInTheDocument();
    expect(screen.getByText("Strong")).toBeInTheDocument();
    expect(screen.getByText("88")).toBeInTheDocument();
    expect(screen.getByText("12A")).toBeInTheDocument();
    expect(screen.getByText("CSR-1")).toBeInTheDocument();
    expect(screen.queryByText("Proposal")).toBeNull();
  });

  it("tags a funder that has a proposal and a thin score", () => {
    render(<MatchRow match={match({ held_back: true, card: { reasons: [], judged: 30, checks: [] } })} rank={1} open={false} onToggle={vi.fn()} proposals={proposals} />);
    expect(screen.getByText("Proposal")).toBeInTheDocument();
    expect(screen.getByText("Judged on 30 of 100")).toBeInTheDocument();
  });

  it("says a flagged funder's place is not recorded, and only a flagged one", () => {
    const { unmount } = render(<MatchRow match={match({ tier: "weak", score: 40 }, { look: "place_unknown" })} rank={1} open={false} onToggle={vi.fn()} proposals={[]} />);
    expect(screen.getByText("Place not recorded — check their site")).toBeInTheDocument();
    unmount();
    render(<MatchRow match={match({ tier: "weak", score: 40 })} rank={1} open={false} onToggle={vi.fn()} proposals={[]} />);
    expect(screen.queryByText("Place not recorded — check their site")).toBeNull();
  });

  it("renders a v2 row with no chips", () => {
    render(<MatchRow match={match({}, { judged: null, checks: [] })} rank={1} open={false} onToggle={vi.fn()} proposals={[]} />);
    expect(screen.queryByText("12A")).toBeNull();
    expect(screen.queryByText(/Judged on/)).toBeNull();
  });

  it("says who hid a hidden row, or just when", () => {
    const base = { hidden: true, hidden_at: "2026-10-01T00:00:00Z" };
    const { unmount } = render(<MatchRow match={match({ ...base, hidden_by: "Asha" })} rank={1} open={false} onToggle={vi.fn()} proposals={[]} />);
    expect(screen.getByText("Hidden by Asha, 1 Oct 2026")).toBeInTheDocument();
    unmount();
    render(<MatchRow match={match(base)} rank={1} open={false} onToggle={vi.fn()} proposals={[]} />);
    expect(screen.getByText("Hidden 1 Oct 2026")).toBeInTheDocument();
  });

  it("toggles, and shows its children only when open", async () => {
    const onToggle = vi.fn();
    const { rerender } = render(<MatchRow match={match()} rank={1} open={false} onToggle={onToggle} proposals={[]}>detail</MatchRow>);
    expect(screen.queryByText("detail")).toBeNull();
    await userEvent.click(screen.getByRole("button", { expanded: false }));
    expect(onToggle).toHaveBeenCalled();
    rerender(<MatchRow match={match()} rank={1} open onToggle={onToggle} proposals={[]}>detail</MatchRow>);
    expect(screen.getByText("detail")).toBeInTheDocument();
    expect(screen.getByRole("button", { expanded: true })).toBeInTheDocument();
  });
});
