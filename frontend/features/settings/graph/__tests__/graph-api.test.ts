import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BUCKETS, graphRequest, graphStream, groupBody, type DocumentEvent } from "@/features/settings/graph/graph-api";

vi.mock("@/lib/api/auth-headers", () => ({ authHeaders: async () => ({ Authorization: "Bearer t" }) }));

const fetchMock = vi.fn();
beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockReset();
});

// A streaming response whose body arrives in the given pieces, so a line can be split across reads.
const streamOf = (...pieces: string[]) =>
  new Response(
    new ReadableStream({
      start(controller) {
        for (const piece of pieces) controller.enqueue(new TextEncoder().encode(piece));
        controller.close();
      },
    }),
    { status: 200 },
  );

describe("graph-api constants", () => {
  it("offers only the source-archive bucket", () => {
    expect([...BUCKETS]).toEqual(["source-archive"]);
  });

  it("sends a group only when one is typed", () => {
    expect(groupBody("")).toEqual({});
    expect(groupBody("sangam")).toEqual({ group_id: "sangam" });
  });
});

describe("graphRequest", () => {
  it("posts JSON with the auth header and returns the payload", async () => {
    fetchMock.mockResolvedValue({ ok: true, json: async () => ({ nodes: 3 }) });
    expect(await graphRequest("POST", "/catalog", { group_id: "g" })).toEqual({ data: { nodes: 3 } });
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8010/api/graph/catalog", {
      method: "POST",
      headers: { Authorization: "Bearer t", "Content-Type": "application/json" },
      body: '{"group_id":"g"}',
    });
  });

  it("sends no body for a GET or DELETE", async () => {
    fetchMock.mockResolvedValue({ ok: true, json: async () => [] });
    await graphRequest("GET", "/groups");
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: "GET", body: undefined });
    await graphRequest("DELETE", "?group_id=a%20b");
    expect(fetchMock.mock.calls[1][0]).toBe("http://localhost:8010/api/graph?group_id=a%20b");
    expect(fetchMock.mock.calls[1][1]).toMatchObject({ method: "DELETE", body: undefined });
  });

  it("passes the server's message on, or a generic one with the status", async () => {
    fetchMock.mockResolvedValueOnce({ ok: false, status: 403, json: async () => ({ detail: "Staff only." }) });
    expect(await graphRequest("GET", "/groups")).toEqual({ error: "Staff only." });
    fetchMock.mockResolvedValueOnce({ ok: false, status: 422, json: async () => ({ detail: [{ msg: "x" }] }) });
    expect(await graphRequest("GET", "/groups")).toEqual({ error: "Request failed (422)." });
  });

  it("says Sangam is unreachable when the request throws", async () => {
    fetchMock.mockRejectedValue(new TypeError("network"));
    expect(await graphRequest("GET", "/groups")).toEqual({ error: "Could not reach Sangam. Try again." });
  });
});

describe("graphStream", () => {
  it("reads newline-delimited events, even when a line is split across chunks", async () => {
    const events: DocumentEvent[] = [];
    fetchMock.mockResolvedValue(
      streamOf('{"event":"listing","bucket":"source-archive","prefix":""}\n{"event":"fi', 'le_start","key":"a.pdf","number":1,"total":1}\n\n', '{"event":"done"}'),
    );
    const failure = await graphStream("/documents/stream", { bucket: "source-archive" }, (e) => events.push(e));
    expect(failure).toBeNull();
    expect(events.map((e) => e.event)).toEqual(["listing", "file_start"]);
    expect(events[1]).toEqual({ event: "file_start", key: "a.pdf", number: 1, total: 1 });
  });

  it("posts the body and signal to the stream endpoint", async () => {
    fetchMock.mockResolvedValue(streamOf(""));
    const signal = new AbortController().signal;
    await graphStream("/documents/stream", { limit: 2 }, () => {}, signal);
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8010/api/graph/documents/stream", {
      method: "POST",
      headers: { Authorization: "Bearer t", "Content-Type": "application/json" },
      body: '{"limit":2}',
      signal,
    });
  });

  it("returns the server's message for a failed response, or a generic one", async () => {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Bucket not allowed." }), { status: 400 }));
    expect(await graphStream("/documents/stream", {}, () => {})).toBe("Bucket not allowed.");
    fetchMock.mockResolvedValueOnce(new Response("not json", { status: 502 }));
    expect(await graphStream("/documents/stream", {}, () => {})).toBe("Request failed (502).");
  });

  it("reports a dropped connection, but stays quiet when the caller aborted", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("reset"));
    expect(await graphStream("/documents/stream", {}, () => {})).toMatch(/connection to Sangam dropped/);
    const controller = new AbortController();
    controller.abort();
    fetchMock.mockRejectedValueOnce(new DOMException("aborted", "AbortError"));
    expect(await graphStream("/documents/stream", {}, () => {}, controller.signal)).toBeNull();
  });

  it("reports a dropped connection when a line is not JSON", async () => {
    fetchMock.mockResolvedValue(streamOf("garbage\n"));
    expect(await graphStream("/documents/stream", {}, () => {})).toMatch(/dropped/);
  });
});
