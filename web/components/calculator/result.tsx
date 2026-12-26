import { BankMark } from "@/components/bank-mark";
import { DataTable, type Column } from "@/components/answer/data-table";
import { text } from "@/lib/text";
import type { Calculation, Language, YearlyLine } from "@/lib/types";
import { amountOf } from "./amount";
import { costName } from "./cost-name";
import { useArrive } from "./use-arrive";

/** The total on the receipt of the site, then each counted cost, then the costs that are not in the total. */
export function CalculationResult({ result, counted, language }: { result: Calculation; counted: string | null; language: Language }) {
  const top = useArrive<HTMLElement>(result);

  const columns: Column<YearlyLine>[] = [
    { head: text("cost", language), cell: (line) => costName(line, language), card: "name", wide: true },
    {
      head: text("inAYear", language),
      cell: (line) => <strong className="whitespace-nowrap">{amountOf(line, language)}</strong>,
      card: "amount",
    },
    { head: text("working", language), cell: (line) => line.how },
    { head: text("tax", language), cell: (line) => line.tax && <span className="inline-block min-w-20">{line.tax}</span> },
    {
      head: text("condition", language),
      cell: (line) =>
        (line.condition || line.notes.length > 0) && (
          <span className="flex flex-col gap-1">
            {line.condition && <span lang="en">{line.condition}</span>}
            {line.notes.map((note) => <span key={note} className="text-muted-foreground">{note}</span>)}
          </span>
        ),
      wide: true,
    },
    { head: text("page", language), cell: (line) => line.pages.join(", ") },
  ];

  return (
    <div className="flex flex-col gap-8">
      <section
        ref={top}
        tabIndex={-1}
        aria-label={text("result", language)}
        className="torn arrive scroll-mt-40 sm:scroll-mt-36 rounded-t-2xl bg-receipt px-6 pt-6 pb-12 text-receipt-foreground outline-none"
      >
        <h2 className="flex items-center justify-between gap-3 font-heading font-semibold">
          <span className="flex items-center gap-3">
            <BankMark bank={result.account.bank} />
            {result.account.name}
          </span>
          <span aria-hidden className="size-3.5 shrink-0 rounded-full bg-highlight" />
        </h2>
        <p className="mt-4 border-t-4 border-receipt-line pt-3 text-2xl font-semibold text-balance sm:text-3xl">{result.label}</p>
        {result.may_add && <p className="mt-2">{result.may_add.text}</p>}
        {counted && <p className="mt-2 text-sm">{counted}</p>}
      </section>

      {result.lines.length > 0 && (
        <div className="panel arrive @container p-4 sm:p-6">
          <DataTable over={result.account.name} title={text("counted", language)} columns={columns} rows={result.lines} />
        </div>
      )}

      {result.unknown.length > 0 && (
        <section aria-labelledby="not-counted" className="flex flex-col gap-3 rounded-xl bg-muted p-4 sm:p-6">
          <h2 id="not-counted" className="font-heading text-lg font-semibold">{text("notCounted", language)}</h2>
          <p className="text-sm text-muted-foreground">{text("notCountedMore", language)}</p>
          <ul className="flex flex-col gap-3">
            {result.unknown.map((cost) => (
              <li key={cost.id} className="border-t border-input pt-3">
                <strong className="block font-semibold">{costName(cost, language)}</strong>
                {cost.why}
                {cost.pages.length > 0 && <span className="block text-sm text-muted-foreground">{text("page", language)} {cost.pages.join(", ")}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}

      {result.notes.length > 0 && (
        <div className="flex max-w-prose flex-col gap-1 text-sm text-muted-foreground">
          {result.notes.map((note) => <p key={note}>{note}</p>)}
        </div>
      )}
    </div>
  );
}
