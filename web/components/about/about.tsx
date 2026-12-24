"use client";

import { ShieldAlert } from "lucide-react";
import type { ReactNode } from "react";
import { BANKS, RULES } from "@/lib/documents";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="font-heading text-xl font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export function About() {
  const language = usePageLanguage();
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-10 px-4 py-10 sm:px-6 sm:py-14">
      <div className="flex flex-col gap-3">
        <h1 className="font-heading text-3xl font-semibold sm:text-4xl">{text("aboutTitle", language)}</h1>
        <p className="text-lg text-muted-foreground">{text("aboutLead", language)}</p>
      </div>

      <section className="flex gap-3 rounded-lg border border-destructive/40 p-4">
        <ShieldAlert aria-hidden className="mt-0.5 size-5 shrink-0 text-destructive" />
        <div className="flex flex-col gap-1">
          <h2 className="font-heading font-semibold text-destructive">{text("privacy", language)}</h2>
          <p>{text("privacyMore", language)}</p>
        </div>
      </section>

      <Part title={text("documents", language)}>
        <ul className="border-t" lang="en">
          {[...BANKS, RULES].map(({ short, document }) => (
            <li key={short} className="grid grid-cols-[5rem_1fr] gap-3 border-b py-3">
              <span className="font-semibold">{short}</span>
              <span className="text-muted-foreground">{document}</span>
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
    </main>
  );
}
