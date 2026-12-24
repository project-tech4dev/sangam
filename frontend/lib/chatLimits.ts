/** Mirrors the backend's `max_message_chars` for Ask and Scout; their composers show the limit instead of sending a 413. */
export const MAX_MESSAGE_CHARS = 8000;

export function overLimitHint(length: number): string | null {
  return length > MAX_MESSAGE_CHARS
    ? `Too long to send: ${length.toLocaleString("en-US")} of ${MAX_MESSAGE_CHARS.toLocaleString("en-US")} characters. Shorten it to send.`
    : null;
}

/** Shown when the backend refuses a turn: one already running for this chat agent, or Sangam at its global cap. */
export const TURN_REFUSED_HINT = "Sangam could not take that just now: you have a turn running, or it is busy. Try again in a few seconds.";
