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
    <aside className="self-start rounded-lg border bg-muted lg:order-last">
      <button
        type="button"
        aria-expanded={open}
        aria-controls="how-to"
        onClick={() => setOpen(!open)}
        className="flex min-h-12 w-full items-center justify-between gap-3 rounded-lg px-4 text-left font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50 lg:hidden"
      >
        {text("howToBox", language)}
        <ChevronDown aria-hidden className={cn("size-5 shrink-0 text-muted-foreground", open && "rotate-180")} />
      </button>
      <div id="how-to" className={cn("flex flex-col gap-6 p-4 max-lg:pt-1 lg:p-5", !open && "max-lg:hidden")}>
        <section className="flex flex-col gap-2">
          <h2 className="font-heading font-semibold">{text("howTo", language)}</h2>
          <ol className="flex list-decimal flex-col gap-1.5 pl-5 text-sm marker:text-muted-foreground">
            {(["step1", "step2", "step3", "step4"] as const).map((step) => <li key={step}>{text(step, language)}</li>)}
          </ol>
        </section>
        <section className="flex flex-col gap-2">
          <h2 className="font-heading font-semibold">{text("disclaimer", language)}</h2>
          <p className="text-sm">{text("disclaimerText", language)}</p>
        </section>
      </div>
    </aside>
  );
}
