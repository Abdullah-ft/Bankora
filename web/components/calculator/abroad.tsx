"use client";

import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { Loading, Outline } from "@/components/chat/loading";
import { Notice } from "@/components/chat/notice";
import { Page, PageTitle } from "@/components/layout/page";
import { Button } from "@/components/ui/button";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import type { AbroadPayment, AbroadSent } from "@/lib/types";
import { typed } from "@/lib/usage";
import { useAbroadRates, useResult } from "@/lib/use-calculator";
import { AboutAbroad, BankNotes, FeesAbroad, PaymentAbroad } from "./abroad-tables";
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
    <Page>
      <Calculators here="/calculator/abroad" language={language} />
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
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
            <form
              className="panel flex min-w-0 flex-col gap-6 p-4 sm:p-6"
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
                  <summary className="focus-line flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 rounded-lg px-4 font-medium transition-colors hover:bg-muted [&::-webkit-details-marker]:hidden">
                    {text("moreOptions", language)}
                    <ChevronDown aria-hidden className="size-5 text-muted-foreground transition-transform group-open:rotate-180" />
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
