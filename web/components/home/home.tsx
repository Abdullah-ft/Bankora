"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { SbpMark } from "@/components/bank-mark";
import { Examples } from "@/components/examples";
import { buttonVariants } from "@/components/ui/button";
import { askNext } from "@/lib/examples";
import { usePageLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import { cn } from "@/lib/utils";
import { Dots } from "./dots";
import { FiveReceipts } from "./five-receipts";

const TICKETS = [
  { path: "/calculator", name: "yearlyCost", more: "toolYearMore" },
  { path: "/international", name: "cardAbroad", more: "toolAbroadMore" },
] as const;
const STEPS = [["work1", "work1More"], ["work2", "work2More"], ["work3", "work3More"]] as const;

export function Home() {
  const language = usePageLanguage();
  const router = useRouter();

  function ask(question: string) {
    askNext(question);
    router.push("/chat");
  }

  return (
    <main className="flex w-full flex-1 flex-col">
      {/* Always dark: the class sets the colours of the dark theme for this part. Its lower edge is torn over the next part. */}
      <section className="dark torn relative z-10 -mb-3 overflow-hidden bg-hero text-foreground">
        <div className="mx-auto grid max-w-6xl gap-x-8 px-4 pt-10 pb-16 sm:px-6 md:min-h-[37rem] md:grid-cols-[1.7fr_1fr] md:pt-16 md:pb-24">
          <div data-words className="relative flex flex-col items-start gap-6 self-end">
            <h1 className="font-heading text-[2.1rem] leading-[1.12] font-extrabold tracking-tighter sm:text-5xl sm:leading-[1.08] lg:text-[4.1rem]">
              {text("headline", language)} <span className="text-primary">{text("headlineMarked", language)}</span>
            </h1>
            <p className="max-w-lg text-lg text-pretty text-hero-soft">{text("lead", language)}</p>
            <div className="flex flex-wrap items-center gap-x-7 gap-y-3">
              <Link href="/chat" className={cn(buttonVariants({ size: "xl" }))}>
                {text("start", language)}
                <ArrowRight aria-hidden />
              </Link>
              <Link href="/calculator" className="focus-line flex min-h-11 items-center font-medium underline decoration-primary decoration-dotted decoration-2 underline-offset-8 hover:decoration-solid">
                {text("openCalculator", language)}
              </Link>
            </div>
          </div>
          <Dots className="h-60 w-full max-md:mt-10 sm:h-72 md:mt-2 md:h-88 md:self-start" />
        </div>
      </section>

      <FiveReceipts />

      <section aria-labelledby="ask" className="mx-auto grid w-full max-w-6xl gap-x-14 gap-y-10 px-4 pt-14 sm:px-6 sm:pt-24 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex min-w-0 flex-col gap-6">
          <div className="flex max-w-prose flex-col gap-3">
            <h2 id="ask" className="section-title">{text("toolChat", language)}</h2>
            <p className="text-lg text-muted-foreground">{text("toolChatMore", language)} {text("examplesMore", language)}</p>
          </div>
          <Examples className="reveal" onAsk={ask} />
        </div>
        <div className="flex flex-col gap-8 self-start lg:sticky lg:top-36 lg:mt-24">
          {TICKETS.map(({ path, name, more }) => (
            <Link key={path} href={path} className="paper-shadow focus-line group reveal flex rounded-sm lg:odd:ml-10">
              <span className="flex flex-1 flex-col gap-2 bg-paper p-5">
                <span className="font-heading text-lg leading-snug font-bold">{text(name, language)}</span>
                <span className="text-muted-foreground">{text(more, language)}</span>
              </span>
              <span aria-hidden className="perforation-y shrink-0 bg-paper transition-opacity group-hover:opacity-0" />
              {/* The stub comes off a little */}
              <span className="flex w-14 shrink-0 origin-bottom-left items-center justify-center bg-paper transition-[translate,rotate,background-color,color] duration-200 group-hover:translate-x-1.5 group-hover:rotate-3 group-hover:bg-primary group-hover:text-primary-foreground">
                <ArrowRight aria-hidden className="size-5" />
              </span>
            </Link>
          ))}
          <p className="flex items-center gap-5 pt-4">
            <SbpMark className="size-24" />
            <span className="max-w-sm">{text("rulesFrom", language)}</span>
          </p>
        </div>
      </section>

      <section aria-labelledby="works" className="mx-auto grid w-full max-w-6xl gap-x-14 gap-y-8 px-4 py-14 sm:px-6 sm:py-24 md:grid-cols-[18rem_minmax(0,1fr)]">
        <h2 id="works" className="section-title self-start md:sticky md:top-36">{text("works", language)}</h2>
        <ol className="border-t-2 border-foreground">
          {STEPS.map(([name, more], n) => (
            <li key={name} className="reveal grid grid-cols-[3rem_minmax(0,1fr)] gap-x-4 gap-y-1 border-b-2 border-dotted py-6 sm:grid-cols-[4rem_14rem_minmax(0,1fr)]">
              <span aria-hidden className="figure text-xl leading-7 font-bold text-primary">{n + 1}</span>
              <h3 className="text-lg font-semibold">{text(name, language)}</h3>
              <p className="text-muted-foreground max-sm:col-start-2">{text(more, language)}</p>
            </li>
          ))}
        </ol>
      </section>
    </main>
  );
}
