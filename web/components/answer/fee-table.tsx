import { Ledger, type Column } from "@/components/receipt/ledger";
import { text } from "@/lib/text";
import type { FeeRow, FeeTableData, Language } from "@/lib/types";
import { PlainText } from "./plain-text";

export function FeeTable({ table, language }: { table: FeeTableData; language: Language }) {
  const columns: Column<FeeRow>[] = [
    { head: text("for", language), cell: (row) => row.who, card: "name" },
    { head: text("fee", language), cell: (row) => <strong className="figure @max-3xl:text-xl">{row.fee}</strong>, card: "amount" },
    { head: text("charged", language), cell: (row) => row.charged },
    { head: text("tax", language), cell: (row) => row.tax },
    { head: text("condition", language), cell: (row) => [row.condition, row.note].filter(Boolean).join(" "), wide: true },
    { head: text("page", language), cell: (row) => row.pdf_page },
  ];
  return (
    <>
      {table.message && <PlainText>{table.message}</PlainText>}
      {table.rows.length > 0 && <Ledger over={table.bank} title={table.service ?? text("fee", language)} columns={columns} rows={table.rows} />}
      {table.other_accounts.length > 0 && (
        <PlainText small>{`${text("otherAccounts", language)}: ${table.other_accounts.join(", ")}.`}</PlainText>
      )}
    </>
  );
}
