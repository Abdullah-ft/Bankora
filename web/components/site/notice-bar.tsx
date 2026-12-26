"use client";

import { useLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";

/** Always in view on every page: a ticket with the period of the fees. "Not in force yet" shows only before 1 January 2027 (data-early, lib/restore.ts). */
export function NoticeBar() {
  const language = useLanguage();
  return (
    <div className="bg-notice text-notice-foreground">
      <p className="mx-auto flex max-w-6xl flex-wrap items-stretch text-xs sm:px-6 sm:text-sm">
        <strong className="torn-right figure flex items-center bg-notice-strong py-1.5 pr-5 pl-4 sm:py-2 font-semibold text-notice-strong-foreground">{text("valid", language)}</strong>
        <span className="flex flex-1 items-center justify-between gap-4 px-4 py-1.5 max-sm:min-w-full sm:pr-0">
          <span className="hidden font-semibold in-data-early:inline">{text("early", language)}</span>
          <span className="sm:ml-auto">{text("confirm", language)}</span>
        </span>
      </p>
    </div>
  );
}
