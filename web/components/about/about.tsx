"use client";

import { ShieldAlert } from "lucide-react";
import type { ReactNode } from "react";
import { BankMark } from "@/components/bank-mark";
import { Page, PageTitle } from "@/components/layout/page";
import { BANKS, RULES } from "@/lib/documents";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="font-heading text-2xl font-semibold tracking-tight">{title}</h2>
      {children}
    </section>
  );
}

export function About() {
  const language = usePageLanguage();
  return (
    <Page narrow>
      <PageTitle title={text("aboutTitle", language)} lead={text("aboutLead", language)} />

      <section className="flex gap-3 rounded-xl border border-destructive/40 p-5">
        <ShieldAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-destructive" />
        <div className="flex flex-col gap-1">
          <h2 className="font-heading font-semibold text-destructive">{text("privacy", language)}</h2>
          <p>{text("privacyMore", language)}</p>
        </div>
      </section>

      <Part title={text("documents", language)}>
        <ul className="border-t" lang="en">
          {[...BANKS, RULES].map(({ code, short, document }) => (
            <li key={code} className="grid grid-cols-[5rem_1fr] items-center gap-4 border-b py-3">
              <BankMark bank={code} />
              <span className="flex flex-col">
                <span className="font-semibold">{short}</span>
                <span className="text-muted-foreground">{document}</span>
              </span>
            </li>
          ))}
        </ul>
        <p>{text("documentsMore", language)}</p>
      </Part>

      <Part title={text("how", language)}>
        <ol className="flex list-decimal flex-col gap-2 pl-5 marker:text-muted-foreground">
          {(["how1", "how2", "how3"] as const).map((key) => (
            <li key={key} className="pl-1">{text(key, language)}</li>
          ))}
        </ol>
      </Part>

      <Part title={text("limits", language)}>
        <ul className="flex list-disc flex-col gap-2 pl-5 marker:text-muted-foreground">
          {(["limit1", "limit2", "limit3", "limit4"] as const).map((key) => (
            <li key={key} className="pl-1">{text(key, language)}</li>
          ))}
        </ul>
      </Part>
    </Page>
  );
}
