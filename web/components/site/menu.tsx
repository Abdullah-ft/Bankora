"use client";

import Link from "next/link";
import { PAGES } from "@/lib/pages";
import { useLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";

/** The menu at the top, from the size of a tablet. The tab of the open page grows out of the bar below it. */
export function TopMenu({ path }: { path: string }) {
  const language = useLanguage();
  return (
    <nav aria-label={text("pages", language)} className="hidden self-end md:flex">
      {PAGES.map(({ path: to, name, icon: Icon }) => (
        <Link
          key={to}
          href={to}
          aria-current={path === to ? "page" : undefined}
          className="focus-line group relative flex h-14 flex-col items-center justify-center gap-0.5 rounded-t-md px-3 text-xs font-medium text-muted-foreground transition-colors before:absolute before:inset-x-0 before:top-0 before:h-[3px] before:origin-left before:scale-x-0 before:rounded-t-md before:bg-primary before:transition-transform before:duration-300 hover:text-foreground hover:before:scale-x-100 aria-[current]:bg-notice aria-[current]:text-notice-foreground aria-[current]:before:scale-x-100 lg:h-13 lg:flex-row lg:gap-2 lg:px-3 lg:text-base xl:gap-2.5 xl:px-4"
        >
          <Icon aria-hidden strokeWidth={1.75} className="size-5 text-primary transition-transform group-hover:-translate-y-0.5" />
          {text(name, language)}
        </Link>
      ))}
    </nav>
  );
}

/** The same menu on a phone: at the bottom, where the thumb is */
export function BottomMenu({ path }: { path: string }) {
  const language = useLanguage();
  return (
    <nav
      aria-label={text("pages", language)}
      style={{ viewTransitionName: "site-menu" }}
      className="sticky bottom-0 z-20 grid grid-cols-5 border-t bg-background pb-[env(safe-area-inset-bottom)] shadow-[0_-6px_16px_-10px_rgb(12_18_32/0.35)] md:hidden"
    >
      {PAGES.map(({ path: to, name, icon: Icon }) => (
        <Link
          key={to}
          href={to}
          aria-current={path === to ? "page" : undefined}
          className="focus-line relative flex h-15 min-w-0 flex-col items-center justify-center gap-1 text-[0.6875rem] font-medium text-muted-foreground transition-colors before:absolute before:inset-x-3 before:top-0 before:h-[3px] before:scale-x-0 before:bg-primary before:transition-transform before:duration-300 aria-[current]:text-foreground aria-[current]:before:scale-x-100"
        >
          <Icon aria-hidden strokeWidth={path === to ? 2 : 1.6} className={path === to ? "size-[1.375rem] text-primary" : "size-[1.375rem]"} />
          {text(name, language)}
        </Link>
      ))}
    </nav>
  );
}
