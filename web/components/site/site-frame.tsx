"use client";

import { usePathname } from "next/navigation";
import { useLayoutEffect, type ReactNode } from "react";
import { restoreAgain } from "@/lib/preferences";
import { cn } from "@/lib/utils";
import { SiteHeader } from "./site-header";

/** The top of the site and the page below it. The chat fills the window; other pages are as long as their text. */
export function SiteFrame({ children }: { children: ReactNode }) {
  const path = usePathname();
  useLayoutEffect(restoreAgain, []);
  return (
    <div className={cn("flex flex-col", path === "/chat" ? "h-dvh" : "min-h-dvh")}>
      <SiteHeader path={path} />
      {children}
    </div>
  );
}
