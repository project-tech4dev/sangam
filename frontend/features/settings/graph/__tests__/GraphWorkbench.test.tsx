import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GraphWorkbench } from "@/features/settings/graph/GraphWorkbench";
import { graphRequest } from "@/features/settings/graph/graph-api";

vi.mock("@/features/settings/graph/graph-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/settings/graph/graph-api")>()),
  graphRequest: vi.fn(),
  graphStream: vi.fn(),
}));

const request = vi.mocked(graphRequest);
const on = { enabled: true, reason: "" };
beforeEach(() => {
  request.mockReset();
});

const openTab = (name: string) => userEvent.click(screen.getByRole("tab", { name }));

describe("GraphWorkbench", () => {
  it("explains why the graph is off, or that Sangam could not be reached", () => {
    const { unmount } = render(<GraphWorkbench status={{ enabled: false, reason: "no Neo4j configured" }} />);
    expect(screen.getByText("The knowledge graph is off: no Neo4j configured.")).toBeInTheDocument();
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();
    unmount();
    render(<GraphWorkbench status={null} />);
    expect(screen.getByText("The knowledge graph is off: could not reach Sangam.")).toBeInTheDocument();
  });

  it("starts on Add episode and switches tabs", async () => {
    render(<GraphWorkbench status={on} />);
    expect(screen.getByRole("tab", { name: "Add episode" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("textbox", { name: "Episode text" })).toBeInTheDocument();
    await openTab("Add documents");
    expect(screen.getByRole("heading", { name: "Add documents" })).toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "Episode text" })).not.toBeInTheDocument();
    await openTab("Sync catalog");
    expect(screen.getByRole("heading", { name: "Sync catalog" })).toBeInTheDocument();
  });

  describe("Add episode", () => {
    it("posts the text, name and group and shows what was extracted", async () => {
      request.mockResolvedValue({
        data: {
          entities: [{ name: "Pratham", type: "Organization", sangam_id: "org:1" }],
          facts: ["Pratham works in Assam"],
          dropped_facts: [],
          unmapped: [],
        },
      });
      render(<GraphWorkbench status={on} />);
      const add = screen.getByRole("button", { name: "Add episode" });
      expect(add).toBeDisabled();
      await userEvent.type(screen.getByRole("textbox", { name: "Episode text" }), "Pratham in Assam");
      await userEvent.type(screen.getByLabelText("Group"), "demo");
      await userEvent.click(add);
      expect(request).toHaveBeenCalledWith("POST", "/episodes", { text: "Pratham in Assam", name: "api-episode", group_id: "demo" });
      expect(await screen.findByText("Pratham ✓ org:1")).toBeInTheDocument();
      expect(screen.getByText("Pratham works in Assam")).toBeInTheDocument();
    });

    it("omits the group when empty and shows an error", async () => {
      request.mockResolvedValue({ error: "Graph is off." });
      render(<GraphWorkbench status={on} />);
      await userEvent.type(screen.getByRole("textbox", { name: "Episode text" }), "hello");
      await userEvent.click(screen.getByRole("button", { name: "Add episode" }));
      expect(request).toHaveBeenCalledWith("POST", "/episodes", { text: "hello", name: "api-episode" });
      expect(await screen.findByText("Graph is off.")).toBeInTheDocument();
    });
  });

  describe("Search", () => {
    const fact = (uuid: string, extra = {}) => ({
      uuid, fact: `fact ${uuid}`, name: "FUNDS", valid_at: null, invalid_at: null,
      source: { name: "Tata Trusts", type: "Funder", sangam_id: "f:1" },
      target: { name: "Pratham", type: "Organization", sangam_id: null }, ...extra,
    });

    it("sends the query, group and ticked types, and lists the facts with their ends", async () => {
      request.mockResolvedValue({
        data: { query: "who funds", facts: [fact("1"), fact("2", { source: null, invalid_at: "2024-03-05T00:00:00Z" })] },
      });
      render(<GraphWorkbench status={on} />);
      await openTab("Search");
      const go = screen.getByRole("button", { name: "Search" });
      expect(go).toBeDisabled();
      await userEvent.type(screen.getByLabelText("Query"), "who funds");
      await userEvent.type(screen.getByLabelText("Group (empty = all groups)"), "demo");
      await userEvent.click(screen.getByRole("checkbox", { name: "Funder" }));
      await userEvent.click(screen.getByRole("checkbox", { name: "Organization" }));
      await userEvent.click(screen.getByRole("checkbox", { name: "Organization" }));
      await userEvent.click(go);
      expect(request).toHaveBeenCalledWith("POST", "/search", {
        query: "who funds", group_id: "demo", limit: 20, types: ["Funder"],
      });
      expect(await screen.findByText("fact 1")).toBeInTheDocument();
      const first = screen.getByText("fact 1").closest("li")!;
      expect(first).toHaveTextContent("Tata Trusts (Funder ✓ f:1) → FUNDS → Pratham (Organization)");
      const second = screen.getByText("fact 2").closest("li")!;
      expect(second).toHaveTextContent("? → FUNDS → Pratham (Organization)");
      expect(second).toHaveTextContent("ended");
      expect(first).not.toHaveTextContent("ended");
    });

    it("searches all groups with no type filter by default, and says when nothing matched", async () => {
      request.mockResolvedValue({ data: { query: "zzz", facts: [] } });
      render(<GraphWorkbench status={on} />);
      await openTab("Search");
      await userEvent.type(screen.getByLabelText("Query"), "zzz");
      await userEvent.click(screen.getByRole("button", { name: "Search" }));
      expect(request).toHaveBeenCalledWith("POST", "/search", { query: "zzz", group_id: null, limit: 20, types: null });
      expect(await screen.findByText("No facts found.")).toBeInTheDocument();
    });

    it("shows a search error", async () => {
      request.mockResolvedValue({ error: "Could not reach Sangam. Try again." });
      render(<GraphWorkbench status={on} />);
      await openTab("Search");
      await userEvent.type(screen.getByLabelText("Query"), "x");
      await userEvent.click(screen.getByRole("button", { name: "Search" }));
      expect(await screen.findByText("Could not reach Sangam. Try again.")).toBeInTheDocument();
    });
  });

  describe("Sync catalog", () => {
    it("syncs a group and reports the counts by type", async () => {
      request.mockResolvedValue({
        data: {
          group_id: "demo", nodes: 10, edges: 7, added_nodes: 4, added_edges: 3, removed_nodes: 1, removed_edges: 0,
          by_type: { Organization: 6, Funder: 4 },
        },
      });
      render(<GraphWorkbench status={on} />);
      await openTab("Sync catalog");
      await userEvent.type(screen.getByLabelText("Group"), "demo");
      await userEvent.click(screen.getByRole("button", { name: "Sync catalog" }));
      expect(request).toHaveBeenCalledWith("POST", "/catalog", { group_id: "demo" });
      const summary = (await screen.findByText(/10 nodes/)).closest("p")!;
      expect(summary).toHaveTextContent("Group demo: 10 nodes (4 new, 1 removed) and 7 relationships (3 new, 0 removed).");
      expect(screen.getByText("Organization").nextElementSibling).toHaveTextContent("6");
      expect(screen.getByText("Funder").nextElementSibling).toHaveTextContent("4");
    });

    it("uses the default group when none is typed and shows an error", async () => {
      request.mockResolvedValue({ error: "Sync failed." });
      render(<GraphWorkbench status={on} />);
      await openTab("Sync catalog");
      await userEvent.click(screen.getByRole("button", { name: "Sync catalog" }));
      expect(request).toHaveBeenCalledWith("POST", "/catalog", {});
      expect(await screen.findByText("Sync failed.")).toBeInTheDocument();
    });
  });

  describe("Clear", () => {
    const groups = [
      { group_id: "demo", nodes: 5, episodes: 2 },
      { group_id: "", nodes: 3, episodes: 1 },
    ];

    it("lists the groups with a total, and the ungrouped row cannot be picked", async () => {
      request.mockResolvedValue({ data: groups });
      render(<GraphWorkbench status={on} />);
      await openTab("Clear");
      expect(request).toHaveBeenCalledWith("GET", "/groups");
      expect(await screen.findByRole("option", { name: "Everything (8 nodes)" })).toBeInTheDocument();
      expect(screen.getByRole("option", { name: "demo · 5 nodes, 2 episodes" })).toBeEnabled();
      expect(screen.getByRole("option", { name: /no group: clear with everything/ })).toBeDisabled();
    });

    it("needs a second click to confirm, then deletes the group and reloads the list", async () => {
      request
        .mockResolvedValueOnce({ data: groups })
        .mockResolvedValueOnce({ data: { group_id: "demo", nodes_deleted: 5 } })
        .mockResolvedValueOnce({ data: [{ group_id: "", nodes: 3, episodes: 1 }] });
      render(<GraphWorkbench status={on} />);
      await openTab("Clear");
      await screen.findByRole("option", { name: "Everything (8 nodes)" });
      await userEvent.selectOptions(screen.getByRole("combobox"), "demo");
      await userEvent.click(screen.getByRole("button", { name: "Clear" }));
      expect(request).toHaveBeenCalledTimes(1);
      await userEvent.click(screen.getByRole("button", { name: "Confirm: delete demo" }));
      expect(request).toHaveBeenNthCalledWith(2, "DELETE", "?group_id=demo");
      expect(await screen.findByText("Deleted 5 nodes from demo.")).toBeInTheDocument();
      expect(request).toHaveBeenNthCalledWith(3, "GET", "/groups");
      expect(await screen.findByRole("option", { name: "Everything (3 nodes)" })).toBeInTheDocument();
      expect(screen.getByRole("combobox")).toHaveValue("");
    });

    it("clears everything, and changing the group disarms the confirmation", async () => {
      request
        .mockResolvedValueOnce({ data: groups })
        .mockResolvedValueOnce({ data: { group_id: null, nodes_deleted: 8 } })
        .mockResolvedValueOnce({ data: [] });
      render(<GraphWorkbench status={on} />);
      await openTab("Clear");
      await screen.findByRole("option", { name: "Everything (8 nodes)" });
      await userEvent.click(screen.getByRole("button", { name: "Clear" }));
      expect(screen.getByRole("button", { name: "Confirm: delete the whole graph" })).toBeInTheDocument();
      await userEvent.selectOptions(screen.getByRole("combobox"), "demo");
      expect(screen.getByRole("button", { name: "Clear" })).toBeInTheDocument();
      await userEvent.selectOptions(screen.getByRole("combobox"), "");
      await userEvent.click(screen.getByRole("button", { name: "Clear" }));
      await userEvent.click(screen.getByRole("button", { name: "Confirm: delete the whole graph" }));
      expect(request).toHaveBeenNthCalledWith(2, "DELETE", "");
      expect(await screen.findByText("Deleted 8 nodes.")).toBeInTheDocument();
      expect(await screen.findByText("The graph is empty.")).toBeInTheDocument();
    });

    it("shows an error when the groups cannot be loaded and keeps Clear disabled", async () => {
      request.mockResolvedValue({ error: "Not staff." });
      render(<GraphWorkbench status={on} />);
      await openTab("Clear");
      expect(await screen.findByText("Not staff.")).toBeInTheDocument();
      const clear = screen.getByRole("button", { name: "Clear" });
      expect(clear).toBeDisabled();
      expect(within(screen.getByRole("combobox")).getByRole("option")).toHaveTextContent("Everything (0 nodes)");
    });
  });
});
