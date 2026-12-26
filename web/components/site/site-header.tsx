"use client";

import Link from "next/link";
import { useLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import { cn } from "@/lib/utils";
import { LanguageSwitch } from "./language-switch";
import { Logo } from "./logo";
import { NoticeBar } from "./notice-bar";
import { ThemeSwitch } from "./theme-switch";

const PAGES = [
  { path: "/", name: "home" },
  { path: "/chat", name: "chat" },
  { path: "/calculator", name: "calculator" },
  { path: "/about", name: "about" },
] as const;

export function SiteHeader({ path }: { path: string }) {
  const language = useLanguage();
  return (
    <header className="sticky top-0 z-10 bg-background">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-2 px-3 pt-2 sm:h-14 sm:flex-nowrap sm:gap-6 sm:px-6 sm:pt-0">
        <Link href="/" className="shrink-0 rounded-md outline-offset-4 max-sm:mr-auto">
          <Logo />
        </Link>
        {/* On a phone the four pages have a line of their own */}
        <nav aria-label={text("pages", language)} className="flex max-sm:order-last max-sm:-mx-2 max-sm:w-full sm:flex-1 sm:gap-2">
          {PAGES.map((page) => {
            const here = path === page.path || (page.path !== "/" && path.startsWith(`${page.path}/`));
            return (
              <Link
                key={page.path}
                href={page.path}
                aria-current={path === page.path ? "page" : here || undefined}
                className={cn(
                  "relative flex h-10 items-center rounded-md px-2 text-sm font-medium text-muted-foreground hover:text-foreground",
                  // The orange dot of the logo marks the page that is open
                  here && "text-foreground after:absolute after:bottom-0.5 after:left-1/2 after:size-1.5 after:-translate-x-1/2 after:rounded-full after:bg-highlight",
                )}
              >
                {text(page.name, language)}
              </Link>
            );
          })}
        </nav>
        <LanguageSwitch />
        <ThemeSwitch />
      </div>
      <NoticeBar />
    </header>
  );
}
