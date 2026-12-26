"use client";

import { Scene } from "@/components/scene/scene";
import { usePageLanguage } from "@/lib/preferences";
import { useChat } from "@/lib/use-chat";
import { ChatHeader } from "./chat-header";
import { ChatInput } from "./chat-input";
import { MessageList } from "./message-list";

export function Chat() {
  const { messages, loading, send, startNew } = useChat();
  const language = usePageLanguage();
  return (
    <main className="relative isolate flex min-h-0 flex-1 flex-col">
      <Scene name="waves" className="bottom-0 [--fade:100%]" />
      <ChatHeader language={language} disabled={loading || !messages.length} onNew={startNew} />
      <MessageList messages={messages} loading={loading} language={language} onAsk={send} />
      <ChatInput language={language} disabled={loading} onSend={send} />
    </main>
  );
}
