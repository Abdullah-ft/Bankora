import { SbpMark } from "@/components/bank-mark";
import { RULES } from "@/lib/documents";
import { text } from "@/lib/text";
import type { Language, Quote } from "@/lib/types";

export function Sources({ quotes, language }: { quotes: Quote[]; language: Language }) {
  return (
    <section className="flex flex-col gap-4">
      <div className="flex items-center gap-4 border-b-2 border-foreground pb-4">
        {quotes.some((quote) => quote.document === RULES.document) && <SbpMark />}
        <h2 className="font-heading text-lg leading-snug font-bold">{text("sources", language)}</h2>
      </div>
      {quotes.map((quote, n) => (
        <figure key={n} className="border-b-2 border-dotted pb-4 last:border-b-0 last:pb-0">
          <blockquote lang="en" className="break-words text-muted-foreground">{quote.text}</blockquote>
          <figcaption className="mt-1.5 text-sm font-medium">
            {quote.document}, {text("page", language)} {quote.pdf_page}
          </figcaption>
        </figure>
      ))}
    </section>
  );
}
