"use client";

import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";

const SECONDS = 0.7;
const NUMBER = /\d[\d,]*(?:\.\d+)?/g;

/** A text of the API whose amounts count up when it comes, for example "PKR 1,542". It ends with exactly that text, and stands there at once if the
    visitor wants less motion. */
export function Count({ children, className }: { children: string; className?: string }) {
  const place = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const span = place.current!;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let frame = 0;
    const from = performance.now();
    const next = (now: number) => {
      const part = Math.min(Math.max(now - from, 0) / 1000 / SECONDS, 1);
      const reached = 1 - (1 - part) ** 3;
      span.textContent = part < 1 ? children.replace(NUMBER, (end) => Math.round(Number(end.replaceAll(",", "")) * reached).toLocaleString("en-US")) : children;
      if (part < 1) frame = requestAnimationFrame(next);
    };
    frame = requestAnimationFrame(next);
    return () => {
      cancelAnimationFrame(frame);
      span.textContent = children;
    };
  }, [children]);

  // All letters are equally wide, so nothing moves while it counts
  return <span ref={place} className={cn("figure inline-block", className)} style={{ minWidth: `min(100%, ${children.length}ch)` }}>{children}</span>;
}
