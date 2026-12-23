import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { MatchList, MatchRow, MeOut } from "@/lib/api";
import { navigation } from "@/tests/setup";

const call = vi.fn();
const getMe = vi.fn();
vi.mock("@/lib/api/rest", () => ({ call: (...a: unknown[]) => call(...a), getMe: () => getMe() }));
const proposals = vi.hoisted(() => ({ rows: [] as unknown[], start: vi.fn() }));
vi.mock("@/features/ask/views/proposals/api", () => ({
  useProposals: () => proposals.rows,
  startProposal: (...a: unknown[]) => proposals.start(...a),
}));
const orgsRequest = vi.hoisted(() => vi.fn());
vi.mock("@/features/settings/members-api", async (original) => ({
  ...(await original<typeof import("@/features/settings/members-api")>()),
  orgsRequest: (...a: unknown[]) => orgsRequest(...a),
}));
const setUrlParams = vi.fn();
vi.mock("@/lib/url", async (original) => ({
  ...(await original<typeof import("@/lib/url")>()),
  setUrlParams: (...a: unknown[]) => setUrlParams(...a),
}));

import { FunderMatchView } from "@/features/ask/views/FunderMatchView";

const ORGS = [
  { id: 1, slug: "kabil", name: "KABIL" },
  { id: 2, slug: "seva", name: "Seva" },
];
const staff: MeOut = { id: "u", email: null, is_staff: true, is_anonymous: false, memberships: [] };

const row = (id: number, name: string, score: number | null, tier: MatchRow["tier"], type = "csr_company"): MatchRow => ({
  id,
  funder: { id: id * 10, slug: name.toLowerCase(), name, funder_type: type },
  score,
  prev_score: id === 1 ? 70 : null,
  tier,
  held_back: false,
  hidden: false,
  hidden_by: null,
  hidden_at: null,
  card: { judged: null, checks: [], reasons: [{ kind: "fit", criterion: "theme", text: `${name} funds education` }, { kind: "gap", criterion: "geo", text: `${name} skips Assam` }] },
});

const list = (over: Partial<MatchList> = {}): MatchList => ({
  org: { id: 1, slug: "kabil", name: "KABIL" },
  may_run: true,
  run: { run_id: "r", run_at: "2026-10-01T00:00:00Z", rubric_version: "match-v2", funders_checked: 4, earlier_runs: 2 },
  counts: { strong: 1, medium: 1, weak: 1, not_scored: 1 },
  matches: [
    row(1, "Axis", 82, "strong"),
    row(2, "Tata", 60, "medium", "private_foundation"),
    row(3, "Weakly", 30, "weak"),
    row(4, "Nothing", null, "not_scored"),
  ],
  ...over,
});

const bucketBtn = (name: RegExp) => within(screen.getByRole("group", { name: "Show" })).getByRole("button", { name });
const nav = { open: vi.fn(), list: vi.fn() };
const route = (matches: MatchList | Error) =>
  call.mockImplementation(async (path: string, method?: string) => {
    if (path.startsWith("/api/funder-matches/runs")) return { run_id: "n", run_at: "x", funders_checked: 9, tiers: { strong: 2, medium: 3 } };
    if (path.includes("/hidden/")) return undefined;
    if (path.endsWith("/detail")) throw new Error("no detail");
    if (path.startsWith("/api/funder-matches") && !method) {
      if (matches instanceof Error) throw matches;
      return matches;
    }
    throw new Error(`unexpected ${path}`);
  });

beforeEach(() => {
  getMe.mockResolvedValue(staff);
  proposals.rows = [];
});
afterEach(() => vi.clearAllMocks());

describe("FunderMatchView", () => {
  it("asks for the matches straight away when the page already knows who is signed in", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} me={staff} />);
    expect(call).toHaveBeenCalledWith("/api/funder-matches?org=kabil");
    expect(await screen.findByRole("button", { name: /Axis/ })).toBeInTheDocument();
    expect(getMe).not.toHaveBeenCalled();
  });

  it("lists the shortlist by rank and counts the Hidden bucket", async () => {
    route(list({ matches: [...list().matches, { ...row(5, "Gone", 70, "medium"), hidden: true, hidden_by: "Asha", hidden_at: "2026-10-02T00:00:00Z" }] }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    expect(await screen.findByRole("button", { name: /Axis/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Tata/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Gone/ })).toBeNull();
    expect(bucketBtn(/Hidden/)).toHaveTextContent("1");
    expect(screen.getByText(/Latest run .* 4 funders checked · 2 earlier runs/)).toBeInTheDocument();
    expect(call).toHaveBeenCalledWith("/api/funder-matches?org=kabil");
    expect(screen.getByRole("combobox", { name: /Organisation · all/ })).toHaveTextContent("KABIL");
    await userEvent.click(bucketBtn(/Hidden/));
    expect(screen.getByText("Hidden by Asha, 2 Oct 2026")).toBeInTheDocument();
  });

  it("has no Low card and counts the Place unknown card from every tier", async () => {
    const flag = (m: MatchRow): MatchRow => ({ ...m, card: { ...m.card, look: "place_unknown" } });
    const [axis, tata, weakly, nothing] = list().matches;
    const gone = { ...flag(row(5, "Gone", 70, "medium")), hidden: true };
    route(list({ matches: [axis, flag(tata), flag(weakly), nothing, gone] }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    expect(within(screen.getByRole("group", { name: "Show" })).queryByRole("button", { name: /Low/ })).toBeNull();
    expect(bucketBtn(/Place unknown/)).toHaveTextContent("2");
    expect(bucketBtn(/Place unknown/)).toHaveTextContent("Theme fits; where they fund isn't recorded");
    await userEvent.click(bucketBtn(/Place unknown/));
    expect(screen.getByRole("button", { name: /Tata/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Weakly/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Axis/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Gone/ })).toBeNull();
  });

  it("says funders under 55 aren't kept and Ask Sangam can explain one", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    expect(
      screen.getByText("Funders scoring under 55 aren't kept. Ask Sangam can tell you why any one of them doesn't fit."),
    ).toHaveClass("muted");
    expect(screen.queryByText(/more funders score under 55/)).toBeNull();
  });

  it("a typed search lists matching funders from every tier, including under 55", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.click(bucketBtn(/Strong/));
    expect(screen.queryByRole("button", { name: /Weakly/ })).toBeNull();
    await userEvent.type(screen.getByRole("searchbox"), "weakly");
    expect(screen.getByRole("button", { name: /Weakly/ })).toBeInTheDocument();
  });

  it("a typed search leaves hidden rows out, and searches only them under Hidden", async () => {
    route(list({ matches: [...list().matches, { ...row(5, "Gone", 70, "medium"), hidden: true }] }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.type(screen.getByRole("searchbox"), "gone");
    expect(screen.queryByRole("button", { name: /Gone/ })).toBeNull();
    await userEvent.click(bucketBtn(/Hidden/));
    expect(screen.getByRole("button", { name: /Gone/ })).toBeInTheDocument();
    await userEvent.clear(screen.getByRole("searchbox"));
    await userEvent.type(screen.getByRole("searchbox"), "axis");
    expect(screen.queryByRole("button", { name: /Axis/ })).toBeNull();
  });

  it("an empty Place unknown says every theme-fit funder has a place", async () => {
    route(list({ run: { ...list().run!, rubric_version: "match-v5" } }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    expect(bucketBtn(/Place unknown/)).toHaveTextContent("0");
    await userEvent.click(bucketBtn(/Place unknown/));
    expect(screen.getByText("Every funder whose theme fits has a place recorded.")).toBeInTheDocument();
  });

  it("on a run saved before v5 an empty Place unknown asks for a rerun", async () => {
    route(list({ run: { ...list().run!, rubric_version: "match-v4" } }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.click(bucketBtn(/Place unknown/));
    expect(screen.getByText("Run the match again to see funders whose place isn't recorded.")).toBeInTheDocument();
  });

  it("a filter that hides every Place unknown funder says so, not that none exist", async () => {
    const flagged = { ...row(3, "Weakly", 30, "weak"), card: { ...row(3, "Weakly", 30, "weak").card, look: "place_unknown" as const } };
    route(list({ run: { ...list().run!, rubric_version: "match-v5" }, matches: [row(1, "Northwind", 82, "strong"), row(2, "Acme", 60, "medium", "private_foundation"), flagged] }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Northwind/ });
    await userEvent.click(bucketBtn(/Place unknown/));
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Funder type" }), "Private or family foundation");
    expect(screen.getByText("No funders match these filters for KABIL.")).toBeInTheDocument();
  });

  it("a Place unknown whose flagged funders are all hidden does not claim none exist", async () => {
    const flagged = { ...row(3, "Weakly", 30, "weak"), hidden: true, card: { ...row(3, "Weakly", 30, "weak").card, look: "place_unknown" as const } };
    route(list({ run: { ...list().run!, rubric_version: "match-v5" }, matches: [row(1, "Northwind", 82, "strong"), flagged] }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Northwind/ });
    await userEvent.click(bucketBtn(/Place unknown/));
    expect(screen.queryByText("Every funder whose theme fits has a place recorded.")).toBeNull();
  });

  it("caps the shortlist at 15 and pages a long bucket", async () => {
    const many = Array.from({ length: 20 }, (_, i) => row(i + 1, `Funder${String(i + 1).padStart(2, "0")}`, 90 - i, "strong"));
    route(list({ matches: many }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Funder01/ });
    expect(screen.getAllByRole("button", { expanded: false })).toHaveLength(15);
    await userEvent.click(bucketBtn(/Strong/));
    expect(screen.getAllByRole("button", { expanded: false })).toHaveLength(15);
    expect(screen.getByRole("button", { name: /Show 5 more/ })).toBeInTheDocument();
  });

  it("opens one row at a time", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await userEvent.click(await screen.findByRole("button", { name: /Axis/ }));
    expect(screen.getByRole("article", { name: "Axis" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Tata/ }));
    expect(screen.queryByRole("article", { name: "Axis" })).toBeNull();
    expect(screen.getByRole("article", { name: "Tata" })).toBeInTheDocument();
  });

  it("narrows by bucket, funder type and search", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.click(bucketBtn(/Strong/));
    expect(screen.queryByRole("button", { name: /Tata/ })).toBeNull();
    await userEvent.click(bucketBtn(/Shortlist/));
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Funder type" }), "Private or family foundation");
    expect(screen.queryByRole("button", { name: /Axis/ })).toBeNull();
    expect(screen.getByRole("button", { name: /Tata/ })).toBeInTheDocument();
    await userEvent.type(screen.getByRole("searchbox"), "zzz");
    expect(screen.getByText("No funders match these filters for KABIL.")).toBeInTheDocument();
  });

  it("filters by check state", async () => {
    const m = list().matches;
    m[0].card.checks = [{ key: "12a", state: "held" }];
    m[1].card.checks = [{ key: "12a", state: "short" }];
    route(list({ matches: m }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Checks" }), "missing");
    expect(screen.queryByRole("button", { name: /Axis/ })).toBeNull();
    expect(screen.getByRole("button", { name: /Tata/ })).toBeInTheDocument();
  });

  it("does not count an unreadable check as missing", async () => {
    const m = list().matches;
    m[0].card.checks = [{ key: "12a", state: "unreadable" }];
    m[1].card.checks = [{ key: "12a", state: "short" }];
    route(list({ matches: m }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Checks" }), "missing");
    expect(screen.queryByRole("button", { name: /Axis/ })).toBeNull();
    expect(screen.getByRole("button", { name: /Tata/ })).toBeInTheDocument();
  });

  it("leaves a row with no checks out of both check filters", async () => {
    const m = list().matches;
    m[0].card.checks = [{ key: "12a", state: "held" }];
    m[1].card.checks = [{ key: "12a", state: "short" }];
    route(list({ matches: m }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    for (const option of ["held", "missing"]) {
      await userEvent.selectOptions(screen.getByRole("combobox", { name: "Checks" }), option);
      expect(screen.queryByRole("button", { name: /Weakly/ })).toBeNull();
    }
  });

  it("closes the open row when the bucket changes", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await userEvent.click(await screen.findByRole("button", { name: /Axis/ }));
    await userEvent.click(bucketBtn(/Strong/));
    await userEvent.click(bucketBtn(/Shortlist/));
    expect(screen.queryByRole("article", { name: "Axis" })).toBeNull();
  });

  it("filters by whether a proposal was started", async () => {
    proposals.rows = [{ id: 7, org: { slug: "kabil" }, funder: { id: 10 } }];
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Proposal" }), "none");
    expect(screen.queryByRole("button", { name: /Axis/ })).toBeNull();
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Proposal" }), "has");
    await userEvent.click(screen.getByRole("button", { name: /Axis/ }));
    await userEvent.click(screen.getByRole("button", { name: "Open proposal →" }));
    expect(nav.open).toHaveBeenCalledWith(7);
  });

  it("reruns the match for the active organisation and reloads", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await userEvent.click(await screen.findByRole("button", { name: "Rerun match" }));
    expect(call).toHaveBeenCalledWith("/api/funder-matches/runs?org=kabil", "POST");
    expect(await screen.findByRole("status")).toHaveTextContent("Saved · 9 funders checked · 2 strong, 3 medium");
    await waitFor(() => expect(call.mock.calls.filter(([p]) => p === "/api/funder-matches?org=kabil")).toHaveLength(2));
  });

  it("shows a failed rerun", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    call.mockRejectedValueOnce(new Error("Only stewards may run"));
    await userEvent.click(screen.getByRole("button", { name: "Rerun match" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Only stewards may run");
  });

  it("picks another organisation through the address", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.click(screen.getByRole("combobox", { name: /Organisation/ }));
    await userEvent.click(screen.getByRole("option", { name: "Seva" }));
    expect(setUrlParams).toHaveBeenCalledWith({ org: "seva" }, "replace");
  });

  it("keeps the matches when the organisation already shown is picked again", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} me={staff} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.click(screen.getByRole("combobox", { name: /Organisation · all/ }));
    await userEvent.click(screen.getByRole("option", { name: "KABIL" }));
    expect(screen.queryByRole("listbox", { name: "Organisations" })).toBeNull();
    expect(screen.getByRole("button", { name: /Axis/ })).toBeInTheDocument();
    expect(screen.queryByText("Loading…")).toBeNull();
    expect(setUrlParams).not.toHaveBeenCalled();
  });

  it("lists staff the first 10 organisations and searches every one", async () => {
    const many = Array.from({ length: 12 }, (_, i) => ({ id: i + 1, slug: `org-${i + 1}`, name: `Org ${String(i + 1).padStart(2, "0")}` }));
    orgsRequest.mockResolvedValue({ orgs: [{ id: 99, slug: "pratham", name: "Pratham" }], more: false });
    route(list({ org: { id: 1, slug: "org-1", name: "Org 01" } }));
    render(<FunderMatchView orgs={many} nav={nav} me={staff} />);
    await userEvent.click(screen.getByRole("combobox", { name: /Organisation · all/ }));
    expect(within(screen.getByRole("listbox", { name: "Organisations" })).getAllByRole("option")).toHaveLength(10);
    expect(screen.queryByRole("option", { name: "Org 11" })).toBeNull();
    await userEvent.type(screen.getByRole("combobox", { name: "Search organisations" }), "prat");
    await userEvent.click(await screen.findByRole("option", { name: "Pratham" }));
    expect(orgsRequest).toHaveBeenLastCalledWith("prat");
    expect(setUrlParams).toHaveBeenCalledWith({ org: "pratham" }, "replace");
  });

  it("keeps the name of an organisation picked from search while its matches load or fail", async () => {
    orgsRequest.mockResolvedValue({ orgs: [{ id: 99, slug: "pratham", name: "Pratham" }], more: false });
    call.mockImplementation(async (path: string) => {
      if (path === "/api/funder-matches?org=kabil") return list();
      throw new Error("Could not load matches");
    });
    const { rerender } = render(<FunderMatchView orgs={ORGS} nav={nav} me={staff} />);
    await screen.findByRole("button", { name: /Axis/ });
    await userEvent.click(screen.getByRole("combobox", { name: /Organisation · all/ }));
    await userEvent.type(screen.getByRole("combobox", { name: "Search organisations" }), "prat");
    await userEvent.click(await screen.findByRole("option", { name: "Pratham" }));
    expect(setUrlParams).toHaveBeenCalledWith({ org: "pratham" }, "replace");
    navigation.search = new URLSearchParams("org=pratham");
    rerender(<FunderMatchView orgs={ORGS} nav={nav} me={staff} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load matches");
    expect(screen.getByRole("combobox", { name: /Organisation · all/ })).toHaveTextContent("Pratham");
  });

  it("says plainly when the organisation in the address cannot be found", async () => {
    navigation.search = new URLSearchParams("org=no-such-org");
    route(Object.assign(new Error("org no-such-org not found"), { status: 404 }));
    render(<FunderMatchView orgs={ORGS} nav={nav} me={staff} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("We couldn't find this organisation. It may have been renamed or removed.");
    expect(screen.queryByText(/org no-such-org not found/)).toBeNull();
  });

  it("drops the last organisation's error as soon as another is picked", async () => {
    navigation.search = new URLSearchParams("org=no-such-org");
    call.mockImplementation((path: string) =>
      path.startsWith("/api/funder-matches?org=no-such-org")
        ? Promise.reject(Object.assign(new Error("not found"), { status: 404 }))
        : new Promise(() => {}),
    );
    render(<FunderMatchView orgs={ORGS} nav={nav} me={staff} />);
    await screen.findByRole("alert");
    await userEvent.click(screen.getByRole("combobox", { name: /Organisation · all/ }));
    await userEvent.click(screen.getByRole("option", { name: "KABIL" }));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });

  it("loads again when the organisation in the address is picked after its load failed", async () => {
    navigation.search = new URLSearchParams("org=pratham");
    orgsRequest.mockResolvedValue({ orgs: [{ id: 99, slug: "pratham", name: "Pratham" }], more: false });
    route(new Error("Could not load matches"));
    render(<FunderMatchView orgs={ORGS} nav={nav} me={staff} />);
    await screen.findByRole("alert");
    route(list({ org: { id: 99, slug: "pratham", name: "Pratham" } }));
    await userEvent.click(screen.getByRole("combobox", { name: /Organisation · all/ }));
    await userEvent.type(screen.getByRole("combobox", { name: "Search organisations" }), "prat");
    await userEvent.click(await screen.findByRole("option", { name: "Pratham" }));
    expect(await screen.findByRole("button", { name: /Axis/ })).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("opens for staff an organisation from the address that is not listed", async () => {
    navigation.search = new URLSearchParams("org=pratham");
    route(list({ org: { id: 99, slug: "pratham", name: "Pratham" } }));
    render(<FunderMatchView orgs={ORGS} nav={nav} me={staff} />);
    await screen.findByRole("button", { name: /Axis/ });
    expect(call).toHaveBeenCalledWith("/api/funder-matches?org=pratham");
    expect(screen.getByRole("combobox", { name: /Organisation · all/ })).toHaveTextContent("Pratham");
  });

  it("uses the organisation in the address when it is one of yours", async () => {
    navigation.search = new URLSearchParams("org=seva");
    route(list({ org: { id: 2, slug: "seva", name: "Seva" } }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    expect(call).toHaveBeenCalledWith("/api/funder-matches?org=seva");
  });

  it("says when no match is saved yet, for a runner and a reader", async () => {
    route(list({ run: null, matches: [] }));
    const { unmount } = render(<FunderMatchView orgs={ORGS} nav={nav} />);
    expect(await screen.findByText("No match saved for KABIL yet")).toBeInTheDocument();
    expect(screen.getByText("Not run yet")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run the first match" })).toBeInTheDocument();
    unmount();
    route(list({ run: null, matches: [], may_run: false }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    expect(await screen.findByText(/Its stewards, admins or Sangam staff/)).toBeInTheDocument();
  });

  it("shows a member their one organisation, fixed", async () => {
    getMe.mockResolvedValue({ ...staff, is_staff: false, memberships: [{ org_id: 1, org_slug: "kabil", org_name: "KABIL", role: "member" }] });
    route(list({ may_run: false }));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await screen.findByRole("button", { name: /Axis/ });
    expect(screen.getByText("Your organisation")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Rerun/ })).toBeNull();
    expect(screen.queryByRole("button", { name: "Start a proposal" })).toBeNull();
  });

  it("labels the picker for a steward of several organisations", async () => {
    const memberships = ORGS.map((o) => ({ org_id: o.id, org_slug: o.slug, org_name: o.name, role: "steward" }));
    getMe.mockResolvedValue({ ...staff, is_staff: false, memberships });
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    expect(await screen.findByRole("combobox", { name: /Organisation · 2 you steward/ })).toBeInTheDocument();
  });

  it("filters a steward's own organisations without searching the rest", async () => {
    const memberships = ORGS.map((o) => ({ org_id: o.id, org_slug: o.slug, org_name: o.name, role: "steward" }));
    getMe.mockResolvedValue({ ...staff, is_staff: false, memberships });
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await userEvent.click(await screen.findByRole("combobox", { name: /you steward/ }));
    await userEvent.type(screen.getByRole("combobox", { name: "Search organisations" }), "sev");
    expect(screen.getByRole("option", { name: "Seva" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "KABIL" })).toBeNull();
    expect(orgsRequest).not.toHaveBeenCalled();
  });

  it("tells someone with no organisation what to do", async () => {
    getMe.mockResolvedValue({ ...staff, is_staff: false, memberships: [] });
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    expect(await screen.findByText("Funder Match works for an organisation")).toBeInTheDocument();
    expect(call).not.toHaveBeenCalled();
  });

  it("shows loading, then a failed load", async () => {
    route(new Error("Matches unavailable"));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Matches unavailable");
    expect(screen.queryByText("Loading…")).toBeNull();
  });

  it("shows a failed sign-in lookup", async () => {
    getMe.mockRejectedValue(new Error("Sign in again"));
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Sign in again");
  });

  it("moves a hidden row to Hidden and a restored one back", async () => {
    route(list());
    render(<FunderMatchView orgs={ORGS} nav={nav} />);
    await userEvent.click(await screen.findByRole("button", { name: /Axis/ }));
    await userEvent.click(screen.getByRole("button", { name: /Hide/ }));
    await waitFor(() => expect(screen.queryByRole("button", { name: /Axis/ })).toBeNull());
    expect(call).toHaveBeenCalledWith("/api/funder-matches/hidden/10?org=kabil", "PUT");
    await userEvent.click(bucketBtn(/Hidden/));
    await userEvent.click(screen.getByRole("button", { name: /Axis/ }));
    await userEvent.click(screen.getByRole("button", { name: /Restore/ }));
    await waitFor(() => expect(screen.queryByRole("button", { name: /Axis/ })).toBeNull());
    expect(call).toHaveBeenCalledWith("/api/funder-matches/hidden/10?org=kabil", "DELETE");
  });
});
