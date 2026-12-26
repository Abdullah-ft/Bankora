"use client";

import { Tabs } from "@base-ui/react/tabs";
import { useState, type ReactNode } from "react";
import { Loading } from "@/components/chat/loading";
import { Notice } from "@/components/chat/notice";
import { Button } from "@/components/ui/button";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import type { AccountChoice, AccountType, Calculation, Comparison, UseSent } from "@/lib/types";
import { countedLine, DEFAULTS, toSend, wantsBooks, type Usage } from "@/lib/usage";
import { useBalanceLimits, useBanks, useResult } from "@/lib/use-calculator";
import { Calculators } from "./calculators";
import { chosen, CompareAccounts, NO_PICKS } from "./compare-form";
import { ComparisonResult } from "./compare-result";
import { HowTo } from "./how-to";
import { CalculationResult } from "./result";
import { NO_CARD, NOTHING, SingleAccount } from "./single-form";
import { UsageQuestions } from "./usage-questions";

export function Calculator() {
  const language = usePageLanguage();
  const { banks, offline, load } = useBanks();
  const [tab, setTab] = useState<"one" | "compare">("one");
  const [single, setSingle] = useState(NOTHING);
  const [several, setSeveral] = useState({ type: "current" as AccountType, picks: NO_PICKS });
  const [usage, setUsage] = useState<Usage>(DEFAULTS); // the two tabs share it
  const year = useResult<AccountChoice & UseSent, Calculation>("/api/calculator", language);
  const comparison = useResult<{ choices: AccountChoice[] } & UseSent, Comparison>("/api/calculator/compare", language);

  const picks = chosen(several.picks);
  const one = { account: single.account, card: single.card === NO_CARD ? null : single.card };
  const asked = tab === "compare" ? picks : single.account ? [{ ...one, card: one.card || null }] : [];
  const hasCard = tab === "compare" || single.card !== NO_CARD;
  const withCard = asked.some((choice) => choice.card);
  const balance = useBalanceLimits(asked, { sms: usage.sms, new_card: withCard && usage.new_card, cheque_books: wantsBooks(usage) ? "1" : "0" });
  const { limits } = balance;
  const counted = balance.ready ? countedLine(usage, limits, hasCard, language) : null;

  function changeUsage(more: Partial<Usage>) {
    setUsage((old) => ({ ...old, ...more }));
    year.clear();
    comparison.clear();
  }

  const form = (accounts: ReactNode, action: string, loading: boolean, send: () => void) => (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_18rem] lg:gap-10">
      <HowTo language={language} />
      <form
        className="flex min-w-0 flex-col gap-6"
        onSubmit={(event) => {
          event.preventDefault();
          if (balance.ready) send();
        }}
      >
        {accounts}
        <UsageQuestions usage={usage} limits={limits} counted={counted} hasCard={hasCard} language={language} onChange={changeUsage} />
        {balance.checking && <p role="status" className="text-sm text-muted-foreground">{text("balanceChecking", language)}</p>}
        {balance.failure && (
          <div className="flex flex-col items-start gap-3">
            <Notice bad>{`${text("balanceFailed", language)} ${balance.failure.message[language]}`}</Notice>
            <Button type="button" variant="outline" className="h-11 px-4 text-base" onClick={balance.tryAgain}>{text("tryAgain", language)}</Button>
          </div>
        )}
        <Button type="submit" className="h-11 self-start px-6 text-base max-sm:self-stretch" disabled={loading || !balance.ready}>{action}</Button>
      </form>
    </div>
  );

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-8 px-4 py-10 sm:px-6 sm:py-14">
      <Calculators here="/calculator" language={language} />
      <div className="flex max-w-prose flex-col gap-3">
        <h1 className="font-heading text-3xl font-semibold text-balance sm:text-4xl">{text("calculatorTitle", language)}</h1>
        <p className="text-lg text-muted-foreground">{text("calculatorLead", language)}</p>
        <p className="font-medium">{text("calculatorValid", language)}</p>
      </div>

      {offline && (
        <div className="flex flex-col items-start gap-3">
          <Notice bad>{offline.message[language]}</Notice>
          <Button variant="outline" className="h-11 px-4 text-base" onClick={() => void load()}>{text("tryAgain", language)}</Button>
        </div>
      )}

      <Tabs.Root value={tab} onValueChange={(value) => setTab(value as typeof tab)} className="flex flex-col gap-8">
        <Tabs.List className="flex gap-6 border-b">
          {(["one", "compare"] as const).map((value) => (
            <Tabs.Tab
              key={value}
              value={value}
              className="-mb-px min-h-11 border-b-2 border-transparent px-1 text-base font-medium text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 aria-selected:border-primary aria-selected:text-foreground"
            >
              {text(value === "one" ? "oneAccount" : "compare", language)}
            </Tabs.Tab>
          ))}
        </Tabs.List>

        <Tabs.Panel value="one" className="flex flex-col gap-10 outline-none">
          {form(
            <SingleAccount
              banks={banks}
              single={single}
              language={language}
              onChange={(next) => {
                setSingle(next);
                year.clear();
              }}
            />,
            text("calculate", language),
            year.loading,
            () => year.send({ ...one, ...toSend(usage, limits, hasCard) }),
          )}
          {year.loading && !year.result && <Loading language={language} />}
          {year.result &&
            ("error" in year.result ? <Notice bad>{year.result.message[language]}</Notice> : <CalculationResult result={year.result} counted={counted} language={language} />)}
        </Tabs.Panel>

        <Tabs.Panel value="compare" className="flex flex-col gap-10 outline-none">
          {form(
            <CompareAccounts
              banks={banks}
              {...several}
              language={language}
              onChange={(type, next) => {
                setSeveral({ type, picks: next });
                comparison.clear();
              }}
            />,
            text("compare", language),
            comparison.loading,
            () => comparison.send({ choices: picks, ...toSend(usage, limits, hasCard) }),
          )}
          {comparison.loading && !comparison.result && <Loading language={language} />}
          {comparison.result &&
            ("error" in comparison.result ? (
              <Notice bad>{comparison.result.message[language]}</Notice>
            ) : (
              <ComparisonResult result={comparison.result} counted={counted} language={language} />
            ))}
        </Tabs.Panel>
      </Tabs.Root>
    </main>
  );
}
