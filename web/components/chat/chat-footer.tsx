import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

export function ChatFooter({ language }: { language: Language }) {
  return (
    <footer className="px-3 pb-3 text-center text-xs text-muted-foreground">
      {text("valid", language)} {text("confirm", language)}
    </footer>
  );
}
