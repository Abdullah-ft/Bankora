"use client";

import Link from "next/link";
import { useLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import { Logo } from "./logo";

const PAGES = [
  { path: "/", name: "home" },
  { path: "/chat", name: "chat" },
  { path: "/calculator", name: "yearlyCost" },
  { path: "/calculator/abroad", name: "cardAbroad" },
  { path: "/about", name: "about" },
] as const;

/** Below every page except the chat. Dark in both themes, like the first part of the home page. */
export function SiteFooter() {
  const language = useLanguage();
  return (
    <footer className="dark mt-auto border-t bg-hero text-foreground">
      <div className="mx-auto grid max-w-6xl gap-x-16 gap-y-8 px-4 py-12 sm:px-6 md:grid-cols-[1fr_auto]">
        <div className="flex max-w-prose flex-col items-start gap-4">
          <Link href="/" className="focus-line rounded-md"><Logo /></Link>
          <p className="text-hero-soft">{text("footerAbout", language)}</p>
        </div>
        <nav aria-label={text("footerPages", language)}>
          <ul className="grid gap-x-10 max-md:grid-cols-2">
            {PAGES.map(({ path, name }) => (
              <li key={path}>
                <Link href={path} className="focus-line flex min-h-10 items-center rounded-md text-hero-soft underline-offset-4 hover:text-foreground hover:underline">
                  {text(name, language)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <div className="flex flex-col gap-1 border-t pt-6 text-sm text-hero-soft md:col-span-2">
          <p className="font-medium text-foreground">{text("footerFees", language)}</p>
          <p>{text("notAffiliated", language)}</p>
          <p>{text("logosBelong", language)}</p>
        </div>
      </div>
    </footer>
  );
}
