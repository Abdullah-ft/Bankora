import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

/** The question stands above its answer like a heading, not in a speech bubble. */
export function VisitorMessage({ children, language }: { children: string; language: Language }) {
  return (
    <div data-question className="mt-8 max-w-3xl scroll-mt-4 self-end border-r-4 border-highlight pr-4 text-right first:mt-2">
      <p className="text-xs font-medium text-muted-foreground">{text("you", language)}</p>
      <p className="ml-auto w-fit text-left text-lg font-semibold break-words sm:text-xl whitespace-pre-wrap">{children}</p>
    </div>
  );
}
