"use client";

import { useEffect, useRef, useState } from "react";
import { Mic, Paperclip } from "lucide-react";
import type { FreeQuestions } from "@/lib/api";
import { MAX_MESSAGE_CHARS, overLimitHint, TURN_REFUSED_HINT } from "@/lib/chatLimits";
import type { RegistryIndex } from "../lib/citations";
import { saveThread, titleFrom } from "../lib/threads";
import { useSangamChat } from "../lib/useSangamChat";
import { AnswerCard } from "./AnswerCard";
import { ComposerNotice } from "./ComposerNotice";
import { FreeQuestionsLine, FreeQuestionsSpent } from "./FreeQuestions";
import { RememberCard } from "./RememberCard";
import { TraceCard } from "./TraceCard";

const SUGGESTIONS = [
  "How well does KABIL fit Axis Bank Foundation, and why?",
  "Which organisations in the base work in Assam?",
  "What grants has KABIL received?",
  "What connects KABIL to Tata Trusts?",
];

export function ChatPane({
  threadId,
  resume,
  seed,
  onFirstSend,
  index,
  onLatestTurn,
  onAnswers,
  freeQuestions = null,
  onRunEnd,
}: {
  threadId: string;
  resume: boolean;
  seed: string | null;
  onFirstSend: () => void;
  index: RegistryIndex | null;
  onLatestTurn: (turn: ReturnType<typeof useSangamChat>["turns"][number] | null) => void;
  /** Every finished answer in the chat, so the workspace can name rows its index lacks. */
  onAnswers?: (answers: string) => void;
  /** Set only for someone outside every organisation; at the limit the box gives way to a notice. */
  freeQuestions?: FreeQuestions | null;
  onRunEnd?: () => void;
}) {
  const { turns, send, isRunning, isReady: agentReady, isLoadingHistory } = useSangamChat(threadId, resume);
  // Not ready while a past chat loads, so a question typed meanwhile is not replaced by its history.
  const isReady = agentReady && !isLoadingHistory;
  const [paused, setPaused] = useState(false);
  const [draft, setDraft] = useState(seed ?? "");
  const [refused, setRefused] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const sentTitle = useRef(resume);

  useEffect(() => {
    onLatestTurn(turns.length > 0 ? turns[turns.length - 1]! : null);
  }, [turns, onLatestTurn]);

  useEffect(() => {
    if (!isRunning && onAnswers) onAnswers(turns.map((t) => t.answer ?? "").join("\n"));
  }, [turns, isRunning, onAnswers]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns.length, isRunning]);

  async function submit(text?: string) {
    const question = (text ?? draft).trim();
    if (!question || question.length > MAX_MESSAGE_CHARS || isRunning || paused) return;
    setDraft("");
    setRefused(false);
    // A suggestion pill disappears once sent; keep the cursor in the box for the follow-up.
    inputRef.current?.focus();
    if (!sentTitle.current) {
      saveThread({ id: threadId, title: titleFrom(question), createdAt: Date.now() });
      sentTitle.current = true;
      onFirstSend();
    }
    try {
      await send(question);
    } catch {
      // A refused run: spent free questions show as the card below; a busy or doubled turn shows the hint.
      setRefused(true);
    } finally {
      onRunEnd?.();
    }
  }

  const spent = freeQuestions !== null && freeQuestions.used >= freeQuestions.limit;

  const composer = spent ? (
    <FreeQuestionsSpent limit={freeQuestions.limit} />
  ) : (
    <div className="card elev-sm composer">
      <textarea
        ref={inputRef}
        className="input composer-input"
        placeholder="Ask about an organisation, a funder, or a fit…"
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => {
          if ((e.metaKey || e.ctrlKey) && e.key === "Enter") submit();
        }}
      />
      <div className="composer-row">
        <span className="muted-2 composer-hint">{overLimitHint(draft.trim().length) ?? (refused ? TURN_REFUSED_HINT : paused ? "Answer Save or No above first" : isReady ? "⌘↵ to send" : isLoadingHistory && agentReady ? "Loading this chat…" : "Connecting to the agent…")}</span>
        <div className="composer-actions">
          {/* Stubs: attaching a file and asking by voice are not built yet. */}
          <button type="button" className="btn btn-icon composer-stub" aria-disabled="true" title="Attach a file (coming soon)" aria-label="Attach a file (coming soon)">
            <Paperclip className="icon icon-sm" aria-hidden />
          </button>
          <button type="button" className="btn btn-icon composer-stub" aria-disabled="true" title="Ask by voice (coming soon)" aria-label="Ask by voice (coming soon)">
            <Mic className="icon icon-sm" aria-hidden />
          </button>
          <button className="btn btn-primary" onClick={() => submit()} disabled={!isReady || isRunning || paused || !draft.trim() || draft.trim().length > MAX_MESSAGE_CHARS}>
            {isRunning ? "Working…" : "Ask Sangam"}
          </button>
        </div>
      </div>
      {freeQuestions && <FreeQuestionsLine {...freeQuestions} />}
      <ComposerNotice />
    </div>
  );

  // A past chat that is still loading is not a new one: no greeting or suggestions while it arrives.
  const empty = turns.length === 0 && !isLoadingHistory;

  // One tree for both states, with the remember card and question box always the next children, so React keeps
  // the same textarea when the first question is sent and the cursor stays in it.
  return (
    <div className={empty ? "chat-pane is-empty" : "chat-pane"}>
      {empty ? (
        <h2 className="chat-empty-title">What do you want to know?</h2>
      ) : (
        <div className="chat-scroll">
          <div className="chat-turns">
            {turns.map((turn) => (
              <div key={turn.id} className="chat-turn">
                <div className="chat-question">
                  <div aria-hidden className="chat-you">
                    You
                  </div>
                  <div className="chat-question-text">{turn.question}</div>
                </div>
                <TraceCard steps={turn.steps} streaming={turn.streaming && !turn.answer} />
                {turn.answer && <AnswerCard answer={turn.answer} index={index} />}
              </div>
            ))}
            <div ref={bottomRef} />
          </div>
        </div>
      )}
      {/* Always mounted once the agent is registered, so a first-question run starts with its listener. */}
      {agentReady && <RememberCard agentId={`sangam-chat-${threadId}`} index={index} onPaused={setPaused} />}
      {composer}
      {empty && !spent && (
        <div className="chat-suggestions">
          {SUGGESTIONS.map((s) => (
            <button key={s} className="pill" onClick={() => submit(s)} disabled={!isReady}>
              {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
