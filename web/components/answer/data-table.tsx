import type { ReactNode } from "react";
import { Table, TableBody, TableCell, TableFooter, TableHead, TableHeader, TableRow } from "@/components/ui/table";

export type Column<Row> = { head: string; cell: (row: Row) => ReactNode; wide?: boolean };
type Props<Row> = { title: string; columns: Column<Row>[]; rows: Row[]; total?: [label: string, value: string] };

/** The one table of the site. A column that is empty in every row is left out. On a small screen the table scrolls sideways. */
export function DataTable<Row>({ title, columns, rows, total }: Props<Row>) {
  const shown = columns.filter((column) => rows.some((row) => column.cell(row)));
  return (
    <section className="flex min-w-0 flex-col gap-1">
      <h2 className="font-heading font-medium">{title}</h2>
      <Table aria-label={title}>
        <TableHeader>
          <TableRow>
            {shown.map((column) => (
              <TableHead key={column.head}>{column.head}</TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row, n) => (
            <TableRow key={n}>
              {shown.map((column) => (
                <TableCell key={column.head} className={column.wide ? "min-w-56 align-top whitespace-normal" : "align-top whitespace-normal"}>
                  {column.cell(row)}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
        {total && (
          <TableFooter>
            <TableRow>
              <TableCell colSpan={shown.length}>
                {total[0]}: <strong>{total[1]}</strong>
              </TableCell>
            </TableRow>
          </TableFooter>
        )}
      </Table>
    </section>
  );
}
