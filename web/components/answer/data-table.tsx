import type { ReactNode } from "react";
import { Table, TableBody, TableCell, TableFooter, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

/** card: how the cell looks when the row is a card: the name of the card, its large amount, or a line with its label. */
export type Column<Row> = { head: string; cell: (row: Row) => ReactNode; wide?: boolean; card?: "name" | "amount" };
type Props<Row> = { over: string; title: string; columns: Column<Row>[]; rows: Row[]; total?: [label: string, value: string]; middle?: boolean };

const CARD = {
  name: "@max-2xl:order-first @max-2xl:font-medium",
  amount: "@max-2xl:order-first @max-2xl:text-2xl @max-2xl:font-bold",
  line: "@max-2xl:grid @max-2xl:grid-cols-[6.5rem_1fr] @max-2xl:gap-3 @max-2xl:before:text-muted-foreground @max-2xl:before:content-[attr(data-label)]",
};

/** The one table of the site. A column that is empty in every row is left out. middle: the cells of a row stand on one line with a logo. In a narrow answer (@max-2xl), as on a
    phone, each row is a card with every value of the row. The roles keep it a table for screen readers. */
export function DataTable<Row>({ over, title, columns, rows, total, middle = false }: Props<Row>) {
  const shown = columns.filter((column) => rows.some((row) => column.cell(row)));
  return (
    <section className="flex min-w-0 flex-col gap-2">
      <h2 className="font-heading">
        <span className="block text-sm text-muted-foreground">{over}</span>
        <span className="block text-lg leading-snug font-semibold first-letter:uppercase">{title}</span>
      </h2>
      <Table role="table" aria-label={`${over}: ${title}`} className="tabular-nums @max-2xl:block">
        <TableHeader role="rowgroup" className="@max-2xl:sr-only">
          <TableRow role="row">
            {shown.map((column) => (
              <TableHead role="columnheader" key={column.head} className="text-muted-foreground">
                {column.head}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody role="rowgroup" className="@max-2xl:flex @max-2xl:flex-col @max-2xl:gap-2 @max-2xl:[&_tr:last-child]:border">
          {rows.map((row, n) => (
            <TableRow
              role="row"
              key={n}
              className="@max-2xl:flex @max-2xl:flex-col @max-2xl:gap-1 @max-2xl:rounded-xl @max-2xl:border @max-2xl:p-3"
            >
              {shown.map((column) => {
                const value = column.cell(row);
                return (
                  <TableCell
                    role="cell"
                    key={column.head}
                    data-label={column.head}
                    className={cn(
                      "break-words whitespace-normal @max-2xl:p-0",
                      middle ? "align-middle" : "align-top",
                      column.wide && "@2xl:min-w-56",
                      CARD[column.card ?? "line"],
                      !value && "@max-2xl:hidden",
                    )}
                  >
                    {column.card ? value : <span>{value}</span>}
                  </TableCell>
                );
              })}
            </TableRow>
          ))}
        </TableBody>
        {total && (
          <TableFooter role="rowgroup" className="bg-transparent @max-2xl:mt-2 @max-2xl:block">
            <TableRow role="row" className="@max-2xl:block">
              <TableCell role="cell" colSpan={shown.length} className="border-l-4 border-highlight py-3 whitespace-normal @max-2xl:block">
                {total[0]}: <strong className="text-lg">{total[1]}</strong>
              </TableCell>
            </TableRow>
          </TableFooter>
        )}
      </Table>
    </section>
  );
}
