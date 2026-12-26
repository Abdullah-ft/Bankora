import type { ReactNode } from "react";
import { BankMark } from "@/components/bank-mark";
import { DataTable, type Column } from "@/components/answer/data-table";
import { text } from "@/lib/text";
import type { AbroadBank, AbroadFee, AbroadPayment, AbroadPaymentBank, AbroadRates, Language } from "@/lib/types";
import { money } from "./amount";
import { useArrive } from "./use-arrive";

const known = (fee: AbroadFee) => fee.status !== null;

/** "4.5%, minimum PKR 175", as the fee stands in the list of the bank */
export function feeInWords(fee: AbroadFee, language: Language) {
  if (!known(fee)) return text("feeUnclear", language);
  if (fee.status === "free") return text("feeFree", language);
  const main = fee.percent !== null ? `${fee.percent}%` : money(fee.fixed ?? 0);
  return [
    fee.is_maximum ? `${text("upTo", language)} ${main}` : main,
    fee.minimum !== null && `${text("minimum", language)} ${money(fee.minimum)}`,
    fee.maximum !== null && `${text("maximum", language)} ${money(fee.maximum)}`,
  ].filter(Boolean).join(", ");
}

function BankName({ bank, language }: { bank: AbroadBank; language: Language }) {
  return (
    <span className="flex items-center gap-3">
      <BankMark bank={bank.bank} />
      <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className="font-medium">{bank.name}</span>
        {bank.lowest && <span className="rounded-md bg-secondary px-2 py-0.5 text-xs font-medium text-secondary-foreground">{text("lowestFee", language)}</span>}
      </span>
    </span>
  );
}

const pageOf = (bank: AbroadBank) => bank.pages.join(", ");
const strong = (value: ReactNode) => <strong className="whitespace-nowrap">{value}</strong>;

/** The fee of each bank, before the visitor has typed anything */
export function FeesAbroad({ rates, language }: { rates: AbroadRates; language: Language }) {
  const columns: Column<AbroadBank>[] = [
    { head: text("bank", language), cell: (bank) => <BankName bank={bank} language={language} />, card: "name" },
    {
      head: text("bankFee", language),
      cell: (bank) => strong(feeInWords({ ...bank, minimum: null, maximum: null }, language)),
      card: "amount",
    },
    { head: text("minimumFee", language), cell: (bank) => known(bank) && (bank.minimum === null ? text("noMinimum", language) : money(bank.minimum)) },
    { head: text("maximumFee", language), cell: (bank) => bank.maximum !== null && money(bank.maximum) },
    { head: text("page", language), cell: pageOf },
  ];
  return (
    <div className="panel arrive @container flex flex-col gap-3 p-4 sm:p-6">
      <DataTable over={text("cardAbroad", language)} title={text("normalFees", language)} columns={columns} rows={rates.banks} middle />
      {rates.why && <p>{text(rates.why === "unknown" ? "noLowestFeeUnknown" : "noLowestFeeOverlap", language)}</p>}
    </div>
  );
}

/** What one payment costs extra at each bank. All amounts and their order come from the API. */
export function PaymentAbroad({ result, language }: { result: AbroadPayment; language: Language }) {
  const top = useArrive<HTMLElement>(result);
  const amount = (value: number | null) => value !== null && <span className="whitespace-nowrap">{money(value)}</span>;
  const tax = text(result.tax_name.includes("excise") ? "exciseOnFee" : "salesTaxOnFee", language);
  const columns: Column<AbroadPaymentBank>[] = [
    { head: text("bank", language), cell: (bank) => <BankName bank={bank} language={language} />, card: "name" },
    { head: text("totalExtra", language), cell: (bank) => strong(bank.total === null ? text("feeUnclear", language) : money(bank.total)), card: "amount" },
    {
      head: text("bankFee", language),
      cell: (bank) => bank.fee !== null && (
        <>
          <span className="whitespace-nowrap">{money(bank.fee)}</span>
          <span className="block text-sm text-muted-foreground">{feeInWords(bank, language)}</span>
        </>
      ),
    },
    { head: `${tax} (${result.tax_percent}%)`, cell: (bank) => amount(bank.fee_tax) },
    { head: `${text("advanceTax", language)} (${result.advance_percent}%)`, cell: (bank) => amount(bank.advance) },
    { head: text("page", language), cell: pageOf },
  ];
  return (
    <section ref={top} tabIndex={-1} aria-label={text("result", language)} className="panel arrive @container flex scroll-mt-40 flex-col gap-3 p-4 outline-none sm:scroll-mt-36 sm:p-6">
      <p className="font-medium">
        {`${money(result.amount)}, ${text(result.filer ? "isFiler" : "isNotFiler", language)}, ${result.region}`}
      </p>
      <DataTable over={text("cardAbroad", language)} title={text("extraCosts", language)} columns={columns} rows={result.banks} middle />
      {result.why && <p>{text("noLowestFeeUnknown", language)}</p>}
      <p className="text-sm text-muted-foreground">{text("lowToHigh", language)}</p>
    </section>
  );
}

/** Beside the form: which card, and what is not in the total */
export function AboutAbroad({ language }: { language: Language }) {
  return (
    <aside className="flex flex-col gap-3 self-start rounded-xl border bg-muted p-4 sm:p-6">
      <h2 className="font-heading text-lg font-semibold">{text("goodToKnow", language)}</h2>
      <ul className="flex list-disc flex-col gap-2 pl-5 marker:text-muted-foreground">
        {(["abroadCard", "abroadExchange", "abroadBefore"] as const).map((key) => <li key={key}>{text(key, language)}</li>)}
      </ul>
    </aside>
  );
}

/** The conditions of single banks, as they stand in their lists */
export function BankNotes({ banks, language }: { banks: AbroadBank[]; language: Language }) {
  const page = (pages: number[]) => `(${text("page", language)} ${pages.join(", ")})`;
  const notes = banks.flatMap((bank) => [
    bank.condition && <li key={`${bank.bank} condition`}>{bank.name} {page(bank.pages)}: <span lang="en">{bank.condition}</span></li>,
    bank.other_list && (
      <li key={`${bank.bank} other`}>
        {text("ameenList", language).replace("{bank}", bank.name)} {feeInWords(bank.other_list, language)} {page(bank.other_list.pages)}.
      </li>
    ),
    bank.paypak && (
      <li key={`${bank.bank} paypak`}>
        {text("paypakCard", language).replace("{bank}", bank.name).replace("{cards}", bank.paypak.cards.join(", ")).replace("{page}", page(bank.paypak.pages))}
      </li>
    ),
  ]).filter(Boolean);
  return notes.length > 0 && (
    <section className="flex flex-col gap-3">
      <h2 className="font-heading text-lg font-semibold">{text("bankNotes", language)}</h2>
      <ul className="flex max-w-4xl list-disc flex-col gap-2 pl-5 text-muted-foreground">{notes}</ul>
    </section>
  );
}
