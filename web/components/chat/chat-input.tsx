"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

const MAX_LENGTH = 1000; // the same limit as in the API

export function ChatInput({ language, disabled, onSend }: { language: Language; disabled: boolean; onSend: (text: string) => void }) {
  const [value, setValue] = useState("");

  function send() {
    if (disabled || !value.trim()) return;
    onSend(value.trim());
    setValue("");
  }

  return (
    <form
      className="flex items-end gap-2 border-t p-3"
      onSubmit={(event) => {
        event.preventDefault();
        send();
      }}
    >
      <Textarea
        aria-label={text("placeholder", language)}
        placeholder={text("placeholder", language)}
        className="max-h-40 min-h-10 text-base"
        rows={1}
        maxLength={MAX_LENGTH}
        value={value}
        onChange={(event) => setValue(event.target.value)}
        onKeyDown={(event) => {
          // Enter sends, Shift+Enter begins a new line
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            send();
          }
        }}
      />
      <Button type="submit" className="h-10" disabled={disabled || !value.trim()}>
        {text("send", language)}
      </Button>
    </form>
  );
}
