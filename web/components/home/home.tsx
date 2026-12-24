"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Examples } from "@/components/examples";
import { buttonVariants } from "@/components/ui/button";
import { BANKS } from "@/lib/documents";
import { askNext } from "@/lib/examples";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import { cn } from "@/lib/utils";
import { Receipt } from "./receipt";

export function Home() {
  const language = usePageLanguage();
  const router = useRouter();

  function ask(question: string) {
    askNext(question);
    router.push("/chat");
  }

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-14 px-4 py-10 sm:gap-20 sm:px-6 sm:py-16">
      <section className="grid items-center gap-10 md:grid-cols-[3fr_2fr] md:gap-14">
        <div className="flex flex-col items-start gap-5">
          <h1 className="font-heading text-4xl leading-tight font-semibold text-balance sm:text-5xl">
            {text("headline", language)}{" "}
            <span className="underline decoration-highlight decoration-4 underline-offset-8">{text("headlineMarked", language)}</span>
          </h1>
          <p className="max-w-prose text-lg text-muted-foreground">{text("lead", language)}</p>
          <Link href="/chat" className={cn(buttonVariants(), "h-11 px-5 text-base")}>
            {text("start", language)}
          </Link>
        </div>
        <Receipt />
      </section>

      <section className="flex flex-col gap-4">
        <h2 className="font-heading text-2xl font-semibold">{text("examples", language)}</h2>
        <p className="text-muted-foreground">{text("examplesMore", language)}</p>
        <Examples onAsk={ask} />
      </section>

      <section className="flex flex-col gap-4">
        <h2 className="font-heading text-2xl font-semibold">{text("banks", language)}</h2>
        <ul className="grid grid-cols-2 border-t sm:grid-cols-5">
          {BANKS.map((bank) => (
            <li key={bank.short} className="flex flex-col border-b py-3 pr-3 max-sm:last:col-span-2">
              <span className="font-semibold">{bank.short}</span>
              <span className="text-sm text-muted-foreground">{bank.name}</span>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
