import { BankMark } from "@/components/bank-mark";
import { Count } from "@/components/receipt/count";
import { Ledger, type Column } from "@/components/receipt/ledger";
import { Perforation, Receipt, Stamp } from "@/components/receipt/receipt";
import { text } from "@/lib/text";
import type { AbroadBank, AbroadFee, AbroadPayment, AbroadPaymentBank, AbroadRates, Language } from "@/lib/types";
import { money, plainMoney } from "./amount";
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
    <span className="flex items-center gap-x-4">
      <BankMark bank={bank.bank} />
      <span className="flex flex-col items-start gap-1.5">
        <span className="font-medium whitespace-nowrap">{bank.name}</span>
        {bank.lowest && <Stamp>{text("lowestFee", language)}</Stamp>}
      </span>
    </span>
  );
}

const pageOf = (bank: AbroadBank) => bank.pages.join(", ");
const large = "text-lg font-bold whitespace-nowrap @max-3xl:text-2xl";

/** The fee of each bank, before the visitor has typed anything */
export function FeesAbroad({ rates, language }: { rates: AbroadRates; language: Language }) {
  const columns: Column<AbroadBank>[] = [
    { head: text("bank", language), cell: (bank) => <BankName bank={bank} language={language} />, card: "name" },
    { head: text("minimumFee", language), cell: (bank) => known(bank) && (bank.minimum === null ? text("noMinimum", language) : money(bank.minimum)), figure: true },
    { head: text("maximumFee", language), cell: (bank) => bank.maximum !== null && money(bank.maximum), figure: true },
    { head: text("page", language), cell: pageOf, figure: true },
    { head: text("bankFee", language), cell: (bank) => <strong className={large}>{feeInWords({ ...bank, minimum: null, maximum: null }, language)}</strong>, card: "amount", figure: true },
  ];
  return (
    <Receipt className="print">
      <Ledger plain over={text("cardAbroad", language)} title={text("normalFees", language)} columns={columns} rows={rates.banks} />
      {rates.why && <p>{text(rates.why === "unknown" ? "noLowestFeeUnknown" : "noLowestFeeOverlap", language)}</p>}
    </Receipt>
  );
}

/** What was typed, in words: "PKR 30,000", or "USD 120 at PKR 250 = PKR 30,000" */
function paidInWords({ amount, paid }: AbroadPayment, language: Language) {
  if (paid.currency === "PKR") return money(amount);
  const rate = paid.rate!.toLocaleString("en-US", { maximumFractionDigits: 6 });
  return text("paidDollars", language).replace("{amount}", plainMoney(paid.amount)).replace("{rate}", rate).replace("{rupees}", money(amount));
}

/** What one payment costs extra at each bank. All amounts and their order come from the API. */
export function PaymentAbroad({ result, language }: { result: AbroadPayment; language: Language }) {
  const top = useArrive<HTMLElement>(result);
  const amount = (value: number | null) => value !== null && <span className="whitespace-nowrap">{money(value)}</span>;
  const tax = text(result.tax_name.includes("excise") ? "exciseOnFee" : "salesTaxOnFee", language);
  const columns: Column<AbroadPaymentBank>[] = [
    { head: text("bank", language), cell: (bank) => <BankName bank={bank} language={language} />, card: "name" },
    {
      head: text("bankFee", language),
      cell: (bank) => bank.fee !== null && (
        <>
          <span className="whitespace-nowrap">{money(bank.fee)}</span>
          <span className="block font-sans text-sm text-muted-foreground @3xl:whitespace-nowrap">{feeInWords(bank, language)}</span>
        </>
      ),
      figure: true,
    },
    { head: `${tax} (${result.tax_percent}%)`, cell: (bank) => amount(bank.fee_tax), figure: true },
    { head: `${text("advanceTax", language)} (${result.advance_percent}%)`, cell: (bank) => amount(bank.advance), figure: true },
    { head: text("page", language), cell: pageOf, figure: true },
    {
      head: text("totalExtra", language),
      cell: (bank) => <strong className={large}>{bank.total === null ? text("feeUnclear", language) : <Count>{money(bank.total)}</Count>}</strong>,
      card: "amount",
      figure: true,
    },
  ];
  return (
    <section ref={top} tabIndex={-1} aria-label={text("extraCosts", language)} className="scroll-mt-40 outline-none sm:scroll-mt-32">
      <Receipt className="print">
        <p className="font-medium">
          {`${paidInWords(result, language)}, ${text(result.filer ? "isFiler" : "isNotFiler", language)}, ${result.region}`}
        </p>
        <Perforation className="-mx-4 sm:-mx-7" />
        <Ledger plain over={text("cardAbroad", language)} title={text("extraCosts", language)} columns={columns} rows={result.banks} />
        {result.why && <p>{text("noLowestFeeUnknown", language)}</p>}
        <p className="text-sm text-muted-foreground">
          {text("lowToHigh", language)} {result.paid.currency === "USD" && text("rateDiffers", language)}
        </p>
      </Receipt>
    </section>
  );
}

/** Beside the form: which card, and what is not in the total */
export function AboutAbroad({ language }: { language: Language }) {
  return (
    <aside className="flex flex-col gap-3 self-start lg:mt-16">
      <h2 className="font-heading text-lg font-semibold">{text("goodToKnow", language)}</h2>
      <ul className="border-t-2 border-foreground text-muted-foreground">
        {(["abroadCard", "abroadExchange", "abroadBefore"] as const).map((key) => <li key={key} className="border-b-2 border-dotted py-4">{text(key, language)}</li>)}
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
    <section className="grid gap-x-14 gap-y-4 md:grid-cols-[14rem_minmax(0,1fr)]">
      <h2 className="font-heading text-lg leading-snug font-bold">{text("bankNotes", language)}</h2>
      <ul className="border-t-2 border-foreground text-muted-foreground *:border-b-2 *:border-dotted *:py-4">{notes}</ul>
    </section>
  );
}
