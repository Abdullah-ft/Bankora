import { Button } from "@/components/ui/button";
import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

export function ChatHeader({ language, disabled, onNew }: { language: Language; disabled: boolean; onNew: () => void }) {
  return (
    <header className="flex items-center justify-between border-b p-3">
      <h1 className="font-heading text-lg font-semibold">{text("title", language)}</h1>
      <Button variant="outline" onClick={onNew} disabled={disabled}>
        {text("newChat", language)}
      </Button>
    </header>
  );
}
