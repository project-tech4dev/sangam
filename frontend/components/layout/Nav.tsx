"use client";

import { ChevronDown, Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { SignInButton } from "@/features/auth/sign-in-button";

// One entry point per destination. Ask Sangam is public: signed out it previews,
// signed in it is the workspace. Import is staff tooling and lives in the workspace.
const LINKS = [
  { id: "registry", label: "Registry", href: "/registry" },
  { id: "ask", label: "Ask Sangam", href: "/ask" },
] as const;

// Resources is a menu of two pages, not one link.
const RESOURCES = [
  { href: "/resources/methodology", label: "How Sangam works", note: "Methodology and taxonomy" },
  { href: "/resources/articles", label: "Articles", note: "From the Tech4Dev blog" },
] as const;

const resourceOn = (pathname: string, current: NavSection, href: string) =>
  current === "resources" && (href === "/resources/articles") === pathname.startsWith("/resources/articles");

function ResourcesMenu({ current }: { current: NavSection }) {
  const pathname = usePathname() ?? "";
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === pathname;
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const outside = (e: Event) => {
      if (!ref.current?.contains(e.target as Node)) setOpenOn(null);
    };
    const esc = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpenOn(null);
      ref.current?.querySelector("button")?.focus();
    };
    document.addEventListener("mousedown", outside);
    document.addEventListener("focusin", outside);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", outside);
      document.removeEventListener("focusin", outside);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);

  return (
    <div className="nav-dd" ref={ref}>
      <button
        type="button"
        className="nav-link nav-dd-button text-sm font-semibold"
        aria-expanded={open}
        aria-controls={open ? "nav-dd-resources" : undefined}
        aria-current={current === "resources" ? "page" : undefined}
        onClick={() => setOpenOn(open ? null : pathname)}
      >
        Resources <ChevronDown className="icon" aria-hidden />
      </button>
      {open && (
        <div id="nav-dd-resources" className="nav-dd-menu">
          {RESOURCES.map((r) => (
            <Link
              key={r.href}
              href={r.href}
              className="nav-dd-item"
              aria-current={resourceOn(pathname, current, r.href) ? "page" : undefined}
              onClick={() => setOpenOn(null)}
            >
              <b>{r.label}</b>
              <small>{r.note}</small>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export type NavSection = "home" | "resources" | (typeof LINKS)[number]["id"];

export function Nav({ current }: { current: NavSection }) {
  const pathname = usePathname();
  // The phone menu is open on the page it was opened on, so following any link closes it.
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === pathname;
  const setOpen = (next: boolean) => setOpenOn(next ? pathname : null);

  return (
    <nav
      className={
        "sticky top-0 z-50 h-(--nav-h) " +
        // Sage "liquid glass": the only translucent surface in the design system.
        "bg-[color-mix(in_srgb,var(--color-accent-2-700)_34%,white_66%)] backdrop-blur-[16px] backdrop-saturate-[1.4] " +
        "shadow-[0_1px_0_color-mix(in_srgb,var(--color-accent-2-700)_20%,transparent),0_8px_24px_-12px_color-mix(in_srgb,var(--color-accent-2-900)_25%,transparent)]"
      }
    >
      <div className="nav-inner mx-auto flex h-full max-w-(--page-max) items-center gap-3 px-(--page-pad) sm:gap-5">
        <Link
          href="/"
          className="mr-auto shrink-0 font-(family-name:--font-heading) text-2xl font-bold text-(--color-text) no-underline hover:no-underline"
        >
          sangam
        </Link>
        <div className="nav-links">
          {LINKS.map((link) => (
            <Link
              key={link.id}
              href={link.href}
              className="nav-link text-sm font-semibold"
              aria-current={current === link.id ? "page" : undefined}
            >
              {link.label}
            </Link>
          ))}
          <ResourcesMenu current={current} />
        </div>
        <SignInButton />
        <button
          type="button"
          className="nav-menu-button"
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          aria-controls="nav-menu"
          onClick={() => setOpen(!open)}
        >
          {open ? <X className="icon" /> : <Menu className="icon" />}
        </button>
      </div>
      {open && (
        <div id="nav-menu" className="nav-menu">
          {LINKS.map((link) => (
            <Link
              key={link.id}
              href={link.href}
              className="nav-menu-link"
              aria-current={current === link.id ? "page" : undefined}
              onClick={() => setOpen(false)}
            >
              {link.label}
            </Link>
          ))}
          <div className="nav-menu-group">Resources</div>
          {RESOURCES.map((r) => (
            <Link
              key={r.href}
              href={r.href}
              className="nav-menu-link nav-menu-sub"
              aria-current={resourceOn(pathname ?? "", current, r.href) ? "page" : undefined}
              onClick={() => setOpen(false)}
            >
              {r.label}
            </Link>
          ))}
        </div>
      )}
    </nav>
  );
}
