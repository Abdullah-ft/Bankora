"use client";

import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { Loading } from "@/components/chat/loading";
import { Notice } from "@/components/chat/notice";
import { Button } from "@/components/ui/button";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import type { AbroadPayment, AbroadSent } from "@/lib/types";
import { typed } from "@/lib/usage";
import { useAbroadRates, useResult } from "@/lib/use-calculator";
import { AboutAbroad, FeesAbroad, PaymentAbroad } from "./abroad-tables";
import { Calculators } from "./calculators";
import { ChoiceField, NumberField, SelectField } from "./fields";

/** What one debit card payment abroad costs extra at the five banks */
export function CardAbroad() {
  const language = usePageLanguage();
  const { rates, offline, load } = useAbroadRates();
  const [form, setForm] = useState({ amount: "", filer: "", region: "" }); // region "": the default of the API
  const payment = useResult<AbroadSent, AbroadPayment>("/api/calculator/abroad", language);
  const region = form.region || rates?.region || "";
  const failed = payment.result && "error" in payment.result ? payment.result : null;
  const result = payment.result && !("error" in payment.result) ? payment.result : null;

  function change(more: Partial<typeof form>) {
    setForm((old) => ({ ...old, ...more }));
    payment.clear();
  }

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-8 px-4 py-10 sm:px-6 sm:py-14">
      <Calculators here="/calculator/abroad" language={language} />
      <div className="flex max-w-prose flex-col gap-3">
        <h1 className="font-heading text-3xl font-semibold text-balance sm:text-4xl">{text("abroadTitle", language)}</h1>
        <p className="text-lg text-muted-foreground">{text("abroadLead", language)}</p>
        <p className="font-medium">{text("calculatorValid", language)}</p>
      </div>

      {offline ? (
        <div className="flex flex-col items-start gap-3">
          <Notice bad>{offline.message[language]}</Notice>
          <Button variant="outline" className="h-11 px-4 text-base" onClick={() => void load()}>{text("tryAgain", language)}</Button>
        </div>
      ) : (
        <>
          <form
            className="flex max-w-2xl flex-col gap-6"
            onSubmit={(event) => {
              event.preventDefault();
              payment.send({ amount: typed(form.amount), filer: form.filer ? form.filer === "yes" : null, region: region || null });
            }}
          >
            <NumberField className="sm:max-w-72" label={text("abroadAmount", language)} value={form.amount} onChange={(amount) => change({ amount })} />
            <ChoiceField
              label={text("filerQuestion", language)}
              value={form.filer}
              choices={[{ value: "yes", name: text("yes", language) }, { value: "no", name: text("no", language) }]}
              onChange={(filer) => change({ filer })}
            />
            <div className="flex flex-col gap-2">
              <details className="group rounded-lg border">
                <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 rounded-lg px-4 font-medium outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
                  {text("moreOptions", language)}
                  <ChevronDown aria-hidden className="size-5 text-muted-foreground group-open:rotate-180" />
                </summary>
                <div className="border-t p-4">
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
            <Button type="submit" className="h-11 self-start px-6 text-base max-sm:self-stretch" disabled={payment.loading || !rates}>{text("calculate", language)}</Button>
          </form>

          {failed && <Notice bad>{failed.message[language]}</Notice>}
          {(payment.loading || !rates) && <Loading language={language} />}
          {result ? <PaymentAbroad result={result} language={language} /> : rates && <FeesAbroad rates={rates} language={language} />}
        </>
      )}
      <AboutAbroad rates={rates} language={language} />
    </main>
  );
}
