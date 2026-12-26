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
    <div className="bg-background">
      <hr aria-hidden className="perforation" />
      <form
        className="mx-auto flex w-full max-w-5xl items-end gap-2 px-4 pt-3 pb-2 sm:px-6"
        onSubmit={(event) => {
          event.preventDefault();
          send();
        }}
      >
        <Textarea
          aria-label={text("placeholder", language)}
          placeholder={text("placeholder", language)}
          className="max-h-40 min-h-11 resize-none bg-card py-2.5 text-base md:text-base"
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
        <Button type="submit" size="xl" disabled={disabled || !value.trim()}>
          {text("send", language)}
        </Button>
      </form>
      <p className="mx-auto w-full max-w-5xl px-4 pb-3 max-md:pb-2 text-xs text-muted-foreground sm:px-6">{text("notAffiliated", language)}</p>
    </div>
  );
}
