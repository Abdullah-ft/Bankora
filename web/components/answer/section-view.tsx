import type { Language, Section } from "@/lib/types";
import { CasesTable } from "./cases-table";
import { CompareTable } from "./compare-table";
import { CostTable } from "./cost-table";
import { FeeTable } from "./fee-table";
import { PlainText } from "./plain-text";
import { Sources } from "./sources";

/** A section as tables if it has them, else as text. A kind that this page does not know is shown as text. */
export function SectionView({ section, language }: { section: Section; language: Language }) {
  const { kind, text, tables, costs, cases, quotes, compare, before, after } = section;

  if (kind === "fees" && tables?.length) {
    // The note about fees that may not apply is the last line of the text
    const note = tables.some((t) => t.not_named) ? text.split("\n").at(-1) : null;
    return (
      <>
        {tables.map((table, n) => (
          <FeeTable key={n} table={table} language={language} />
        ))}
        {note && <PlainText>{note}</PlainText>}
      </>
    );
  }
  if (compare?.length) {
    return (
      <>
        {before?.length ? (
          <p className="border-l-4 border-highlight pl-3 font-medium whitespace-pre-line">{before.join("\n")}</p>
        ) : null}
        {compare.map((table, n) => (
          <CompareTable key={n} table={table} language={language} />
        ))}
        {after?.length ? <PlainText small>{after.join("\n")}</PlainText> : null}
      </>
    );
  }
  if (kind === "sources" && quotes?.length) return <Sources quotes={quotes} language={language} />;
  if (cases?.length) {
    // The lines of the text that are rows of the table: each of them ends with its total
    const totals = cases.flatMap((c) => c.rows.map((row) => `= ${row.total}`));
    const rest = text.split("\n").filter((line) => !totals.some((total) => line.endsWith(total)));
    return (
      <>
        {cases.map((table, n) => (
          <CasesTable key={n} table={table} language={language} />
        ))}
        <PlainText>{rest.join("\n")}</PlainText>
      </>
    );
  }
  return (
    <>
      {costs?.map((table, n) => <CostTable key={n} table={table} language={language} />)}
      <PlainText small={kind === "valid" || kind === "pages"}>{text}</PlainText>
    </>
  );
}
