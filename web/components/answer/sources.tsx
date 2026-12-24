import { text } from "@/lib/text";
import type { Language, Quote } from "@/lib/types";

export function Sources({ quotes, language }: { quotes: Quote[]; language: Language }) {
  return (
    <section className="flex flex-col gap-2 text-sm">
      <h2 className="font-heading text-base font-semibold">{text("sources", language)}</h2>
      {quotes.map((quote, n) => (
        <figure key={n} className="rounded-md bg-muted p-3">
          <blockquote lang="en" className="break-words text-muted-foreground">{quote.text}</blockquote>
          <figcaption className="mt-1.5 font-medium">
            {quote.document}, {text("page", language)} {quote.pdf_page}
          </figcaption>
        </figure>
      ))}
    </section>
  );
}
