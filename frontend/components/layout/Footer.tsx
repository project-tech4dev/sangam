import Link from "next/link";
import { BookOpenText } from "lucide-react";

const outside = "inline-flex items-center gap-1.5 text-sand-300 hover:text-white hover:no-underline";

export function Footer() {
  return (
    <footer className="mt-16 bg-sage-900 py-9 text-sand-200">
      <div className="mx-auto flex max-w-(--page-max) flex-wrap items-baseline justify-between gap-5 px-(--page-pad) text-sm">
        <div className="flex flex-wrap items-center gap-x-[22px] gap-y-2.5">
          <Link href="/terms" className="text-sand-300 hover:no-underline">
            Terms &amp; Privacy
          </Link>
          <a href="https://github.com/project-tech4dev/sangam" target="_blank" rel="noopener noreferrer" className={outside}>
            <span className="icon icon-sm icon-brand-github" aria-hidden="true" />
            GitHub
          </a>
          <a href="https://wiki.asksangam.org" target="_blank" rel="noopener noreferrer" className={outside}>
            <BookOpenText className="icon icon-sm" aria-hidden="true" />
            OpenWiki
          </a>
        </div>
        <div className="opacity-70">© 2026 All rights reserved.</div>
      </div>
    </footer>
  );
}
