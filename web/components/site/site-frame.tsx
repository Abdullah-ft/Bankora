"use client";

import { usePathname } from "next/navigation";
import { useLayoutEffect, ViewTransition, type ReactNode } from "react";
import { restoreAgain } from "@/lib/preferences";
import { cn } from "@/lib/utils";
import { BottomMenu } from "./menu";
import { SiteFooter } from "./site-footer";
import { SiteHeader } from "./site-header";

/** The top of the site and the page below it. On a phone the menu is at the bottom. The chat fills the window; other pages are as long as their text and end with the footer. */
export function SiteFrame({ children }: { children: ReactNode }) {
  const path = usePathname();
  useLayoutEffect(restoreAgain, []);
  return (
    <div className={cn("flex flex-col", path === "/chat" ? "h-dvh" : "min-h-dvh")}>
      <SiteHeader path={path} />
      <ViewTransition default="none" enter="page" exit="page" update="page">{children}</ViewTransition>
      {path !== "/chat" && <SiteFooter />}
      <BottomMenu path={path} />
    </div>
  );
}
