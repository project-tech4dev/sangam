import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { OrgMembersCard } from "@/features/settings/OrgMembersCard";
import { StaffMembersCard } from "@/features/settings/StaffMembersCard";
import { membersRequest, orgsRequest, type OrgMember } from "@/features/settings/members-api";

vi.mock("@/features/settings/members-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/settings/members-api")>()),
  membersRequest: vi.fn(),
  orgsRequest: vi.fn(),
}));

const request = vi.mocked(membersRequest);
const search = vi.mocked(orgsRequest);
// Braces matter: mockReset returns the mock, which beforeEach would run as teardown.
beforeEach(() => {
  request.mockReset();
  search.mockReset();
});

const asha: OrgMember = { user_id: "u1", display_name: "Asha", email: "asha@k.org", role: "admin" };
const ravi: OrgMember = { user_id: "u2", display_name: null, email: "ravi@k.org", role: "member" };

describe("OrgMembersCard", () => {
  it("lists members, marks you, and invites the first one when empty", () => {
    const { unmount } = render(<OrgMembersCard orgId={7} orgName="KABIL" note="You are an admin." meId="u1" initialMembers={[asha, ravi]} />);
    expect(screen.getByRole("heading", { name: "Members of KABIL" })).toBeInTheDocument();
    expect(screen.getByText("(you)")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Role of ravi@k.org" })).toHaveValue("member");
    unmount();
    render(<OrgMembersCard orgId={7} orgName="KABIL" note="" meId="u1" initialMembers={[]} />);
    expect(screen.getByText("No members yet. Add the first one below.")).toBeInTheDocument();
  });

  it("adds a member with the chosen role and clears the email", async () => {
    request.mockResolvedValue({ members: [asha, ravi] });
    render(<OrgMembersCard orgId={7} orgName="KABIL" note="" meId="u1" initialMembers={[asha]} />);
    const email = screen.getByRole("textbox", { name: "Email of the person to add" });
    await userEvent.type(email, "ravi@k.org");
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Role" }), "steward");
    await userEvent.click(screen.getByRole("button", { name: "Add member" }));
    expect(request).toHaveBeenCalledWith(7, "POST", "", { email: "ravi@k.org", role: "steward" });
    expect(await screen.findByText("ravi@k.org")).toBeInTheDocument();
    expect(email).toHaveValue("");
  });

  it("changes a role and removes a member", async () => {
    request.mockResolvedValueOnce({ members: [asha, { ...ravi, role: "steward" }] }).mockResolvedValueOnce({ members: [asha] });
    render(<OrgMembersCard orgId={7} orgName="KABIL" note="" meId="u1" initialMembers={[asha, ravi]} />);
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Role of ravi@k.org" }), "steward");
    expect(request).toHaveBeenCalledWith(7, "PATCH", "/u2", { role: "steward" });
    await waitFor(() => expect(screen.getByRole("combobox", { name: "Role of ravi@k.org" })).toHaveValue("steward"));
    const row = screen.getByText("ravi@k.org").closest("tr")!;
    await userEvent.click(within(row).getByRole("button", { name: "Remove" }));
    expect(request).toHaveBeenLastCalledWith(7, "DELETE", "/u2", undefined);
    await waitFor(() => expect(screen.queryByText("ravi@k.org")).not.toBeInTheDocument());
  });

  it("shows the server's error and keeps the email typed", async () => {
    request.mockResolvedValue({ error: "No Sangam user has that email." });
    render(<OrgMembersCard orgId={7} orgName="KABIL" note="" meId="u1" initialMembers={[asha]} />);
    await userEvent.type(screen.getByRole("textbox", { name: "Email of the person to add" }), "x@y.org");
    await userEvent.click(screen.getByRole("button", { name: "Add member" }));
    expect(await screen.findByText("No Sangam user has that email.")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Email of the person to add" })).toHaveValue("x@y.org");
    expect(screen.getByText("asha@k.org")).toBeInTheDocument();
  });
});

describe("StaffMembersCard", () => {
  const orgs = [{ id: 1, name: "KABIL" }, { id: 2, name: "Seva" }];
  const picker = () => screen.getByRole("combobox", { name: "Organisation" });
  const field = () => screen.getByRole("combobox", { name: "Search organisations" });
  async function choose(name: string) {
    await userEvent.click(picker());
    await userEvent.click(await screen.findByRole("option", { name }));
  }

  it("turns the box into a focused search and loads the chosen organisation's members", async () => {
    request.mockResolvedValue({ members: [asha] });
    render(<StaffMembersCard orgs={orgs} meId="staff" />);
    expect(picker()).toHaveTextContent("Choose an organisation");
    expect(screen.queryByRole("option")).toBeNull();
    await userEvent.click(picker());
    expect(field()).toHaveFocus();
    await userEvent.click(screen.getByRole("option", { name: "KABIL" }));
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(picker()).toHaveTextContent("KABIL");
    expect(request).toHaveBeenCalledWith(1);
    expect(await screen.findByText("asha@k.org")).toBeInTheDocument();
    await userEvent.click(picker());
    expect(screen.getByRole("option", { name: "KABIL" })).toHaveAttribute("aria-selected", "true");
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(picker()).toHaveTextContent("KABIL");
  });

  it("opens the search from the search icon too", async () => {
    render(<StaffMembersCard orgs={orgs} meId="staff" />);
    await userEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(field()).toHaveFocus();
    expect(screen.getByRole("option", { name: "KABIL" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(field()).toHaveFocus();
    expect(screen.getByRole("listbox")).toBeInTheDocument();
  });

  it("keeps the list inside the page, where its reset and shadows apply", async () => {
    render(
      <div className="sangam-ui">
        <StaffMembersCard orgs={orgs} meId="staff" />
      </div>,
    );
    await userEvent.click(picker());
    expect(screen.getByRole("listbox").closest(".sangam-ui")).not.toBeNull();
  });

  it("leaves the members editor alone when the chosen organisation is picked again", async () => {
    request.mockResolvedValue({ members: [asha] });
    render(<StaffMembersCard orgs={orgs} meId="staff" />);
    await choose("KABIL");
    const email = await screen.findByRole("textbox", { name: "Email of the person to add" });
    await userEvent.type(email, "ravi@k.org");
    await choose("KABIL");
    expect(request).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("textbox", { name: "Email of the person to add" })).toHaveValue("ravi@k.org");
  });

  it("shows the error when members cannot be loaded", async () => {
    request.mockResolvedValue({ error: "Could not reach Sangam. Try again." });
    render(<StaffMembersCard orgs={orgs} meId="staff" />);
    await choose("Seva");
    expect(await screen.findByText("Could not reach Sangam. Try again.")).toBeInTheDocument();
    request.mockResolvedValue({ members: [asha] });
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(request).toHaveBeenLastCalledWith(2);
    expect(await screen.findByText("asha@k.org")).toBeInTheDocument();
    expect(screen.queryByText("Could not reach Sangam. Try again.")).toBeNull();
  });

  it("returns focus to the picker after a pick or Escape, not after a click elsewhere", async () => {
    request.mockResolvedValue({ members: [] });
    render(
      <>
        <StaffMembersCard orgs={orgs} meId="staff" />
        <button type="button">Elsewhere</button>
      </>,
    );
    await userEvent.click(picker());
    await userEvent.keyboard("{ArrowDown}{Enter}");
    expect(picker()).toHaveTextContent("Seva");
    expect(picker()).toHaveFocus();
    await userEvent.click(picker());
    await userEvent.keyboard("{Escape}");
    expect(picker()).toHaveFocus();
    await userEvent.click(picker());
    await userEvent.click(screen.getByRole("button", { name: "Elsewhere" }));
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(screen.getByRole("button", { name: "Elsewhere" })).toHaveFocus();
  });

  it("follows the mouse only when it moves, not when the list scrolls under it", async () => {
    request.mockResolvedValue({ members: [] });
    render(<StaffMembersCard orgs={[...orgs, { id: 3, name: "Pratham" }]} meId="staff" />);
    await userEvent.click(picker());
    const [first, second, third] = screen.getAllByRole("option");
    const at = { clientX: 5, clientY: 5 };
    const active = () => field().getAttribute("aria-activedescendant");
    fireEvent.mouseOver(second, at);
    fireEvent.mouseMove(second, at);
    fireEvent.mouseMove(second, { clientX: 5, clientY: 6 });
    expect(active()).toBe(second.id);
    await userEvent.keyboard("{ArrowDown}");
    fireEvent.mouseOver(first, { clientX: 5, clientY: 6 });
    fireEvent.mouseMove(first, { clientX: 5, clientY: 6 });
    expect(active()).toBe(third.id);
  });

  it("never shows one organisation's members under another after a quick switch", async () => {
    const answers: ((v: { members: OrgMember[] }) => void)[] = [];
    request.mockImplementation(() => new Promise((r) => answers.push(r)));
    render(<StaffMembersCard orgs={orgs} meId="staff" />);
    await choose("KABIL");
    await choose("Seva");
    await act(async () => answers[0]({ members: [asha] }));
    await act(async () => answers[1]({ members: [ravi] }));
    expect(picker()).toHaveTextContent("Seva");
    expect(screen.queryByText("asha@k.org")).toBeNull();
  });

  it("searches organisations, picks with the keyboard, and starts fresh when reopened", async () => {
    request.mockResolvedValue({ members: [] });
    search.mockResolvedValue({ orgs: [{ id: 99, name: "Pratham" }, { id: 98, name: "Pratham Books" }], more: false });
    render(<StaffMembersCard orgs={orgs} meId="staff" />);
    await userEvent.click(picker());
    await userEvent.type(field(), "prat");
    expect(await screen.findByRole("option", { name: "Pratham" })).toBeInTheDocument();
    expect(search).toHaveBeenLastCalledWith("prat");
    expect(screen.queryByRole("option", { name: "KABIL" })).toBeNull();
    await userEvent.keyboard("{ArrowDown}{Enter}");
    expect(picker()).toHaveTextContent("Pratham Books");
    expect(request).toHaveBeenCalledWith(98);
    await userEvent.click(picker());
    expect(field()).toHaveValue("");
    expect(screen.getByRole("option", { name: "KABIL" })).toBeInTheDocument();
  });

  it("tells staff when a list is cut off, for the first page and for a search", async () => {
    const first = Array.from({ length: 10 }, (_, i) => ({ id: i + 1, name: `Org ${i + 1}` }));
    const hits = Array.from({ length: 50 }, (_, i) => ({ id: i + 100, name: `Seva ${i}` }));
    search.mockResolvedValue({ orgs: hits, more: true });
    render(<StaffMembersCard orgs={first} meId="staff" />);
    await userEvent.click(picker());
    expect(screen.getByText("Showing the first 10. Type to search every organisation.")).toBeInTheDocument();
    await userEvent.type(field(), "seva");
    expect(await screen.findByText("Showing the first 50 matches. Type more to narrow them.")).toBeInTheDocument();
  });

  it("says so when no organisation matches or the search fails", async () => {
    search.mockResolvedValueOnce({ orgs: [], more: false }).mockResolvedValueOnce({ error: "Could not search organisations. Try again." });
    render(<StaffMembersCard orgs={orgs} meId="staff" />);
    await userEvent.click(picker());
    const box = field();
    await userEvent.type(box, "zzz");
    expect(await screen.findByText("No organisation matches")).toBeInTheDocument();
    await userEvent.type(box, "y");
    expect(await screen.findByText("Could not search organisations. Try again.")).toBeInTheDocument();
  });
});
