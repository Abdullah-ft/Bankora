import { BankMark } from "@/components/bank-mark";
import { Ledger, type Column } from "@/components/receipt/ledger";
import { bankCalled } from "@/lib/banks";
import { text } from "@/lib/text";
import type { CompareBlock, CompareTableData, Language } from "@/lib/types";

function Block({ block, language }: { block: CompareBlock; language: Language }) {
  const small = [block.more, block.note, block.page && `${text("page", language)} ${block.page}`].filter(Boolean);
  return (
    <span className="block not-first:mt-2">
      {block.fees.map(({ who, fee }, n) => (
        <span key={n} className="block">
          {who && `${who}: `}
          <strong className="figure">{fee}</strong>
        </span>
      ))}
      {small.map((line, n) => (
        <span key={n} className="block text-sm text-muted-foreground">
          {line}
        </span>
      ))}
    </span>
  );
}

/** The name of a bank with its logo, or the name of a card */
function Name({ name }: { name: string }) {
  const bank = bankCalled(name);
  return (
    <span className="flex items-center gap-3 font-medium">
      {bank && <BankMark bank={bank} />}
      <span>{name}</span>
    </span>
  );
}

/** Banks or cards next to each other. On a phone each bank is a card. */
export function CompareTable({ table, language }: { table: CompareTableData; language: Language }) {
  const columns: Column<CompareTableData["rows"][number]>[] = [
    { head: table.first, cell: (row) => <Name name={row.name} />, card: "name" },
    ...table.columns.map((head, n) => ({
      head,
      cell: (row: CompareTableData["rows"][number]) =>
        row.cells[n]?.length ? row.cells[n].map((block, i) => <Block key={i} block={block} language={language} />) : null,
    })),
  ];
  return <Ledger over={table.over} title={table.title} columns={columns} rows={table.rows} />;
}
