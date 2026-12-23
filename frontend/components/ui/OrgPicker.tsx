"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import { Popover } from "radix-ui";
import { Check, Search } from "lucide-react";
import { menuRow, menuSurface } from "./dropdown-menu";

export type OrgOption = { id: number; name: string; slug?: string };
/** Finds organisations by name; `more` says the answer was cut off. */
export type OrgSearch = (q: string) => Promise<{ orgs: OrgOption[]; more: boolean } | { error: string }>;

/** How many organisations a picker lists before anything is typed. */
export const ORG_LIST_LIMIT = 10;
const SEARCH_DELAY_MS = 300;
// Outside .sangam-ui (the Ask screens) the browser's own button and input styles still apply.
const BARE = "m-0 border-0 bg-transparent p-0 [font:inherit]";
const BOX =
  "h-9 w-full max-w-80 rounded-full border border-neutral-300 bg-white px-4 text-sm hover:border-neutral-400 focus-within:border-(--color-accent-2-600)";

export function OrgPicker({
  orgs,
  value,
  onPick,
  label = "Organisation",
  search,
  boxClass = BOX,
}: {
  orgs: OrgOption[];
  value: OrgOption | null;
  onPick: (org: OrgOption) => void;
  label?: string;
  /** Searches every organisation; without it, typing only filters `orgs`. */
  search?: OrgSearch;
  /** The closed box's look, so a screen can keep its own field style. */
  boxClass?: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<{ q: string; orgs: OrgOption[] | null; more: boolean } | null>(null);
  const [active, setActive] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const closedBox = useRef<HTMLButtonElement>(null);
  const refocus = useRef(false);
  const pointer = useRef<{ x: number; y: number } | null>(null);
  const rows = useRef<(HTMLLIElement | null)[]>([]);
  const id = useId();
  const searchAll = !!search;

  useEffect(() => {
    const q = query.trim();
    if (!q || !search) return;
    let live = true;
    const timer = setTimeout(async () => {
      const answer = await search(q);
      if (live) setResult({ q, orgs: "error" in answer ? null : answer.orgs, more: "error" in answer ? false : answer.more });
    }, SEARCH_DELAY_MS);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [query, search]);

  // The closed box mounts only once the search is gone, so focus returns to it here.
  useEffect(() => {
    if (open || !refocus.current) return;
    refocus.current = false;
    closedBox.current?.focus();
  }, [open]);

  const q = query.trim();
  const settled = q === "" || !searchAll || result?.q === q;
  const listed =
    q === "" ? orgs
    : !searchAll ? orgs.filter((o) => o.name.toLowerCase().includes(q.toLowerCase()))
    : settled ? (result?.orgs ?? [])
    : [];
  const current = Math.min(active, listed.length - 1);
  let note: string | null = null;
  if (!settled) note = "Searching…";
  else if (q !== "" && searchAll && result?.orgs === null) note = "Could not search organisations. Try again.";
  else if (listed.length === 0) note = q ? "No organisation matches" : "No organisations yet";

  const more = searchAll && (q === "" ? orgs.length >= ORG_LIST_LIMIT : settled && !!result?.more);
  const moreNote = q === "" ? `Showing the first ${listed.length}. Type to search every organisation.` : `Showing the first ${listed.length} matches. Type more to narrow them.`;

  function show() {
    setQuery("");
    setActive(0);
    pointer.current = null;
    setOpen(true);
  }

  function choose(org: OrgOption) {
    refocus.current = true;
    setOpen(false);
    if (org.id !== value?.id) onPick(org);
  }

  function move(to: number) {
    setActive(to);
    rows.current[to]?.scrollIntoView?.({ block: "nearest" });
  }

  // Scrolling slides rows under a still mouse; only a real move may change the active row.
  function onMouseMove(e: MouseEvent, i: number) {
    const last = pointer.current;
    pointer.current = { x: e.clientX, y: e.clientY };
    if (last && (last.x !== e.clientX || last.y !== e.clientY)) setActive(i);
  }

  function onKeyDown(e: KeyboardEvent) {
    if (listed.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      move(Math.min(current + 1, listed.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      move(Math.max(current - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      choose(listed[current]);
    }
  }

  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Anchor asChild>
        <div
          ref={box}
          className={`flex items-center gap-2 ${boxClass}`}
        >
          {open ? (
            <input
              ref={field}
              autoFocus
              type="text"
              role="combobox"
              aria-label="Search organisations"
              aria-expanded
              aria-controls={`${id}-list`}
              aria-activedescendant={current >= 0 && !note ? `${id}-${listed[current].id}` : undefined}
              placeholder="Search organisations…"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setActive(0);
              }}
              onKeyDown={onKeyDown}
              className={`${BARE} min-w-0 flex-1 text-inherit outline-none placeholder:text-neutral-600`}
            />
          ) : (
            <button
              ref={closedBox}
              type="button"
              role="combobox"
              aria-label={label}
              aria-expanded={false}
              aria-controls={`${id}-list`}
              onClick={show}
              className={`${BARE} min-w-0 flex-1 cursor-pointer truncate text-left outline-none ${value ? "text-inherit" : "text-neutral-600"}`}
            >
              {value?.name ?? "Choose an organisation"}
            </button>
          )}
          <button
            type="button"
            tabIndex={-1}
            aria-label="Search"
            onClick={() => (open ? field.current?.focus() : show())}
            className={`${BARE} flex cursor-pointer items-center text-inherit`}
          >
            <Search className="icon icon-sm" />
          </button>
        </div>
      </Popover.Anchor>
      <Popover.Content
        align="start"
        sideOffset={6}
        onOpenAutoFocus={(e) => e.preventDefault()}
        onCloseAutoFocus={(e) => e.preventDefault()}
        onEscapeKeyDown={() => {
          refocus.current = true;
        }}
        onInteractOutside={(e) => {
          if (box.current?.contains(e.target as Node)) e.preventDefault();
        }}
        className={`${menuSurface} w-(--radix-popover-trigger-width)`}
      >
        {note ? (
          <p className="m-0 px-2.5 py-2 text-sm text-neutral-600">{note}</p>
        ) : (
          <>
            <ul id={`${id}-list`} role="listbox" aria-label="Organisations" className="m-0 max-h-72 list-none overflow-y-auto p-0">
              {listed.map((o, i) => (
                <li
                  key={o.id}
                  id={`${id}-${o.id}`}
                  ref={(el) => {
                    rows.current[i] = el;
                  }}
                  role="option"
                  aria-selected={o.id === value?.id}
                  onMouseMove={(e) => onMouseMove(e, i)}
                  onClick={() => choose(o)}
                  className={`${menuRow} flex items-center gap-2 ${
                    i === current ? "bg-(--color-neutral-100)" : ""
                  }`}
                >
                  <Check className={`icon icon-sm ${o.id === value?.id ? "" : "invisible"}`} />
                  <span className="truncate">{o.name}</span>
                </li>
              ))}
            </ul>
            {more && <p className="m-0 px-2.5 pt-2 text-xs text-neutral-600">{moreNote}</p>}
          </>
        )}
      </Popover.Content>
    </Popover.Root>
  );
}
