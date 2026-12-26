"use client";

import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { text } from "@/lib/text";
import type { Language } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Beside the form on a desktop. On a phone and a tablet a closed box above it. */
export function HowTo({ language }: { language: Language }) {
  const [open, setOpen] = useState(false);
  return (
    <aside className="self-start lg:order-last">
      <button
        type="button"
        aria-expanded={open}
        aria-controls="how-to"
        onClick={() => setOpen(!open)}
        className="flex min-h-12 w-full items-center justify-between focus-line gap-3 border-y-2 border-dotted text-left font-medium lg:hidden"
      >
        {text("howToBox", language)}
        <ChevronDown aria-hidden className={cn("size-5 shrink-0 text-muted-foreground", open && "rotate-180")} />
      </button>
      <div id="how-to" className={cn("flex flex-col gap-8 max-lg:pt-5", !open && "max-lg:hidden")}>
        <section className="flex flex-col gap-2">
          <h2 className="font-heading text-lg leading-snug font-bold">{text("howTo", language)}</h2>
          <ol className="border-t-2 border-foreground text-muted-foreground">
            {(["step1", "step2", "step3", "step4"] as const).map((step, n) => (
              <li key={step} className="flex gap-4 border-b-2 border-dotted py-3">
                <span aria-hidden className="figure font-bold text-primary">{n + 1}</span>
                <span>{text(step, language)}</span>
              </li>
            ))}
          </ol>
        </section>
        <section className="flex flex-col gap-2">
          <h2 className="font-heading text-lg leading-snug font-bold">{text("disclaimer", language)}</h2>
          <p className="border-t-2 border-foreground pt-3 text-muted-foreground">{text("disclaimerText", language)}</p>
        </section>
      </div>
    </aside>
  );
}
