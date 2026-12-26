"use client";

import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { Loading, Outline } from "@/components/chat/loading";
import { Notice } from "@/components/chat/notice";
import { Page, PageTitle } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import type { AbroadPayment, AbroadSent, Currency } from "@/lib/types";
import { typed } from "@/lib/usage";
import { useAbroadRates, useDollarRate, useResult } from "@/lib/use-calculator";
import { cn } from "@/lib/utils";
import { dayOf } from "./amount";
import { AboutAbroad, BankNotes, FeesAbroad, PaymentAbroad } from "./abroad-tables";
import { ChoiceField, NumberField, PART, SelectField } from "./fields";

/** What one debit card payment abroad costs extra at the five banks */
export function CardAbroad() {
  const language = usePageLanguage();
  const { rates, offline, load } = useAbroadRates();
  const [form, setForm] = useState({ currency: "PKR" as Currency, amount: "", rate: null as string | null, filer: "", region: "" }); // rate null: not touched; region "": the default of the API
  const payment = useResult<AbroadSent, AbroadPayment>("/api/calculator/abroad", language);
  const dollars = form.currency === "USD";
  const proposal = useDollarRate(dollars);
  const proposed = proposal && proposal !== "failed" ? proposal : null;
  const rate = form.rate ?? (proposed ? String(proposed.rate) : "");
  const region = form.region || rates?.region || "";
  const failed = payment.result && "error" in payment.result ? payment.result : null;
  const result = payment.result && !("error" in payment.result) ? payment.result : null;

  function change(more: Partial<typeof form>) {
    setForm((old) => ({ ...old, ...more }));
    payment.clear();
  }

  return (
    <Page scene="globe">
      <PageTitle title={text("abroadTitle", language)} lead={text("abroadLead", language)}>
        <p className="font-medium">{text("calculatorValid", language)}</p>
      </PageTitle>

      {offline ? (
        <div className="flex flex-col items-start gap-3">
          <Notice bad>{offline.message[language]}</Notice>
          <Button variant="outline" size="xl" onClick={() => void load()}>{text("tryAgain", language)}</Button>
        </div>
      ) : (
        <>
          <div className="grid gap-x-16 gap-y-10 lg:grid-cols-[minmax(0,1fr)_21rem]">
            <form
              className="flex min-w-0 flex-col border-t-2 border-foreground"
              onSubmit={(event) => {
                event.preventDefault();
                payment.send({ amount: typed(form.amount), currency: form.currency, rate: dollars ? typed(rate) : null, filer: form.filer ? form.filer === "yes" : null, region: region || null });
              }}
            >
              <div className={PART}>
                <ChoiceField
                  label={text("currency", language)}
                  value={form.currency}
                  choices={[{ value: "PKR", name: text("rupees", language) }, { value: "USD", name: text("dollars", language) }]}
                  onChange={(currency) => change({ currency: currency as Currency })}
                />
              </div>
              <div className={cn(PART, "flex flex-col gap-4")}>
                <div className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
                  <NumberField decimal label={text(dollars ? "abroadDollars" : "abroadAmount", language)} value={form.amount} onChange={(amount) => change({ amount })} />
                  {dollars && (
                    <NumberField
                      decimal
                      className="arrive"
                      label={text("dollarRate", language)}
                      value={rate}
                      hint={
                        form.rate === null && proposed ? text("rateFrom", language).replace("{date}", dayOf(proposed.date!)).replace("{source}", proposed.source)
                        : proposal === null ? text("rateLoading", language)
                        : proposal === "failed" ? text("rateFailed", language)
                        : undefined
                      }
                      onChange={(typedRate) => change({ rate: typedRate })}
                    />
                  )}
                </div>
                {dollars && <p className="arrive border-l-4 border-highlight pl-3">{text("rateDiffers", language)}</p>}
              </div>
              <div className={PART}>
                <ChoiceField
                  label={text("filerQuestion", language)}
                  value={form.filer}
                  choices={[{ value: "yes", name: text("yes", language) }, { value: "no", name: text("no", language) }]}
                  onChange={(filer) => change({ filer })}
                />
              </div>
              <div className="flex flex-col gap-1 py-4">
                <details className="group">
                  <summary className="focus-line flex min-h-11 cursor-pointer list-none items-center gap-2 font-medium transition-colors hover:text-primary [&::-webkit-details-marker]:hidden">
                    {text("moreOptions", language)}
                    <ChevronDown aria-hidden className="size-5 text-muted-foreground transition-transform group-open:rotate-180" />
                  </summary>
                  <div className="pt-2 pb-3">
                    <SelectField
                      className="sm:max-w-72"
                      label={text("province", language)}
                      hint={text("provinceHint", language)}
                      empty={text("loadingList", language)}
                      disabled={!rates}
                      value={region}
                      choices={(rates?.regions ?? []).map((name) => ({ value: name, name }))}
                      onChange={(next) => change({ region: next })}
                    />
                  </div>
                </details>
                {region && (
                  <p className="text-sm text-muted-foreground">
                    {text(region === rates?.region ? "provinceDefault" : "provinceUsed", language).replace("{region}", region)}
                  </p>
                )}
              </div>
              <Button type="submit" size="xl" className="self-start px-6 max-sm:self-stretch" disabled={payment.loading || !rates}>{text("calculate", language)}</Button>
            </form>
            <AboutAbroad language={language} />
          </div>

          {failed && <Notice bad>{failed.message[language]}</Notice>}
          {(payment.loading || !rates) && (
            <div className="flex flex-col gap-4">
              <Loading language={language} />
              <Outline />
            </div>
          )}
          {result ? <PaymentAbroad result={result} language={language} /> : rates && !payment.loading && <FeesAbroad rates={rates} language={language} />}
        </>
      )}
      {rates && <BankNotes banks={rates.banks} language={language} />}
    </Page>
  );
}
