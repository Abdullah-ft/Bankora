import { Ledger, type Column } from "@/components/receipt/ledger";
import { text } from "@/lib/text";
import type { CasesTableData, Language } from "@/lib/types";

export function CasesTable({ table, language }: { table: CasesTableData; language: Language }) {
  const columns: Column<CasesTableData["rows"][number]>[] = [
    { head: text("case", language), cell: (row) => `${row.places.join(", ")}; ${row.tax_status}`, card: "name" },
    { head: text("bankFee", language), cell: (row) => `${row.bank_fee} (${table.fee_rate})`, figure: true },
    { head: text("taxOnFee", language), cell: (row) => `${row.tax_amount} (${row.tax} ${row.tax_rate})`, figure: true },
    { head: text("advanceTax", language), cell: (row) => `${row.advance_amount} (${row.advance_rate})`, figure: true },
    { head: text("total", language), cell: (row) => <strong className="@max-3xl:text-xl">{row.total}</strong>, card: "amount", figure: true },
    { head: text("page", language), cell: () => table.pdf_pages.join(", "), figure: true },
  ];
  const over = `${table.bank}, ${table.card.join(", ")}`;
  const title = `${text("purchase", language)} ${table.purchase}`;
  return <Ledger over={over} title={title} columns={columns} rows={table.rows} />;
}
