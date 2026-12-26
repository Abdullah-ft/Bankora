import { useEffect, useRef } from "react";

const seen = new WeakSet<object>();

/** Brings a new result into view and tells screen readers of it. Not again when the visitor comes back to its tab. */
export function useArrive<Element extends HTMLElement>(result: object) {
  const top = useRef<Element>(null);
  const first = useRef(result);
  useEffect(() => {
    if (seen.has(first.current)) return;
    seen.add(first.current);
    top.current?.scrollIntoView({ block: "start" });
    top.current?.focus({ preventScroll: true });
  }, []);
  return top;
}
