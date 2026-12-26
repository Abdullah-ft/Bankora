import type { ReactNode } from "react";
import type { DrawingName } from "@/components/scene/drawings";
import { Scene } from "@/components/scene/scene";

/** The main part of a page: the same width, sides and distances everywhere, and its own moving background behind the title */
export function Page({ children, scene }: { children: ReactNode; scene: DrawingName }) {
  return (
    <main className="relative isolate w-full flex-1">
      <Scene name={scene} className="h-[25rem]" />
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-10 px-4 py-10 sm:px-6 sm:py-16">{children}</div>
    </main>
  );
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
