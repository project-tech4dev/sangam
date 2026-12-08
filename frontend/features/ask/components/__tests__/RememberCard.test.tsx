import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

type Config = {
  enabled: (e: { value: unknown }) => boolean;
  render: (p: { event: { value: unknown }; resolve: (v: unknown) => void }) => ReactElement;
};
const pause = vi.hoisted(() => ({ event: null as { value: unknown } | null, resolve: vi.fn() }));

vi.mock("@copilotkit/react-core/v2", () => ({
  useInterrupt: (cfg: Config) => (pause.event && cfg.enabled(pause.event) ? cfg.render({ event: pause.event, resolve: pause.resolve }) : null),
}));

import { RememberCard, memoryDecision, proposedMemories } from "../RememberCard";

const remember = (args: Record<string, unknown>) => ({ value: { action_requests: [{ name: "remember", args }] } });
const paused = vi.fn();
const index = { orgs: new Map([[9, { slug: "kabil", name: "KABIL" }]]) } as never;

beforeEach(() => {
  pause.event = null;
  pause.resolve.mockReset();
  paused.mockReset();
});

describe("proposedMemories", () => {
  it("reads every remember call's arguments and ignores any other interrupt", () => {
    expect(proposedMemories(JSON.stringify(remember({ kind: "preference", text: "short tables" }).value))).toEqual([{
      kind: "preference", text: "short tables", org_id: null,
    }]);
    expect(proposedMemories({ action_requests: [{ name: "choose_sources", args: {} }] })).toBeNull();
    expect(proposedMemories({ action_requests: [] })).toBeNull();
    expect(proposedMemories("not json")).toBeNull();
  });

  it("approves unchanged text, edits changed text, and rejects No", () => {
    const p = { kind: "preference", text: "short tables", org_id: null };
    expect(memoryDecision(p, "short tables ")).toEqual({ type: "approve" });
    expect(memoryDecision(p, "tables under 10 rows")).toEqual({
      type: "edit", edited_action: { name: "remember", args: { ...p, text: "tables under 10 rows" } },
    });
    expect(memoryDecision(p, null)).toEqual({ type: "reject" });
  });
});

describe("RememberCard", () => {
  it("names who will see an org memory and saves the edited text", async () => {
    pause.event = remember({ kind: "org_profile", text: "health camps", org_id: 9 });
    render(<RememberCard agentId="sangam-chat-t" index={index} onPaused={paused} />);
    expect(screen.getByText(/Everyone in KABIL will see this/)).toBeInTheDocument();
    expect(paused).toHaveBeenLastCalledWith(true);
    const box = screen.getByRole("textbox", { name: "What Ask will remember" });
    await userEvent.type(box, " in Udalguri");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(pause.resolve).toHaveBeenCalledWith({ decisions: [{
      type: "edit", edited_action: { name: "remember", args: { kind: "org_profile", text: "health camps in Udalguri", org_id: 9 } },
    }] });
  });

  it("says a personal memory is private, and No writes nothing", async () => {
    pause.event = remember({ kind: "preference", text: "short tables" });
    render(<RememberCard agentId="sangam-chat-t" index={null} onPaused={paused} />);
    expect(screen.getByText(/Only you will see this/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "No, don't save" }));
    expect(pause.resolve).toHaveBeenCalledWith({ decisions: [{ type: "reject" }] });
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
  });

  it("shows a card for each remember call and resumes with one decision each, in order, once all are answered", async () => {
    pause.event = { value: { action_requests: [
      { name: "remember", args: { kind: "org_profile", text: "health camps", org_id: 9 } },
      { name: "remember", args: { kind: "funder_status", text: "Axis said no" } },
    ] } };
    render(<RememberCard agentId="sangam-chat-t" index={index} onPaused={paused} />);
    const saves = screen.getAllByRole("button", { name: "Save" });
    expect(saves).toHaveLength(2);
    await userEvent.click(screen.getAllByRole("button", { name: "No, don't save" })[1]);
    expect(pause.resolve).not.toHaveBeenCalled();
    await userEvent.click(saves[0]);
    expect(pause.resolve).toHaveBeenCalledOnce();
    expect(pause.resolve).toHaveBeenCalledWith({ decisions: [{ type: "approve" }, { type: "reject" }] });
  });

  it("will not save an emptied memory", async () => {
    pause.event = remember({ kind: "preference", text: "x" });
    render(<RememberCard agentId="sangam-chat-t" index={null} onPaused={paused} />);
    await userEvent.clear(screen.getByRole("textbox", { name: "What Ask will remember" }));
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
  });

  it("tells the chat it is open, and closed once it goes", () => {
    pause.event = remember({ kind: "preference", text: "x" });
    const { unmount } = render(<RememberCard agentId="sangam-chat-t" index={null} onPaused={paused} />);
    expect(paused).toHaveBeenLastCalledWith(true);
    unmount();
    expect(paused).toHaveBeenLastCalledWith(false);
  });
});
