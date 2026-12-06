import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AskMemoryCard } from "@/features/settings/AskMemoryCard";
import { memoryRequest, type AskMemory } from "@/features/settings/ask-memory-api";

vi.mock("@/features/settings/ask-memory-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/settings/ask-memory-api")>()),
  memoryRequest: vi.fn(),
}));

const request = vi.mocked(memoryRequest);
beforeEach(() => {
  request.mockReset();
});

const mine: AskMemory = { id: 1, org_id: null, org_name: null, kind: "preference", text: "short tables",
  saved_at: "2026-12-05T00:00:00Z", can_change: true };
const orgs: AskMemory = { id: 2, org_id: 9, org_name: "KABIL", kind: "org_profile", text: "health camps",
  saved_at: "2026-12-05T00:00:00Z", can_change: false };

describe("AskMemoryCard", () => {
  it("says it is empty, and offers no Edit on an org row the person cannot change", () => {
    const { unmount } = render(<AskMemoryCard initial={[]} />);
    expect(screen.getByText(/Nothing yet/)).toBeInTheDocument();
    unmount();
    render(<AskMemoryCard initial={[mine, orgs]} />);
    expect(screen.getByText(/deleting one stops ask using it/i)).toBeInTheDocument();
    const orgRow = screen.getByText("health camps").closest("li")!;
    expect(within(orgRow).queryByRole("button")).toBeNull();
    expect(within(orgRow).getByText(/KABIL/)).toBeInTheDocument();
  });

  it("edits and deletes a row", async () => {
    request.mockResolvedValueOnce({ row: { ...mine, text: "tables under 10 rows" } }).mockResolvedValueOnce({ row: null });
    render(<AskMemoryCard initial={[mine]} />);
    await userEvent.click(screen.getByRole("button", { name: "Edit" }));
    const box = screen.getByRole("textbox", { name: "Edit this memory" });
    await userEvent.clear(box);
    await userEvent.type(box, "tables under 10 rows");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(request).toHaveBeenCalledWith(1, "PATCH", "tables under 10 rows");
    expect(await screen.findByText("tables under 10 rows")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(request).toHaveBeenLastCalledWith(1, "DELETE", undefined);
    expect(await screen.findByText(/Nothing yet/)).toBeInTheDocument();
  });

  it("shows the error and keeps the row", async () => {
    request.mockResolvedValue({ error: "That memory is gone, or you can no longer change it." });
    render(<AskMemoryCard initial={[mine]} />);
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(await screen.findByText(/That memory is gone/)).toBeInTheDocument();
    expect(screen.getByText("short tables")).toBeInTheDocument();
  });
});
