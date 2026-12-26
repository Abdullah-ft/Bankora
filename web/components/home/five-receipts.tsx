"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { BankMark } from "@/components/bank-mark";
import { feeInWords } from "@/components/calculator/abroad-tables";
import { money } from "@/components/calculator/amount";
import { Count } from "@/components/receipt/count";
import { Line, Perforation, Receipt, Stamp } from "@/components/receipt/receipt";
import { askApi } from "@/lib/api";
import { BANKS } from "@/lib/documents";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import type { AbroadPayment, AbroadSent, Failure, Language } from "@/lib/types";
import { cn } from "@/lib/utils";

const PRICE = 30_000; // the example. Everything that is added to it comes from the API
const SENT: AbroadSent = { amount: String(PRICE), currency: "PKR", rate: null, filer: true, region: null };

/** The same purchase at all five banks: choose one, and its receipt is printed */
export function FiveReceipts() {
  const language = usePageLanguage();
  const [got, setGot] = useState<AbroadPayment | Failure | null>(null);
  const [chosen, setChosen] = useState(BANKS[0].code);
  const paper = useRef<HTMLDivElement>(null);

  function choose(bank: string) {
    setChosen(bank);
    paper.current!.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }); // on a phone it is below the list
  }

  useEffect(() => {
    let current = true;
    void askApi<AbroadPayment>("/api/calculator/abroad", SENT).then((answer) => current && setGot(answer));
    return () => {
      current = false;
    };
  }, []);

  const failed = got && "error" in got ? got : null;
  const result = got && !("error" in got) ? got : null;
  return (
    <section aria-labelledby="receipts" className="bg-band [--paper:#ffffff] dark:[--paper:#1a2439]">
      <div className="mx-auto grid max-w-6xl gap-x-14 gap-y-10 px-4 py-14 sm:px-6 sm:py-20 lg:grid-cols-[minmax(0,1fr)_27rem]">
        <div className="flex min-w-0 flex-col gap-8">
          <div className="flex max-w-prose flex-col gap-3">
            <h2 id="receipts" className="section-title">{text("receipts", language)}</h2>
            <p className="text-lg text-muted-foreground">{text("receiptsMore", language)}</p>
          </div>
          <ul className="border-t-2 border-foreground">
            {BANKS.map((bank) => {
              const total = result?.banks.find((one) => one.bank === bank.code)?.total;
              return (
                <li key={bank.code} className="border-b-2 border-dotted border-(--paper-line)">
                  <button
                    type="button"
                    aria-pressed={chosen === bank.code}
                    onClick={() => choose(bank.code)}
                    className="focus-line group relative flex w-full items-center gap-3 py-2.5 text-left transition-[padding,background-color] duration-200 hover:bg-card hover:px-3 aria-pressed:bg-card aria-pressed:px-3 dark:aria-pressed:bg-paper sm:gap-5"
                  >
                    <BankMark bank={bank.code} />
                    <span className="flex min-w-0 flex-1 justify-between gap-x-4 gap-y-0.5 max-sm:flex-col sm:items-baseline">
                      <span className="font-medium">{bank.name}</span>
                      {total != null && <span className="figure whitespace-nowrap">+ {money(total)}</span>}
                    </span>
                    <ArrowRight aria-hidden className="size-4 shrink-0 text-primary opacity-0 max-sm:hidden transition-[opacity,translate] group-hover:translate-x-0.5 group-hover:opacity-100 group-aria-pressed:opacity-100" />
                  </button>
                </li>
              );
            })}
          </ul>
          <p className="text-sm text-muted-foreground">{text("notAffiliated", language)}</p>
        </div>
        <div ref={paper} className="min-w-0 scroll-mt-40 scroll-mb-6">
          <BankReceipt key={`${chosen}${got ? "" : " waits"}`} chosen={chosen} result={result} failed={failed} language={language} />
        </div>
      </div>
    </section>
  );
}

function BankReceipt({ chosen, result, failed, language }: { chosen: string; result: AbroadPayment | null; failed: Failure | null; language: Language }) {
  const bank = result?.banks.find((one) => one.bank === chosen);
  const tax = result && text(result.tax_name.includes("excise") ? "exciseOnFee" : "salesTaxOnFee", language);
  const amount = (value: number | null) => (value === null ? text("feeUnclear", language) : money(value));
  return (
    <Receipt role="group" aria-label={text("receipt", language)} className={cn("min-h-118 lg:min-h-126", result && "print")}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex flex-col gap-2">
          <BankMark bank={chosen} large />
          <p className="font-medium">{BANKS.find((one) => one.code === chosen)!.name}</p>
        </div>
        {bank?.lowest && <Stamp className="mt-6">{text("lowestFee", language)}</Stamp>}
      </div>
      <Line label={text("receiptPrice", language)} className="font-medium">{money(PRICE)}</Line>
      <Perforation className="-mx-4 sm:-mx-7" />
      <p className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
        <span aria-hidden className="size-2.5 rounded-full border-2 border-highlight" />
        {text("receiptHidden", language)}
      </p>
      {bank && result ? (
        <>
          <div className="flex flex-col gap-3">
            {[
              { label: `${text("bankFee", language)}${bank.percent !== null ? ` (${bank.percent}%)` : ""}`, value: bank.fee, more: bank.minimum !== null && feeInWords(bank, language) },
              { label: `${tax} (${result.tax_percent}%)`, value: bank.fee_tax },
              { label: `${text("advanceTax", language)} (${result.advance_percent}%)`, value: bank.advance },
            ].map(({ label, value, more }, n) => (
              <div key={label} className="found" style={{ animationDelay: `${250 + n * 130}ms` }}>
                <Line label={label}>{amount(value)}</Line>
                {more && <p className="text-sm text-muted-foreground">{more}</p>}
              </div>
            ))}
          </div>
          <div className="mt-auto flex items-baseline justify-between gap-3 border-t-2 border-foreground pt-4">
            <span className="font-medium">{text("totalExtra", language)}</span>
            <strong className="text-2xl">{bank.total === null ? text("feeUnclear", language) : <Count>{money(bank.total)}</Count>}</strong>
          </div>
          <div className="flex flex-col gap-3 text-sm text-muted-foreground">
            <p>
              {bank.pages.length > 0 && `${text("page", language)} ${bank.pages.join(", ")}. `}
              {text("receiptBasis", language).replace("{region}", result.region)}
            </p>
            <Link href="/international" className="focus-line w-fit text-base font-medium text-primary underline decoration-dotted decoration-2 underline-offset-4 hover:decoration-solid">
              {text("receiptOwn", language)}
            </Link>
          </div>
        </>
      ) : failed ? (
        <p>{failed.message[language]}</p>
      ) : (
        <p className="text-muted-foreground">{text("loading", language)}</p>
      )}
    </Receipt>
  );
}
