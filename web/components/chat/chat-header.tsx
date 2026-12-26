import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

export function ChatHeader({ language, disabled, onNew }: { language: Language; disabled: boolean; onNew: () => void }) {
  return (
    <div className="mx-auto flex w-full max-w-4xl items-center justify-between px-4 py-3 sm:px-6">
      <h1 className="font-heading text-xl font-semibold tracking-tight">{text("start", language)}</h1>
      <Button variant="outline" className="h-9" onClick={onNew} disabled={disabled}>
        <Plus aria-hidden />
        {text("newChat", language)}
      </Button>
    </div>
  );
}
