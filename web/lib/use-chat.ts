"use client";

import { useEffect, useRef, useState } from "react";
import { both } from "./text";
import type { Answer, ChatMessage, Failure, Language } from "./types";

const STORE = "bankora-messages"; // the messages stay when the page is loaded again, until the tab is closed

async function post(path: string, body: object): Promise<Answer | Failure> {
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await response.json().catch(() => null); // not JSON: an error page
    if (data && (response.ok || data.message?.en)) return data;
  } catch {
    return { error: "offline", message: both("offline") };
  }
  return { error: "error", message: both("badAnswer") };
}

function stored(): ChatMessage[] {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORE) ?? "[]");
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

/** The messages of this tab, and what the visitor can do with them. */
export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const ready = useRef(false);

  useEffect(() => {
    if (ready.current) sessionStorage.setItem(STORE, JSON.stringify(messages));
  }, [messages]);

  useEffect(() => {
    ready.current = true;
    const saved = stored();
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the server does not know what is stored in the browser
    if (saved.length) setMessages(saved);
  }, []);

  async function send(text: string) {
    setLoading(true);
    setMessages((old) => [...old, { from: "visitor", text }]);
    const got = await post("/api/chat", { message: text });
    setMessages((old) => [...old, "error" in got ? { from: "error", message: got.message } : { from: "bankora", answer: got }]);
    setLoading(false);
  }

  async function startNew() {
    setLoading(true);
    const got = await post("/api/chat/new", {});
    setMessages("error" in got ? [{ from: "error", message: got.message }] : []);
    setLoading(false);
  }

  // The page speaks the language of the last answer
  const last = messages.findLast((m) => m.from === "bankora");
  const language: Language = last ? last.answer.language : "en";
  return { messages, loading, language, send, startNew };
}
