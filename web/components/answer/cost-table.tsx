import { Count } from "@/components/receipt/count";
import { Ledger, type Column } from "@/components/receipt/ledger";
import { text } from "@/lib/text";
import type { CostTableData, Language } from "@/lib/types";

export function CostTable({ table, language }: { table: CostTableData; language: Language }) {
  const columns: Column<CostTableData["rows"][number]>[] = [
    { head: text("part", language), cell: (row) => row.part, card: "name" },
    { head: text("rate", language), cell: (row) => row.rate, figure: true },
    { head: text("amount", language), cell: (row) => row.amount, card: "amount", figure: true },
    { head: text("page", language), cell: (row) => row.pdf_pages.join(", "), figure: true },
  ];
  const over = `${table.bank}, ${table.card.join(", ")}`;
  const title = `${text("purchase", language)} ${table.purchase}, ${table.region}, ${table.tax_status}`;
  const label = text("total", language) + (table.is_maximum ? ` (${text("maximum", language)})` : "");
  return <Ledger over={over} title={title} columns={columns} rows={table.rows} total={[label, <Count key="total">{table.total}</Count>]} />;
}
