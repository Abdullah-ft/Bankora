import { text } from "@/lib/text";
import type { Language, Quote } from "@/lib/types";

export function Sources({ quotes, language }: { quotes: Quote[]; language: Language }) {
  return (
    <section className="flex flex-col gap-2 text-sm">
      <h2 className="font-heading font-medium">{text("sources", language)}</h2>
      {quotes.map((quote, n) => (
        <figure key={n} className="border-l-2 pl-3">
          <blockquote className="break-words text-muted-foreground">{quote.text}</blockquote>
          <figcaption>
            {quote.document}, {text("page", language)} {quote.pdf_page}
          </figcaption>
        </figure>
      ))}
    </section>
  );
}
