import type { ReactNode } from "react";
import { BankMark } from "@/components/bank-mark";
import { bankCalled } from "@/lib/banks";
import { cn } from "@/lib/utils";

/** card: how the cell looks when there is no room for a table: the name of the row, its large amount, or a line with its label. figure: an amount, at the right.
    wide: a long text. */
export type Column<Row> = { head: string; cell: (row: Row) => ReactNode; card?: "name" | "amount"; figure?: boolean; wide?: boolean };
type Props<Row> = { over: string; title: string; columns: Column<Row>[]; rows: Row[]; total?: [label: string, value: ReactNode]; plain?: boolean };

const LABEL = "@max-3xl:before:font-sans @max-3xl:before:text-sm @max-3xl:before:font-normal @max-3xl:before:tracking-normal @max-3xl:before:text-muted-foreground @max-3xl:before:content-[attr(data-label)]";
const BESIDE = `${LABEL} @max-3xl:before:max-w-1/2 @max-3xl:before:shrink-0 @max-3xl:before:text-left`; // the label of an amount, which stands at the right
const CARD = {
  name: "@max-3xl:order-first @max-3xl:mb-2 @max-3xl:font-medium",
  amount: `@max-3xl:order-last @max-3xl:mt-1 @max-3xl:flex @max-3xl:items-baseline @max-3xl:justify-between @max-3xl:gap-4 @max-3xl:text-right ${BESIDE}`,
  figure: `@max-3xl:flex @max-3xl:items-baseline @max-3xl:justify-between @max-3xl:gap-4 ${BESIDE}`,
  line: `@max-3xl:grid @max-3xl:grid-cols-[6.5rem_minmax(0,1fr)] @max-3xl:gap-3 @max-3xl:before:pt-px ${LABEL}`,
};

/** The one table of the site, like the lines of a receipt. A column that is empty in every row is left out. Without room for a table, as on a phone, each row
    is a small receipt of its own with a label before every value. The roles keep it a table for screen readers. plain: "over" is not shown again. */
export function Ledger<Row>({ over, title, columns, rows, total, plain = false }: Props<Row>) {
  const shown = columns.filter((column) => rows.some((row) => column.cell(row)));
  const banks = over.split(", ").map(bankCalled).filter(Boolean); // with more than one, each has its logo in its row
  const bank = !plain && banks.length === 1 ? banks[0] : undefined;
  return (
    <section className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
        {bank && <BankMark bank={bank} />}
        <h2>
          {!plain && <span className="block text-sm text-muted-foreground">{over}</span>}
          <span className="block font-heading text-lg leading-snug font-bold text-balance first-letter:uppercase sm:text-xl">{title}</span>
        </h2>
      </div>
      <table role="table" aria-label={`${over}: ${title}`} className="w-full border-collapse @max-3xl:block">
        <thead role="rowgroup" className="@max-3xl:sr-only">
          <tr role="row" className="border-b-2 border-foreground">
            {shown.map((column) => (
              <th role="columnheader" key={column.head} className={cn("px-3 py-2 align-bottom text-sm font-medium text-muted-foreground first:pl-0 last:pr-0", column.figure ? "text-right" : "text-left")}>
                {column.head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup" className="@max-3xl:block @max-3xl:border-t-2 @max-3xl:border-foreground">
          {rows.map((row, n) => (
            <tr
              role="row"
              key={n}
              className="border-b-2 border-dotted transition-[background-color,box-shadow] last:border-b-0 hover:bg-accent hover:shadow-[-0.75rem_0_0_var(--accent),0.75rem_0_0_var(--accent)] @max-3xl:flex @max-3xl:flex-col @max-3xl:gap-1 @max-3xl:py-5"
            >
              {shown.map((column) => {
                const value = column.cell(row);
                return (
                  <td
                    role="cell"
                    key={column.head}
                    data-label={column.head}
                    className={cn(
                      "px-3 py-3 align-middle break-words first:pl-0 last:pr-0 @max-3xl:p-0",
                      column.figure && "figure text-right",
                      column.wide && "@3xl:min-w-52",
                      CARD[column.card ?? (column.figure ? "figure" : "line")],
                      !value && "@max-3xl:hidden",
                    )}
                  >
                    {column.card === "name" ? value : <span className="block min-w-0">{value}</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
        {total && (
          <tfoot role="rowgroup" className="@max-3xl:block">
            <tr role="row" className="border-t-2 border-foreground @max-3xl:block">
              <td role="cell" colSpan={shown.length} className="pt-4 @max-3xl:block">
                <span className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                  <span className="font-medium">{total[0]}:</span> <strong className="text-2xl">{total[1]}</strong>
                </span>
              </td>
            </tr>
          </tfoot>
        )}
      </table>
    </section>
  );
}
