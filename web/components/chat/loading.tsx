import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

export function Loading({ language }: { language: Language }) {
  return <p className="animate-pulse text-muted-foreground motion-reduce:animate-none">{text("loading", language)}</p>;
}
