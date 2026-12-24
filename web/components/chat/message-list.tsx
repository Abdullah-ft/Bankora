"use client";

import { useEffect, useRef } from "react";
import { AnswerView } from "@/components/answer/answer-view";
import { text } from "@/lib/text";
import type { ChatMessage, Language } from "@/lib/types";
import { Loading } from "./loading";
import { Notice } from "./notice";
import { VisitorMessage } from "./visitor-message";

type Props = { messages: ChatMessage[]; loading: boolean; language: Language };

export function MessageList({ messages, loading, language }: Props) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages, loading]);

  return (
    <main className="min-h-0 flex-1 overflow-y-auto p-3">
      <div className="flex flex-col gap-4" role="log" aria-live="polite" aria-busy={loading}>
        {!messages.length && <p className="text-muted-foreground">{text("welcome", language)}</p>}
        {messages.map((message, n) => {
          if (message.from === "visitor") return <VisitorMessage key={n}>{message.text}</VisitorMessage>;
          if (message.from === "error") return <Notice key={n} bad>{message.message[language]}</Notice>;
          return <AnswerView key={n} answer={message.answer} />;
        })}
        {loading && <Loading language={language} />}
      </div>
      <div ref={end} />
    </main>
  );
}
