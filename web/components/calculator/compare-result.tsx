import { BankMark } from "@/components/bank-mark";
import { Count } from "@/components/receipt/count";
import { Stamp } from "@/components/receipt/receipt";
import { text, type TextKey } from "@/lib/text";
import type { Comparison, CompareRow, Calculation, Language, YearlyLine } from "@/lib/types";
import { cn } from "@/lib/utils";
import { amountOf } from "./amount";
import { costName } from "./cost-name";
import { useArrive } from "./use-arrive";

const NAMES: Record<CompareRow["id"], TextKey> = {
  card: "rowCard", sms: "rowSms", "service charge": "rowCharge", "cheque books": "rowBooks", atm: "rowAtm", transfers: "rowTransfers",
};

function Cost({ line, language }: { line: YearlyLine; language: Language }) {
  return (
    <div className="not-first:mt-3">
      <strong className="figure block text-lg">{amountOf(line, language)}</strong>
      <span className="block text-sm">{costName(line, language)}</span>
      <span className="block text-sm text-muted-foreground">
        {line.tax && `${line.tax}. `}
        {text("page", language)} {line.pages.join(", ")}
      </span>
      <details className="text-sm text-muted-foreground">
        <summary className="inline-flex min-h-8 cursor-pointer items-center underline underline-offset-4 hover:text-foreground">{text("details", language)}</summary>
        <span className="block">{line.how}</span>
        {line.condition && <span className="block" lang="en">{line.condition}</span>}
        {line.notes.map((note) => <span key={note} className="mt-1 block">{note}</span>)}
      </details>
    </div>
  );
}

/** The costs of one row. A cost that the PDF does not make clear is named here too, so that an empty place never looks like "free". */
function Cell({ row, result, language }: { row: CompareRow; result: Calculation; language: Language }) {
  const lines = result.lines.filter((line) => row.costs.includes(line.id));
  const unknown = result.unknown.filter((cost) => row.costs.includes(cost.id));
  if (!lines.length && !unknown.length) return <span className="text-muted-foreground">{text("notUsed", language)}</span>;
  return (
    <>
      {lines.map((line) => <Cost key={line.id} line={line} language={language} />)}
      {unknown.map((cost) => (
        <p key={cost.id} className="text-sm not-first:mt-3">
          <strong className="block">{text("notCounted", language)}</strong>
          {costName(cost, language)}
        </p>
      ))}
    </>
  );
}

const Kind = ({ islamic, language }: { islamic: boolean; language: Language }) => (
  <span className="text-sm text-muted-foreground">{text(islamic ? "islamic" : "conventional", language)}</span>
);

const Lowest = ({ language }: { language: Language }) => <Stamp className="mt-3 mb-1 whitespace-normal">{text("lowestTotal", language)}</Stamp>;

/** The totals alone, to read at once */
function Summary({ result, language }: { result: Comparison; language: Language }) {
  return (
    <ul aria-label={text("summary", language)} className="border-t-2 border-foreground">
      {result.columns.map(({ result: one }) => (
        <li key={one.account.id} className="grid items-center gap-x-6 gap-y-3 border-b-2 border-dotted py-4 md:grid-cols-[8.5rem_minmax(0,1fr)_minmax(0,1.2fr)]">
          <BankMark bank={one.account.bank} />
          <span className="flex flex-col">
            <span className="font-medium">{one.account.name}</span>
            <Kind islamic={one.account.islamic} language={language} />
          </span>
          <span className="flex flex-col items-start md:items-end md:text-right">
            <strong className="text-lg leading-snug"><Count>{one.label}</Count></strong>
            {result.lowest === one.account.id && <Lowest language={language} />}
            <span className="mt-1 text-sm text-muted-foreground">{one.may_add?.text ?? text("mayAddNothing", language)}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

type Props = { result: Comparison; counted: string | null; language: Language };

/** The accounts next to each other. On a phone they stand below each other, each with all of its rows. */
export function ComparisonResult({ result, counted, language }: Props) {
  const top = useArrive<HTMLElement>(result);
  const notes = [...new Set(result.columns.flatMap((column) => column.result.notes))];
  const label = (name: string, value: React.ReactNode, className?: string) => (
    <div key={name} className={cn("border-t-2 border-dotted px-5 py-3", className)}>
      <dt className="text-sm font-medium text-muted-foreground">{name}</dt>
      <dd className="mt-1 break-words">{value}</dd>
    </div>
  );
  return (
    <section ref={top} tabIndex={-1} aria-label={text("comparison", language)} className="flex arrive scroll-mt-32 flex-col gap-6 outline-none">
      <h2 className="section-title">{text("comparison", language)}</h2>
      <Summary result={result} language={language} />
      <div className="flex flex-col gap-2">
        {result.why && <p>{text(result.why === "unknown" ? "noLowestUnknown" : "noLowestOverlap", language)}</p>}
        {counted && <p className="text-sm text-muted-foreground">{counted}</p>}
      </div>
      {/* The rows of the columns share their heights (subgrid): 1 for the name and 9 for the costs */}
      <div className={cn("paper-shadow grid gap-5 md:gap-y-0", result.columns.length === 3 ? "md:grid-cols-3" : "md:grid-cols-2")}>
        {result.columns.map(({ card, result: one }) => (
          <article key={one.account.id} className="paper min-w-0 py-4 md:row-span-10 md:grid md:grid-rows-subgrid">
            <header className="flex flex-col items-start gap-1.5 px-5 py-4">
              <BankMark bank={one.account.bank} />
              <Kind islamic={one.account.islamic} language={language} />
              <h3 className="text-lg leading-snug font-semibold">{one.account.name}</h3>
              <p className="text-sm text-muted-foreground">{card}</p>
            </header>
            <dl className="md:row-span-9 md:grid md:grid-rows-subgrid">
              {result.rows.map((row) => label(text(NAMES[row.id], language), <Cell row={row} result={one} language={language} />))}
              {label(
                text("yearTotal", language),
                <>
                  <strong className="figure block text-xl leading-snug">{one.label}</strong>
                  {result.lowest === one.account.id && <Lowest language={language} />}
                </>,
                "border-solid border-foreground",
              )}
              {label(text("mayAddUpTo", language), one.may_add?.text ?? text("nothing", language))}
              {label(
                text("notCounted", language),
                one.unknown.length ? (
                  <ul className="flex flex-col gap-2 text-sm">
                    {one.unknown.map((cost) => (
                      <li key={cost.id}>
                        <strong className="block">{costName(cost, language)}</strong>
                        {cost.why}
                        {cost.pages.length > 0 && <span className="block text-muted-foreground">{text("page", language)} {cost.pages.join(", ")}</span>}
                      </li>
                    ))}
                  </ul>
                ) : (
                  text("nothing", language)
                ),
              )}
            </dl>
          </article>
        ))}
      </div>
      <div className="flex max-w-prose flex-col gap-1 text-sm text-muted-foreground">
        {notes.map((note) => <p key={note}>{note}</p>)}
      </div>
    </section>
  );
}
