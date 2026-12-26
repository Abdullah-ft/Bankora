"use client";

import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import { DRAWINGS, type DrawingName } from "./drawings";
import { play } from "./play";

/** The moving background of a page, behind its first part. It fades out towards the words at the left and towards the forms and tables below. */
export function Scene({ name, className }: { name: DrawingName; className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => play(canvas.current!, { area: canvas.current!.parentElement!, perSecond: 30, draw: DRAWINGS[name]() }), [name]);
  return (
    <div aria-hidden className={cn("scene pointer-events-none absolute inset-x-0 top-0 -z-10 overflow-hidden text-primary", className)}>
      <canvas ref={canvas} data-scene="stopped" data-name={name} className="absolute inset-0 size-full" />
    </div>
  );
}
