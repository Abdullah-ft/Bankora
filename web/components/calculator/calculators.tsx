import Link from "next/link";
import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

const PAGES = [
  { path: "/calculator", name: "yearlyCost" },
  { path: "/calculator/abroad", name: "cardAbroad" },
] as const;

/** From one calculator to the other */
export function Calculators({ here, language }: { here: (typeof PAGES)[number]["path"]; language: Language }) {
  return (
    <nav aria-label={text("calculators", language)} className="flex w-fit max-w-full flex-wrap gap-1 rounded-lg border bg-muted p-1">
      {PAGES.map(({ path, name }) => (
        <Link
          key={path}
          href={path}
          aria-current={here === path ? "page" : undefined}
          className="flex min-h-10 items-center rounded-md px-3 text-sm font-medium text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current]:bg-background aria-[current]:text-foreground aria-[current]:shadow-sm"
        >
          {text(name, language)}
        </Link>
      ))}
    </nav>
  );
}
