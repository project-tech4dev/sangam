"use client";

import { useEffect, useRef, useState } from "react";
import { useInterrupt } from "@copilotkit/react-core/v2";
import type { RegistryIndex } from "../lib/citations";

export const MAX_TEXT = 500;

const KINDS: Record<string, string> = {
  org_profile: "About your organisation",
  funder_status: "Where a funder stands with you",
  preference: "How you like your answers",
};

type Proposal = { kind: string; text: string; org_id: number | null };

/** What each paused remember call proposes, in order; null when the interrupt is not only remember calls. */
export function proposedMemories(value: unknown): Proposal[] | null {
  let v = value;
  if (typeof v === "string") {
    try {
      v = JSON.parse(v);
    } catch {
      return null;
    }
  }
  const actions = (v as { action_requests?: { name?: string; args?: Record<string, unknown> }[] } | null)?.action_requests;
  if (!Array.isArray(actions) || actions.length === 0 || !actions.every((a) => a?.name === "remember" && a.args)) return null;
  return actions.map(({ args }) => ({
    kind: typeof args?.kind === "string" ? args.kind : "",
    text: typeof args?.text === "string" ? args.text : "",
    org_id: typeof args?.org_id === "number" ? args.org_id : null,
  }));
}

/** The person's answer: Save as proposed, Save what they edited, or No. */
export function memoryDecision(p: Proposal, text: string | null) {
  if (text === null) return { type: "reject" as const };
  const edited = text.trim();
  return edited === p.text
    ? { type: "approve" as const }
    : { type: "edit" as const, edited_action: { name: "remember", args: { ...p, text: edited } } };
}

type Props = { p: Proposal; index: RegistryIndex | null; onDecide: (text: string | null) => void; onPaused: (open: boolean) => void };

function Card({ p, index, onDecide, onPaused }: Props) {
  const [text, setText] = useState(p.text);
  // A question sent while the run waits here is dropped by the server, so the chat holds it until this closes.
  useEffect(() => {
    onPaused(true);
    return () => onPaused(false);
  }, [onPaused]);
  const [sent, setSent] = useState(false);
  const decide = (value: string | null) => {
    setSent(true);
    onDecide(value);
  };
  const org = p.org_id === null ? null : (index?.orgs.get(p.org_id)?.name ?? "your organisation");
  const who = org
    ? `Everyone in ${org} will see this; its stewards and admins can change it.`
    : "Only you will see this.";
  const usable = text.trim().length > 0 && text.length <= MAX_TEXT;
  return (
    <section className="import-pick" aria-label="Save this to what Ask remembers">
      <div className="import-head">
        <span className="card-kicker">Sangam needs your answer</span>
        <strong className="import-pick-title">Remember this for next time?</strong>
        <span className="import-pick-text">
          {KINDS[p.kind] ?? "A note"} · {who} You can change or delete it in Settings.
        </span>
      </div>
      <textarea
        className="input composer-input"
        aria-label="What Ask will remember"
        value={text}
        maxLength={MAX_TEXT}
        rows={3}
        disabled={sent}
        onChange={(e) => setText(e.target.value)}
      />
      <div className="import-pick-actions">
        <button type="button" className="btn btn-primary" onClick={() => decide(text)} disabled={sent || !usable}>
          Save
        </button>
        <button type="button" className="btn btn-secondary" onClick={() => decide(null)} disabled={sent}>
          No, don&apos;t save
        </button>
      </div>
    </section>
  );
}

type Decision = ReturnType<typeof memoryDecision>;

/** One card per paused remember call; the run resumes once every one has an answer, in order. */
function Cards({ proposals, index, onPaused, resolve }: {
  proposals: Proposal[];
  index: RegistryIndex | null;
  onPaused: (open: boolean) => void;
  resolve: (value: unknown) => void;
}) {
  const answers = useRef<Decision[]>([]);
  const decide = (i: number, text: string | null) => {
    answers.current[i] = memoryDecision(proposals[i], text);
    if (proposals.every((_, j) => answers.current[j])) resolve({ decisions: answers.current });
  };
  return (
    <>
      {proposals.map((p, i) => (
        <Card key={i} p={p} index={index} onPaused={onPaused} onDecide={(text) => decide(i, text)} />
      ))}
    </>
  );
}

/** Shows a card for each remember call Ask's run is paused on. */
export function RememberCard({ agentId, index, onPaused }: {
  agentId: string;
  index: RegistryIndex | null;
  onPaused: (open: boolean) => void;
}) {
  return useInterrupt({
    agentId,
    renderInChat: false,
    enabled: (event) => proposedMemories(event.value) !== null,
    render: ({ event, resolve }) => {
      const proposals = proposedMemories(event.value);
      return proposals ? (
        <Cards key={JSON.stringify(event.value)} proposals={proposals} index={index} onPaused={onPaused} resolve={resolve} />
      ) : (
        <></>
      );
    },
  });
}
