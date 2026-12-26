"use client";

import { ArrowRight } from "lucide-react";
import { EXAMPLES } from "@/lib/examples";
import { useLanguage } from "@/lib/preferences";

const GROUPS = {
  en: { name: "English", lang: "en" },
  ur: { name: "Roman Urdu", lang: "ur-Latn" },
};

/** Questions to click on, in both languages. The language of the page comes first. */
export function Examples({ disabled = false, heading: Heading = "h3", onAsk }: { disabled?: boolean; heading?: "h2" | "h3"; onAsk: (question: string) => void }) {
  const order = useLanguage() === "en" ? (["en", "ur"] as const) : (["ur", "en"] as const);
  return (
    <div className="grid gap-6 md:grid-cols-2 md:gap-8">
      {order.map((group) => (
        <section key={group} className="flex flex-col gap-2">
          <Heading className="text-sm font-medium text-muted-foreground">{GROUPS[group].name}</Heading>
          <ul lang={GROUPS[group].lang} className="panel overflow-hidden">
            {EXAMPLES[group].map((question) => (
              <li key={question} className="border-b last:border-b-0">
                <button
                  type="button"
                  disabled={disabled}
                  onClick={() => onAsk(question)}
                  className="flex min-h-12 w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors -outline-offset-2 hover:bg-accent hover:text-accent-foreground disabled:opacity-50"
                >
                  {question}
                  <ArrowRight aria-hidden className="size-4 shrink-0 text-primary" />
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
