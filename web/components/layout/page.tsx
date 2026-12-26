import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** The main part of a page: the same width, sides and distances everywhere */
export function Page({ children, narrow = false }: { children: ReactNode; narrow?: boolean }) {
  return <main className={cn("mx-auto flex w-full flex-1 flex-col gap-8 px-4 py-10 sm:px-6 sm:py-14", narrow ? "max-w-3xl" : "max-w-6xl")}>{children}</main>;
}

/** The title of a page and what it is about */
export function PageTitle({ title, lead, children }: { title: string; lead: string; children?: ReactNode }) {
  return (
    <div className="flex max-w-prose flex-col gap-3">
      <h1 className="page-title">{title}</h1>
      <p className="text-lg text-muted-foreground">{lead}</p>
      {children}
    </div>
  );
}
