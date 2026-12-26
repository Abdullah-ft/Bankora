"use client";

import { CalendarDays } from "lucide-react";
import { useLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";

/** Always in view on every page. "Not in force yet" shows only before 1 January 2027 (data-early, lib/restore.ts). */
export function NoticeBar() {
  const language = useLanguage();
  return (
    <div className="bg-notice text-notice-foreground">
      <p className="mx-auto flex max-w-6xl items-center justify-center gap-2 px-3 py-1.5 text-xs sm:text-sm">
        <CalendarDays aria-hidden className="size-4 shrink-0" />
        <span className="flex flex-wrap gap-x-3">
          <strong className="font-semibold">{text("valid", language)}</strong>
          <span className="hidden in-data-early:inline">{text("early", language)}</span>
          <span>{text("confirm", language)}</span>
        </span>
      </p>
    </div>
  );
}
