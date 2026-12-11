import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { GraphPage } from "@/features/settings/graph/GraphPage";
import { apiGet } from "@/lib/api";

vi.mock("@/lib/api", () => ({ apiGet: vi.fn() }));
vi.mock("@/features/settings/graph/GraphWorkbench", () => ({
  GraphWorkbench: ({ status }: { status: unknown }) => <div data-testid="workbench">{JSON.stringify(status)}</div>,
}));

const get = vi.mocked(apiGet);
const api = (routes: Record<string, unknown>) =>
  get.mockImplementation(async (path: string) => {
    const value = routes[path];
    if (value instanceof Error) throw value;
    return value as never;
  });

beforeEach(() => {
  get.mockReset();
});

describe("GraphPage", () => {
  it("asks a signed-out visitor to sign in", async () => {
    api({ "/api/me": new Error("401"), "/api/graph/status": new Error("401") });
    render(await GraphPage());
    expect(screen.getByRole("heading", { name: "Knowledge graph" })).toBeInTheDocument();
    expect(screen.getByText("Sign in to use the knowledge graph.")).toBeInTheDocument();
    expect(screen.queryByTestId("workbench")).not.toBeInTheDocument();
  });

  it("keeps non-staff out", async () => {
    api({ "/api/me": { is_staff: false }, "/api/graph/status": { enabled: true, reason: "" } });
    render(await GraphPage());
    expect(screen.getByText("Adding to the knowledge graph is for Sangam staff.")).toBeInTheDocument();
    expect(screen.queryByTestId("workbench")).not.toBeInTheDocument();
  });

  it("gives staff the workbench with the graph status", async () => {
    api({ "/api/me": { is_staff: true }, "/api/graph/status": { enabled: true, reason: "" } });
    render(await GraphPage());
    expect(screen.getByTestId("workbench")).toHaveTextContent('{"enabled":true,"reason":""}');
  });

  it("passes a null status to the workbench when the status call fails", async () => {
    api({ "/api/me": { is_staff: true }, "/api/graph/status": new Error("down") });
    render(await GraphPage());
    expect(screen.getByTestId("workbench")).toHaveTextContent("null");
  });
});
