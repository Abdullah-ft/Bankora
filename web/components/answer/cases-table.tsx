import { text } from "@/lib/text";
import type { CasesTableData, Language } from "@/lib/types";
import { DataTable, type Column } from "./data-table";

export function CasesTable({ table, language }: { table: CasesTableData; language: Language }) {
  const columns: Column<CasesTableData["rows"][number]>[] = [
    { head: text("case", language), cell: (row) => `${row.places.join(", ")}; ${row.tax_status}` },
    { head: text("bankFee", language), cell: (row) => `${row.bank_fee} (${table.fee_rate})` },
    { head: text("taxOnFee", language), cell: (row) => `${row.tax_amount} (${row.tax} ${row.tax_rate})` },
    { head: text("advanceTax", language), cell: (row) => `${row.advance_amount} (${row.advance_rate})` },
    { head: text("total", language), cell: (row) => <strong>{row.total}</strong> },
    { head: text("page", language), cell: () => table.pdf_pages.join(", ") },
  ];
  const title = `${table.bank}, ${table.card.join(", ")}: ${text("purchase", language)} ${table.purchase}`;
  return <DataTable title={title} columns={columns} rows={table.rows} />;
}
