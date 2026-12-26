"use client";

import { useEffect, useRef } from "react";
import { AnswerView } from "@/components/answer/answer-view";
import { Examples } from "@/components/examples";
import { text } from "@/lib/text";
import type { ChatMessage, Language } from "@/lib/types";
import { Loading } from "./loading";
import { Notice } from "./notice";
import { VisitorMessage } from "./visitor-message";

type Props = { messages: ChatMessage[]; loading: boolean; language: Language; onAsk: (question: string) => void };

export function MessageList({ messages, loading, language, onAsk }: Props) {
  const list = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // The last question goes to the top, with its answer below it: a long answer is read from its beginning
    list.current?.querySelector(":scope > [data-question]:nth-last-child(1 of [data-question])")?.scrollIntoView({ block: "start" });
  }, [messages, loading]);

  return (
    <div className="min-h-0 flex-1 overflow-y-auto border-t">
      <div className="mx-auto w-full max-w-4xl px-4 py-6 sm:px-6">
        {!messages.length && (
          <div className="flex flex-col gap-6">
            <p className="max-w-prose text-lg text-muted-foreground">{text("welcome", language)}</p>
            <Examples heading="h2" disabled={loading} onAsk={onAsk} />
          </div>
        )}
        <div ref={list} className="flex flex-col gap-3" role="log" aria-live="polite" aria-busy={loading}>
          {messages.map((message, n) => {
            if (message.from === "visitor") return <VisitorMessage key={n} language={language}>{message.text}</VisitorMessage>;
            if (message.from === "error") return <Notice key={n} bad>{message.message[language]}</Notice>;
            return <AnswerView key={n} answer={message.answer} />;
          })}
          {loading && <Loading language={language} />}
        </div>
      </div>
    </div>
  );
}
