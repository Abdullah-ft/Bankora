import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

/** The question stands above its answer like a heading, not in a speech bubble. */
export function VisitorMessage({ children, language }: { children: string; language: Language }) {
  return (
    <div data-question className="mt-4 scroll-mt-4 border-l-4 border-primary pl-3 first:mt-0">
      <p className="text-xs font-medium text-muted-foreground">{text("you", language)}</p>
      <p className="text-lg font-semibold break-words whitespace-pre-wrap">{children}</p>
    </div>
  );
}
