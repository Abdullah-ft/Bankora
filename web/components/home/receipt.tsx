"use client";

import { useLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";

const LINES = [
  ["fees", "feesMore"],
  ["abroad", "abroadMore"],
  ["rules", "rulesMore"],
] as const;

/** What the site can answer, as a receipt with the torn edge of the logo. */
export function Receipt() {
  const language = useLanguage();
  return (
    <section className="torn rounded-t-2xl bg-receipt px-6 pt-6 pb-12 text-receipt-foreground">
      <h2 className="flex items-center justify-between font-heading text-lg font-semibold">
        {text("receipt", language)}
        <span aria-hidden className="size-3.5 shrink-0 rounded-full bg-highlight" />
      </h2>
      <dl className="mt-4 flex flex-col gap-4">
        {LINES.map(([name, more]) => (
          <div key={name} className="border-t-4 border-receipt-line pt-3">
            <dt className="font-semibold">{text(name, language)}</dt>
            <dd className="text-sm">{text(more, language)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
