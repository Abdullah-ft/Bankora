import { BankMark } from "@/components/bank-mark";
import { Count } from "@/components/receipt/count";
import { Ledger, type Column } from "@/components/receipt/ledger";
import { Perforation, Receipt } from "@/components/receipt/receipt";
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
      cell: (line) => <strong className="whitespace-nowrap @max-3xl:text-xl">{amountOf(line, language)}</strong>,
      card: "amount",
      figure: true,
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
    <section ref={top} tabIndex={-1} aria-label={text("result", language)} className="scroll-mt-32 outline-none">
      <Receipt className="print gap-6">
        <div className="flex flex-col gap-3">
          <BankMark bank={result.account.bank} large />
          <h2 className="text-lg font-medium">{result.account.name}</h2>
          <p className="text-xl font-bold text-balance sm:text-3xl"><Count className="block">{result.label}</Count></p>
          {result.may_add && <p>{result.may_add.text}</p>}
          {counted && <p className="max-w-4xl text-sm text-muted-foreground">{counted}</p>}
        </div>

        {result.lines.length > 0 && (
          <>
            <Perforation className="-mx-4 sm:-mx-7" />
            <Ledger plain over={result.account.name} title={text("counted", language)} columns={columns} rows={result.lines} />
          </>
        )}

        {result.unknown.length > 0 && (
          <>
            <Perforation className="-mx-4 sm:-mx-7" />
            <section aria-labelledby="not-counted" className="grid gap-x-12 gap-y-4 @3xl:grid-cols-[17rem_minmax(0,1fr)]">
              <div className="flex flex-col gap-2">
                <h2 id="not-counted" className="font-heading text-lg leading-snug font-bold sm:text-xl">{text("notCounted", language)}</h2>
                <p className="text-sm text-muted-foreground">{text("notCountedMore", language)}</p>
              </div>
              <ul className="border-t-2 border-foreground">
                {result.unknown.map((cost) => (
                  <li key={cost.id} className="border-b-2 border-dotted py-3 last:border-b-0">
                    <strong className="block font-semibold">{costName(cost, language)}</strong>
                    {cost.why}
                    {cost.pages.length > 0 && <span className="block text-sm text-muted-foreground">{text("page", language)} {cost.pages.join(", ")}</span>}
                  </li>
                ))}
              </ul>
            </section>
          </>
        )}

        {result.notes.length > 0 && (
          <div className="flex max-w-prose flex-col gap-1 text-sm text-muted-foreground">
            {result.notes.map((note) => <p key={note}>{note}</p>)}
          </div>
        )}
      </Receipt>
    </section>
  );
}
