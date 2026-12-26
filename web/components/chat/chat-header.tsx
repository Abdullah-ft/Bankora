import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

export function ChatHeader({ language, disabled, onNew }: { language: Language; disabled: boolean; onNew: () => void }) {
  return (
    <div className="mx-auto flex w-full max-w-5xl items-center justify-between gap-4 px-4 pt-4 pb-3 sm:px-6 sm:pt-6">
      <h1 className="font-heading text-xl font-bold tracking-tight sm:text-3xl">{text("start", language)}</h1>
      <Button variant="outline" className="h-10" onClick={onNew} disabled={disabled}>
        <Plus aria-hidden />
        {text("newChat", language)}
      </Button>
    </div>
  );
}
