import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

/** Three dots in the colours of the logo, with words beside them */
export function Loading({ language }: { language: Language }) {
  return (
    <p className="flex items-center gap-3 text-muted-foreground">
      <span aria-hidden className="flex gap-1">
        {["bg-primary", "bg-primary", "bg-highlight"].map((color, n) => (
          <span key={n} style={{ animationDelay: `${n * 160}ms` }} className={`size-2 animate-bounce rounded-full motion-reduce:animate-none ${color}`} />
        ))}
      </span>
      <span>{text("loading", language)}</span>
    </p>
  );
}

/** The outline of what is on its way, so that the page does not jump when it comes */
export function Outline({ lines = 5 }: { lines?: number }) {
  return (
    <div aria-hidden className="panel flex flex-col gap-4 p-5">
      <span className="h-5 w-48 max-w-full animate-pulse rounded bg-muted motion-reduce:animate-none" />
      {Array.from({ length: lines }, (_, n) => (
        <span key={n} className="flex items-center gap-4 border-t pt-4">
          <span className="h-9 w-20 animate-pulse rounded-md bg-muted motion-reduce:animate-none" />
          <span className="h-4 flex-1 animate-pulse rounded bg-muted motion-reduce:animate-none" />
          <span className="h-4 w-16 animate-pulse rounded bg-muted motion-reduce:animate-none" />
        </span>
      ))}
    </div>
  );
}
