"use client";

import { useChat } from "@/lib/use-chat";
import { ChatFooter } from "./chat-footer";
import { ChatHeader } from "./chat-header";
import { ChatInput } from "./chat-input";
import { MessageList } from "./message-list";

export function Chat() {
  const { messages, loading, language, send, startNew } = useChat();
  return (
    <div className="mx-auto flex min-h-0 w-full max-w-4xl flex-1 flex-col">
      <ChatHeader language={language} disabled={loading} onNew={startNew} />
      <MessageList messages={messages} loading={loading} language={language} />
      <ChatInput language={language} disabled={loading} onSend={send} />
      <ChatFooter language={language} />
    </div>
  );
}
