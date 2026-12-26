"use client";

import { ArrowRight, Calculator, Globe, MessageSquareText } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";
import { BankMark } from "@/components/bank-mark";
import { Examples } from "@/components/examples";
import { buttonVariants } from "@/components/ui/button";
import { BANKS } from "@/lib/documents";
import { askNext } from "@/lib/examples";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import { Dots } from "./dots";

const TOOLS = [
  { path: "/chat", icon: MessageSquareText, name: "toolChat", more: "toolChatMore" },
  { path: "/calculator", icon: Calculator, name: "yearlyCost", more: "toolYearMore" },
  { path: "/calculator/abroad", icon: Globe, name: "cardAbroad", more: "toolAbroadMore" },
] as const;
const STEPS = [["work1", "work1More"], ["work2", "work2More"], ["work3", "work3More"]] as const;

function Section({ id, title, lead, children }: { id: string; title: string; lead?: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="flex flex-col gap-6">
      <div className="flex max-w-prose flex-col gap-2">
        <h2 id={id} className="section-title">{title}</h2>
        {lead && <p className="text-muted-foreground">{lead}</p>}
      </div>
      {children}
    </section>
  );
}

export function Home() {
  const language = usePageLanguage();
  const router = useRouter();

  function ask(question: string) {
    askNext(question);
    router.push("/chat");
  }

  return (
    <main className="flex w-full flex-1 flex-col">
      {/* Always dark: the class sets the colours of the dark theme for this part */}
      <section className="dark relative overflow-hidden bg-hero text-foreground">
        <div className="mx-auto grid max-w-6xl items-center gap-x-12 gap-y-10 px-4 pt-14 pb-12 sm:px-6 md:min-h-[34rem] md:grid-cols-[1.35fr_1fr] md:py-20">
          <Dots className="h-52 w-full max-md:order-last sm:h-64 md:h-80 lg:h-96" />
          <div className="relative flex flex-col items-start gap-6 md:order-first">
            <h1 className="font-heading text-[2.6rem] leading-[1.08] font-semibold tracking-tight text-balance sm:text-6xl lg:text-7xl">
              {text("headline", language)} <span className="text-primary">{text("headlineMarked", language)}</span>
            </h1>
            <p className="max-w-xl text-lg text-pretty text-hero-soft">{text("lead", language)}</p>
            <div className="flex flex-wrap gap-3 max-sm:w-full max-sm:flex-col">
              <Link href="/chat" className={buttonVariants({ size: "xl" })}>
                {text("start", language)}
                <ArrowRight aria-hidden />
              </Link>
              <Link href="/calculator" className={buttonVariants({ size: "xl", variant: "outline" })}>{text("openCalculator", language)}</Link>
            </div>
          </div>
        </div>
      </section>

      <div className="mx-auto flex w-full max-w-6xl flex-col gap-16 px-4 py-14 sm:gap-24 sm:px-6 sm:py-20">
        <Section id="banks" title={text("banks", language)} lead={text("banksMore", language)}>
          <ul className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-5">
            {BANKS.map((bank) => (
              <li key={bank.code} className="panel reveal flex flex-col gap-3 p-3 max-md:last:col-span-2">
                <BankMark bank={bank.code} name={bank.short} large />
                <span className="px-1 pb-1 text-center font-medium">{bank.name}</span>
              </li>
            ))}
          </ul>
          <p className="text-sm text-muted-foreground">{text("notAffiliated", language)}</p>
        </Section>

        <Section id="tools" title={text("tools", language)}>
          <ul className="grid gap-4 md:grid-cols-3">
            {TOOLS.map(({ path, icon: Icon, name, more }) => (
              <li key={path} className="reveal flex">
                <Link href={path} className="panel lift focus-line group flex w-full flex-col gap-3 p-6">
                  <Icon aria-hidden className="size-7 text-primary" strokeWidth={1.75} />
                  <span className="flex items-center gap-2 font-heading text-lg font-semibold">
                    {text(name, language)}
                    <ArrowRight aria-hidden className="size-4 text-primary transition-transform group-hover:translate-x-1" />
                  </span>
                  <span className="text-muted-foreground">{text(more, language)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Section>

        <Section id="works" title={text("works", language)}>
          <ol className="grid gap-x-8 gap-y-8 md:grid-cols-3">
            {STEPS.map(([name, more], n) => (
              <li key={name} className="reveal flex flex-col gap-2 border-t-4 border-receipt-line pt-4">
                <span aria-hidden className="font-heading text-3xl font-semibold text-primary tabular-nums">{n + 1}</span>
                <h3 className="font-heading text-lg font-semibold">{text(name, language)}</h3>
                <p className="text-muted-foreground">{text(more, language)}</p>
              </li>
            ))}
          </ol>
        </Section>

        <Section id="examples" title={text("examples", language)} lead={text("examplesMore", language)}>
          <Examples onAsk={ask} />
        </Section>
      </div>
    </main>
  );
}
