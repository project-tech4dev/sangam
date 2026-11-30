import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { MatchDetail, MatchRow } from "@/lib/api";

const call = vi.fn();
vi.mock("@/lib/api/rest", () => ({ call: (...a: unknown[]) => call(...a) }));
const start = vi.hoisted(() => vi.fn());
vi.mock("@/features/ask/views/proposals/api", () => ({ startProposal: (...a: unknown[]) => start(...a) }));

import { MatchCard } from "@/features/ask/views/funder-match/MatchCard";

const match: MatchRow = {
  id: 5,
  funder: { id: 50, slug: "axis", name: "Axis", funder_type: null },
  score: 60,
  prev_score: 72,
  tier: "medium",
  held_back: false,
  hidden: false,
  hidden_by: null,
  hidden_at: null,
  card: { judged: 65, checks: [], reasons: [] },
};
const detail: MatchDetail = {
  id: 5,
  run_at: "2026-10-01T00:00:00Z",
  rubric_version: "match-v3",
  detail: {
    summary: "A medium fit on theme.",
    criteria: [
      { code: "theme", label: "Theme", max: 25, points: 15, status: "partial", note: "Education clause", cites: ["[org:1]"] },
      { code: "funding_size", label: "Funding size", max: 10, points: null, status: "unknown", note: "No grant sizes", cites: [] },
    ],
    score: { earned: 15, judged_max: 65, of_100: 60 },
    not_judged: ["Funding size: No grant sizes.", "The funder's own bar (document 3): three years in Assam"],
    improve: ["Add districts served."],
    checks: [
      { key: "12a", label: "12A", state: "held", note: "12A held", action: null },
      { key: "audits", label: "Audited accounts", state: "short", note: "Audited accounts: 2 of 3 years", action: "Upload three years of audited accounts" },
    ],
  },
};
const org = { slug: "kabil", name: "KABIL" };
const one = [{ id: 1, funder: { id: 50 } }];
const two = [...one, { id: 2, funder: { id: 50 } }];

function show(over: Partial<React.ComponentProps<typeof MatchCard>> = {}) {
  const props = { match, org, proposals: [], mayRun: true, onOpen: vi.fn(), onMoved: vi.fn(), ...over };
  render(<MatchCard {...props} />);
  return props;
}

afterEach(() => vi.clearAllMocks());

describe("MatchCard", () => {
  it("shows the score, each criterion, what was judged and the checks", async () => {
    call.mockResolvedValue(detail);
    show();
    expect(await screen.findByText("15/25")).toBeInTheDocument();
    expect(call).toHaveBeenCalledWith("/api/funder-matches/5/detail");
    expect(screen.getByText("▼ 12 since the last run")).toBeInTheDocument();
    expect(screen.getByText(/Not recorded, left out of the score/)).toBeInTheDocument();
    expect(screen.getByText("Judged on 65 of 100 points")).toBeInTheDocument();
    expect(screen.queryByText("Funding size: No grant sizes.")).toBeNull();
    expect(screen.getByText(/three years in Assam/)).toBeInTheDocument();
    expect(screen.getByText("What would make this match stronger")).toBeInTheDocument();
    expect(screen.getByText("Add districts served.")).toBeInTheDocument();
    expect(screen.getByText(/Checks do not change the score/)).toBeInTheDocument();
    expect(screen.getByText("Upload three years of audited accounts")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open funder profile" })).toHaveAttribute("href", "/registry/funders/axis");
  });

  it("still renders a v2 detail with an eligibility criterion, no checks, and the funder's own bar", async () => {
    const v2: MatchDetail = {
      ...detail,
      rubric_version: "match-v2",
      detail: {
        ...detail.detail,
        criteria: [{ code: "eligibility", label: "Eligibility", max: 20, points: 10, status: "partial", note: "12A held", cites: [] }],
        score: { earned: 10, judged_max: 100, of_100: 10 },
        checks: undefined,
      },
    };
    call.mockResolvedValue(v2);
    show({ match: { ...match, card: { ...match.card, judged: null } } });
    expect(await screen.findByText("10/20")).toBeInTheDocument();
    expect(screen.getByText(/three years in Assam/)).toBeInTheDocument();
    expect(document.querySelector(".fm-check-grid")).toBeNull();
    expect(screen.queryByText(/Judged on/)).toBeNull();
  });

  it("shows a failed detail load", async () => {
    call.mockRejectedValue(new Error("Detail gone"));
    show();
    expect(await screen.findByText("Detail gone")).toBeInTheDocument();
  });

  it("gives a member no proposal button and no Hide", async () => {
    call.mockResolvedValue(detail);
    show({ mayRun: false });
    await screen.findByText("15/25");
    expect(screen.queryByRole("button", { name: /proposal/i })).toBeNull();
    expect(screen.queryByRole("button", { name: /Hide/ })).toBeNull();
  });

  it("starts a proposal named for the funder and opens it", async () => {
    call.mockResolvedValue(detail);
    start.mockResolvedValue(42);
    const p = show();
    await userEvent.click(screen.getByRole("button", { name: "Start a proposal brief" }));
    expect(screen.getByRole("textbox", { name: "Proposal name" })).toHaveValue("Axis proposal");
    await userEvent.click(screen.getByRole("button", { name: "Start" }));
    expect(start).toHaveBeenCalledWith("kabil", 50, "Axis proposal");
    await waitFor(() => expect(p.onOpen).toHaveBeenCalledWith({ id: 42 }));
  });

  it("keeps the form open with the reason when starting fails, and cancels", async () => {
    call.mockResolvedValue(detail);
    start.mockRejectedValue(new Error("Not allowed"));
    show();
    await userEvent.click(screen.getByRole("button", { name: "Start a proposal brief" }));
    await userEvent.click(screen.getByRole("button", { name: "Start" }));
    expect(await screen.findByText("Not allowed")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByRole("button", { name: "Start a proposal brief" })).toBeInTheDocument();
  });

  it("opens the one proposal, or the funder's list when there are several, for anyone", async () => {
    call.mockResolvedValue(detail);
    const a = show({ proposals: one, mayRun: false });
    await userEvent.click(screen.getByRole("button", { name: "Open proposal →" }));
    expect(a.onOpen).toHaveBeenCalledWith({ id: 1 });
    const b = show({ proposals: two });
    await userEvent.click(screen.getAllByRole("button", { name: "Open proposal →" })[1]);
    expect(b.onOpen).toHaveBeenCalledWith({ funderId: 50 });
    expect(screen.queryByRole("button", { name: /Start/ })).toBeNull();
  });

  it("hides the funder and reports the move", async () => {
    call.mockResolvedValue(detail);
    const p = show();
    await userEvent.click(screen.getByRole("button", { name: /Hide/ }));
    expect(call).toHaveBeenCalledWith("/api/funder-matches/hidden/50?org=kabil", "PUT");
    await waitFor(() => expect(p.onMoved).toHaveBeenCalledWith(true));
  });

  it("restores a hidden funder, and shows a failure", async () => {
    call.mockImplementation(async (path: string, method?: string) => {
      if (method === "DELETE") throw new Error("Only staff");
      return detail;
    });
    const p = show({ match: { ...match, hidden: true } });
    await userEvent.click(screen.getByRole("button", { name: /Restore/ }));
    expect(call).toHaveBeenCalledWith("/api/funder-matches/hidden/50?org=kabil", "DELETE");
    expect(await screen.findByText("Only staff")).toBeInTheDocument();
    expect(p.onMoved).not.toHaveBeenCalled();
  });

  it("keeps Start disabled for an empty or blank title", async () => {
    call.mockResolvedValue(detail);
    show();
    await userEvent.click(screen.getByRole("button", { name: "Start a proposal brief" }));
    const name = screen.getByRole("textbox", { name: "Proposal name" });
    await userEvent.clear(name);
    expect(screen.getByRole("button", { name: "Start" })).toBeDisabled();
    await userEvent.type(name, "   ");
    expect(screen.getByRole("button", { name: "Start" })).toBeDisabled();
  });

  it("leaves the row alone and shows the error when Hide fails, even if the detail failed to load", async () => {
    call.mockImplementation(async (path: string, method?: string) => {
      throw new Error(method === "PUT" ? "Hide refused" : "Detail gone");
    });
    const p = show();
    expect(await screen.findByText("Detail gone")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Hide/ }));
    expect(await screen.findByText("Hide refused")).toBeInTheDocument();
    expect(screen.getByText("Detail gone")).toBeInTheDocument();
    expect(p.onMoved).not.toHaveBeenCalled();
  });

  it("sends one request on a double click of Hide", async () => {
    call.mockImplementation(async (path: string, method?: string) => (method ? new Promise(() => {}) : detail));
    show();
    const hide = screen.getByRole("button", { name: /Hide/ });
    await userEvent.dblClick(hide);
    expect(call.mock.calls.filter((c) => c[1] === "PUT")).toHaveLength(1);
  });
});
