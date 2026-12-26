"use client";

import { ArrowRight } from "lucide-react";
import { EXAMPLES } from "@/lib/examples";
import { useLanguage } from "@/lib/preferences";
import { cn } from "@/lib/utils";

const GROUPS = {
  en: { name: "English", lang: "en" },
  ur: { name: "Roman Urdu", lang: "ur-Latn" },
};

type Props = { disabled?: boolean; heading?: "h2" | "h3"; className?: string; onAsk: (question: string) => void };

/** Questions to click on, in both languages. The language of the page comes first. */
export function Examples({ disabled = false, heading: Heading = "h3", className, onAsk }: Props) {
  const order = useLanguage() === "en" ? (["en", "ur"] as const) : (["ur", "en"] as const);
  return (
    <div className={cn("grid gap-x-12 gap-y-7", className)}>
      {order.map((group) => (
        <section key={group} className="flex flex-col">
          <Heading className="border-b-2 border-foreground pb-2 text-sm font-medium text-muted-foreground">{GROUPS[group].name}</Heading>
          <ul lang={GROUPS[group].lang}>
            {EXAMPLES[group].map((question) => (
              <li key={question} className="border-b-2 border-dotted">
                <button
                  type="button"
                  disabled={disabled}
                  onClick={() => onAsk(question)}
                  className="focus-line group flex min-h-12 w-full items-baseline justify-between gap-4 py-3 text-left transition-[padding,background-color] duration-200 hover:bg-accent hover:px-3 disabled:opacity-50"
                >
                  {question}
                  <ArrowRight aria-hidden className="size-4 shrink-0 translate-y-0.5 text-primary transition-transform group-hover:translate-x-1" />
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
