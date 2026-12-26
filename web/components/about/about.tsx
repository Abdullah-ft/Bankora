"use client";

import { ShieldAlert } from "lucide-react";
import type { ReactNode } from "react";
import { BankMark, SbpMark } from "@/components/bank-mark";
import { Page, PageTitle } from "@/components/layout/page";
import { Receipt } from "@/components/receipt/receipt";
import { BANKS, RULES } from "@/lib/documents";
import { usePageLanguage } from "@/lib/preferences";
import { text, type TextKey } from "@/lib/text";
import type { Language } from "@/lib/types";

/** The title at the left stays in view while its part goes by */
function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid gap-x-14 gap-y-5 pt-6 md:grid-cols-[17rem_minmax(0,1fr)]">
      <h2 className="font-heading text-xl leading-snug font-bold tracking-tight text-balance sm:text-2xl md:sticky md:top-36 md:self-start">{title}</h2>
      {children}
    </section>
  );
}

function Lines({ keys, numbers = false, language }: { keys: readonly TextKey[]; numbers?: boolean; language: Language }) {
  const List = numbers ? "ol" : "ul";
  return (
    <List className="border-t-2 border-foreground">
      {keys.map((key, n) => (
        <li key={key} className="reveal flex gap-5 border-b-2 border-dotted py-4">
          {numbers ? <span aria-hidden className="figure text-lg font-bold text-primary">{n + 1}</span> : <span aria-hidden className="mt-2 size-2 shrink-0 rounded-full border-2 border-highlight" />}
          <span className="max-w-prose">{text(key, language)}</span>
        </li>
      ))}
    </List>
  );
}

export function About() {
  const language = usePageLanguage();
  return (
    <Page scene="sheets">
      <PageTitle title={text("aboutTitle", language)} lead={text("aboutLead", language)} />

      <section className="flex max-w-xl gap-4 border-l-4 border-destructive py-2 pl-5">
        <ShieldAlert aria-hidden className="mt-0.5 size-6 shrink-0 text-destructive" strokeWidth={1.75} />
        <div className="flex flex-col gap-1">
          <h2 className="text-lg font-semibold text-destructive">{text("privacy", language)}</h2>
          <p>{text("privacyMore", language)}</p>
        </div>
      </section>

      <Part title={text("documents", language)}>
        <Receipt>
          <ul lang="en">
            {BANKS.map(({ code, short, document }) => (
              <li key={code} className="flex flex-wrap items-center gap-x-6 gap-y-1 border-b-2 border-dotted py-3">
                <BankMark bank={code} />
                <span className="flex min-w-56 flex-1 flex-col">
                  <span className="font-semibold">{short}</span>
                  <span className="text-muted-foreground">{document}</span>
                </span>
              </li>
            ))}
            <li className="flex flex-wrap items-center gap-x-6 gap-y-2 py-4">
              <span className="flex w-34 dark:justify-center sm:w-42"><SbpMark className="size-24" /></span>
              <span className="flex min-w-56 flex-1 flex-col">
                <span className="font-semibold">{RULES.short}</span>
                <span className="text-muted-foreground">{RULES.document}</span>
              </span>
            </li>
          </ul>
          <p className="border-t-2 border-foreground pt-4 text-sm text-muted-foreground">{text("documentsMore", language)}</p>
        </Receipt>
      </Part>

      <Part title={text("how", language)}>
        <Lines numbers keys={["how1", "how2", "how3"]} language={language} />
      </Part>
      <Part title={text("limits", language)}>
        <Lines keys={["limit1", "limit2", "limit3", "limit4"]} language={language} />
      </Part>
    </Page>
  );
}
