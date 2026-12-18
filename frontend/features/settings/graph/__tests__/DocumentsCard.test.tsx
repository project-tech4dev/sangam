import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DocumentsCard } from "@/features/settings/graph/DocumentsCard";
import { graphStream, type ChunkResult, type DocumentEvent } from "@/features/settings/graph/graph-api";

vi.mock("@/features/settings/graph/graph-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/settings/graph/graph-api")>()),
  graphStream: vi.fn(),
}));

const stream = vi.mocked(graphStream);
beforeEach(() => {
  stream.mockReset();
});

const chunk = (index: number, over: Partial<ChunkResult> = {}): ChunkResult => ({
  index, chars: 8000, status: "added",
  entities: [{ name: "Pratham", type: "Organization", sangam_id: "org:1" }],
  facts: ["Pratham works in Assam"], dropped_facts: ["stray"], unmapped: [], ...over,
});

// Replays events into the component's callback, like the NDJSON reader does.
const replay = (events: DocumentEvent[], failure: string | null = null) =>
  stream.mockImplementation(async (_path, _body, onEvent) => {
    for (const event of events) onEvent(event);
    return failure;
  });

const run = () => userEvent.click(screen.getByRole("button", { name: "Add documents" }));

const fullRun: DocumentEvent[] = [
  { event: "listing", bucket: "source-archive", prefix: "orgs/12/" },
  { event: "listed", bucket: "source-archive", prefix: "orgs/12/", group_id: "demo", found: 3, reading: ["a.pdf", "b.pdf"] },
  { event: "file_start", key: "a.pdf", number: 1, total: 2 },
  { event: "downloading", key: "a.pdf", bytes: 2048 },
  { event: "extracting", key: "a.pdf", bytes: 2048, type: "application/pdf" },
  { event: "chunked", key: "a.pdf", chars: 12000, chunks: 2, chunk_chars: 8000 },
  { event: "chunk_start", key: "a.pdf", index: 1, total: 2, chars: 8000, episode: "ep-1", group_id: "demo", preview: "Pratham runs" },
  { event: "chunk_done", key: "a.pdf", total: 2, episode: "ep-1", chunk: chunk(1) },
  { event: "chunk_start", key: "a.pdf", index: 2, total: 2, chars: 4000, episode: "ep-2", group_id: "demo", preview: "More text" },
  { event: "chunk_done", key: "a.pdf", total: 2, episode: "ep-2", chunk: chunk(2, { status: "skipped", entities: [], facts: [], dropped_facts: [] }) },
  { event: "file_done", file: { key: "a.pdf", status: "added", chunks: 2, entities: 1, facts: 1, dropped_facts: 1, reason: null,
      parts: [chunk(1), chunk(2, { status: "skipped", entities: [], facts: [], dropped_facts: [] })] } },
  { event: "file_done", file: { key: "b.pdf", status: "failed", chunks: 0, entities: 0, facts: 0, dropped_facts: 0, reason: "no text", parts: [] } },
  { event: "done" },
];

describe("DocumentsCard", () => {
  it("offers only the source-archive bucket", () => {
    render(<DocumentsCard />);
    const options = within(screen.getByRole("combobox")).getAllByRole("option");
    expect(options.map((o) => o.textContent)).toEqual(["source-archive"]);
  });

  it("streams from the chosen bucket, prefix, limit and group", async () => {
    replay([]);
    render(<DocumentsCard />);
    await userEvent.type(screen.getByPlaceholderText(/^orgs\/12\//), "orgs/12/");
    const limit = screen.getByRole("spinbutton");
    await userEvent.clear(limit);
    await userEvent.type(limit, "3");
    await userEvent.type(screen.getByLabelText("Group"), "demo");
    await run();
    expect(stream).toHaveBeenCalledWith(
      "/documents/stream",
      { bucket: "source-archive", prefix: "orgs/12/", limit: 3, group_id: "demo" },
      expect.any(Function),
      expect.any(AbortSignal),
    );
  });

  it("omits the group when none is typed", async () => {
    replay([]);
    render(<DocumentsCard />);
    await run();
    expect(stream.mock.calls[0][1]).toEqual({ bucket: "source-archive", prefix: "", limit: 5 });
  });

  it("shows streamed progress: log lines, totals, per-file rows and extracted chunks", async () => {
    replay(fullRun);
    render(<DocumentsCard />);
    await run();

    expect(await screen.findByText("Listing source-archive/orgs/12/…")).toBeInTheDocument();
    expect(screen.getByText("Found 3 files; reading 2 into group demo")).toBeInTheDocument();
    expect(screen.getByText("File 1 of 2: a.pdf")).toBeInTheDocument();
    expect(screen.getByText("Downloading a.pdf (2.0 KB)")).toBeInTheDocument();
    expect(screen.getByText("Extracting text from application/pdf (2.0 KB)")).toBeInTheDocument();
    expect(screen.getByText("12,000 characters → 2 chunks of up to 8,000")).toBeInTheDocument();
    expect(screen.getByText("Chunk 1/2 → Graphiti as episode ep-1")).toBeInTheDocument();
    expect(screen.getByText("Chunk 1/2: 1 entities, 1 facts kept, 1 dropped")).toBeInTheDocument();
    expect(screen.getByText("Chunk 2/2 already in the graph, skipped")).toBeInTheDocument();
    expect(screen.getByText("a.pdf: added")).toBeInTheDocument();
    expect(screen.getByText("b.pdf: failed (no text)")).toBeInTheDocument();
    expect(screen.getByText("Done")).toBeInTheDocument();

    expect(screen.getByText(/3 files under/)).toHaveTextContent("3 files under source-archive/orgs/12/ → group demo");
    expect(screen.getByText(/files · .* chunks added/)).toHaveTextContent(
      "2/2 files · 1 chunks added · 1 skipped · 1 entities · 1 facts kept · 1 dropped",
    );

    const rows = screen.getAllByRole("button", { name: /\.pdf/ });
    expect(rows[0]).toHaveTextContent("a.pdf");
    expect(rows[0]).toHaveTextContent("added");
    expect(rows[0]).toHaveTextContent("2/2 chunks · 1 entities · 1 facts");
    expect(rows[1]).toHaveTextContent("failed");
    expect(rows[1]).toHaveTextContent("0/? chunks");
    expect(screen.getByText("no text", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByText(/Chunk 1 of 2/)).toBeInTheDocument();
    expect(screen.getByText(/Chunk 2 of 2/)).toHaveTextContent("already in the graph");
    expect(screen.getByText("Pratham ✓ org:1")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add documents" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Stop" })).not.toBeInTheDocument();
  });

  it("shows the running file's current chunk and step while the stream is open", async () => {
    let release: () => void = () => {};
    stream.mockImplementation(async (_p, _b, onEvent) => {
      for (const event of fullRun.slice(0, 7)) onEvent(event);
      await new Promise<void>((resolve) => (release = resolve));
      return null;
    });
    render(<DocumentsCard />);
    await run();
    expect(await screen.findByText("Pratham runs…")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Running…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: /a\.pdf/ })).toHaveTextContent("Extracting entities from chunk 1 of 2");
    expect(screen.getByRole("button", { name: /b\.pdf/ })).toHaveTextContent("waiting");
    expect(screen.getByText(/ep-1/, { selector: "code" })).toBeInTheDocument();
    // Collapsing the row hides its chunk detail.
    await userEvent.click(screen.getByRole("button", { name: /a\.pdf/ }));
    expect(screen.queryByText("Pratham runs…")).not.toBeInTheDocument();
    release();
    await waitFor(() => expect(screen.getByRole("button", { name: "Add documents" })).toBeEnabled());
  });

  it("Stop aborts the stream and marks unfinished files as stopped", async () => {
    stream.mockImplementation(async (_p, _b, onEvent, signal) => {
      for (const event of fullRun.slice(0, 8)) onEvent(event);
      await new Promise<void>((resolve) => signal!.addEventListener("abort", () => resolve()));
      return null;
    });
    render(<DocumentsCard />);
    await run();
    await userEvent.click(await screen.findByRole("button", { name: "Stop" }));
    expect(await screen.findByText(/Stopped\. A chunk already sent to Graphiti finishes/)).toBeInTheDocument();
    expect(screen.getByText("Stopped after 1 of 2 chunks")).toBeInTheDocument();
    expect(screen.getByText("Stopped before it started")).toBeInTheDocument();
    expect(screen.getAllByText("stopped")).toHaveLength(2);
    expect(screen.queryByRole("button", { name: "Stop" })).not.toBeInTheDocument();
  });

  it("shows the failure message from the stream", async () => {
    replay([{ event: "listing", bucket: "source-archive", prefix: "" }], "The connection to Sangam dropped.");
    render(<DocumentsCard />);
    await run();
    expect(await screen.findByText("The connection to Sangam dropped.")).toBeInTheDocument();
    expect(screen.getByText("Listing source-archive/…")).toBeInTheDocument();
  });

  it("describes an unknown size and a file without a type", async () => {
    replay([
      { event: "downloading", key: "x", bytes: null },
      { event: "extracting", key: "x", bytes: 1024, type: null },
    ]);
    render(<DocumentsCard />);
    await run();
    expect(await screen.findByText("Downloading x (size unknown)")).toBeInTheDocument();
    expect(screen.getByText("Extracting text from file (1.0 KB)")).toBeInTheDocument();
  });
});
