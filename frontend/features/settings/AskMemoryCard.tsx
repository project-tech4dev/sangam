"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { memoryRequest, type AskMemory } from "./ask-memory-api";

const KINDS: Record<AskMemory["kind"], string> = {
  org_profile: "About the organisation",
  funder_status: "A funder's status",
  preference: "How you like answers",
};

function Row({ m, onSaved, onDeleted }: { m: AskMemory; onSaved: (m: AskMemory) => void; onDeleted: () => void }) {
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function send(method: "PATCH" | "DELETE") {
    setBusy(true);
    setError(null);
    const result = await memoryRequest(m.id, method, method === "PATCH" ? (draft ?? "") : undefined);
    setBusy(false);
    if ("error" in result) return setError(result.error);
    if (result.row) onSaved(result.row);
    else onDeleted();
    setDraft(null);
  }

  return (
    <li className="flex flex-col gap-2 border-t border-neutral-200 pt-3 first:border-t-0 first:pt-0">
      <span className="text-xs text-neutral-600">
        {KINDS[m.kind]} · {m.org_name ?? "Only you"} · saved {new Date(m.saved_at).toLocaleDateString("en-IN")}
      </span>
      {draft === null ? (
        <p className="text-sm">{m.text}</p>
      ) : (
        <textarea
          className="input composer-input"
          aria-label="Edit this memory"
          value={draft}
          maxLength={500}
          rows={3}
          onChange={(e) => setDraft(e.target.value)}
        />
      )}
      {m.can_change && (
        <div className="flex flex-wrap gap-2">
          {draft === null ? (
            <>
              <Button size="sm" variant="secondary" onClick={() => setDraft(m.text)} disabled={busy}>
                Edit
              </Button>
              <Button size="sm" variant="ghost" className="text-terracotta-750" onClick={() => void send("DELETE")} disabled={busy}>
                Delete
              </Button>
            </>
          ) : (
            <>
              <Button size="sm" onClick={() => void send("PATCH")} disabled={busy || !draft.trim()}>
                Save
              </Button>
              <Button size="sm" variant="secondary" onClick={() => setDraft(null)} disabled={busy}>
                Cancel
              </Button>
            </>
          )}
        </div>
      )}
      {error && <p className="text-sm text-terracotta-750">{error}</p>}
    </li>
  );
}

/** What Ask remembers about the person and their organisations, each line saved only after they clicked Save. */
export function AskMemoryCard({ initial }: { initial: AskMemory[] }) {
  const [rows, setRows] = useState(initial);
  return (
    <section className="flex flex-col gap-4 rounded-lg border border-neutral-300 bg-white p-5">
      <div>
        <h2 className="text-lg font-semibold">What Ask remembers</h2>
        <p className="text-sm text-neutral-600">
          Ask reads these at the start of each question in a private chat. Deleting one stops Ask using it from your
          next question; answers it already gave keep what they said.
        </p>
      </div>
      {rows.length === 0 ? (
        <p className="text-sm text-neutral-600">Nothing yet. When Ask offers to remember something, it asks first.</p>
      ) : (
        <ul className="flex flex-col gap-3">
          {rows.map((m) => (
            <Row
              key={m.id}
              m={m}
              onSaved={(saved) => setRows((all) => all.map((r) => (r.id === saved.id ? saved : r)))}
              onDeleted={() => setRows((all) => all.filter((r) => r.id !== m.id))}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
