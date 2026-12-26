import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

/** A piece of paper with torn edges above and below. The outer part has the shadow, because the edge would cut it off. */
export function Receipt({ children, className, ...rest }: ComponentProps<"div">) {
  return (
    <div className="paper-shadow min-w-0" {...rest}>
      <div className={cn("paper @container flex flex-col gap-4 px-4 py-8 sm:px-7 sm:py-10", className)}>{children}</div>
    </div>
  );
}

/** Where a receipt is torn: a line of holes */
export function Perforation({ className }: { className?: string }) {
  return <hr aria-hidden className={cn("perforation", className)} />;
}

/** One line of a receipt: what it is, dots, and the amount */
export function Line({ label, children, className }: { label: ReactNode; children: ReactNode; className?: string }) {
  return (
    <p className={cn("flex items-baseline gap-2", className)}>
      <span>{label}</span>
      <span aria-hidden className="min-w-4 flex-1 border-b-2 border-dotted border-current opacity-30" />
      <span className="figure text-right">{children}</span>
    </p>
  );
}

/** A mark in ink, slightly turned, as if somebody had stamped the receipt */
export function Stamp({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("stamp", className)}>{children}</span>;
}
