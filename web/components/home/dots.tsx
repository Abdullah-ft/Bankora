"use client";

import { useEffect, useRef } from "react";

// The mark of the Bankora logo (public/logo-mark.svg, 202 x 213). The dots take their places from it.
const SIZE = { width: 202, height: 213 };
const RECEIPT =
  "M0 27A27 27 0 0 1 27 0L148 0A54 54 0 0 1 172.6 102.1A54 54 0 0 1 202 150.5L202 201.2A11 11 0 0 1 183.2 208.9L166.6 192.2A8 8 0 0 0 155.3 192.1L136.4 210.6A8 8 0 0 1 125.1 210.5L106.8 192.1A8 8 0 0 0 95.5 192.1L77.2 210.4A8 8 0 0 1 65.9 210.4L47.7 192.2A8 8 0 0 0 36.3 192.2L18.8 209.7A11 11 0 0 1 0 201.9Z";
const LINES = [[30, 50.5, 123.2, 21], [30, 93.1, 77, 20.8], [30, 135.8, 123.2, 21.1]];
const ORANGE = { x: 139.3, y: 103.5, r: 17.8 };
const COLORS = { receipt: "#17917f", line: "#5eead4", orange: "#ff9800", loose: "#2dd4bf" };
const STEP = 6.6; // the distance between two dots of the mark, in units of the logo
const PRINT_SECONDS = 7; // so often a new line of light runs down the receipt, as if it were printed again
const REACH = 90; // how near the mouse must be to push a dot, in pixels

type Color = keyof typeof COLORS;
type Dot = { u: number; v: number; color: Color; x: number; y: number; phase: number };
type Loose = { x: number; y: number; dx: number; dy: number; size: number; color: Color; phase: number };

/** One dot for each place of a grid that lies on the mark */
function dotsOfMark(random: () => number): Dot[] {
  const context = document.createElement("canvas").getContext("2d");
  if (!context) return [];
  const receipt = new Path2D(RECEIPT);
  const dots: Dot[] = [];
  for (let row = 0, v = STEP / 2; v < SIZE.height; v += STEP * 0.87, row++) {
    for (let u = row % 2 ? STEP : STEP / 2; u < SIZE.width; u += STEP) {
      if (!context.isPointInPath(receipt, u, v)) continue;
      const orange = Math.hypot(u - ORANGE.x, v - ORANGE.y) < ORANGE.r;
      const line = LINES.some(([x, y, width, height]) => u > x && u < x + width && v > y && v < y + height);
      dots.push({ u, v, color: orange ? "orange" : line ? "line" : "receipt", x: random(), y: random(), phase: random() * 6.28 });
    }
  }
  return dots;
}

/** Draws on the canvas until stop() is called. The dots fly together and form the mark in the place of "spot". */
function start(canvas: HTMLCanvasElement, spot: HTMLElement) {
  const context = canvas.getContext("2d");
  if (!context) return () => {};
  const area = canvas.closest("section")!; // the canvas fills it
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const mark = dotsOfMark(Math.random);
  let loose: Loose[] = [];
  let width = 0, height = 0, place = { x: 0, y: 0, scale: 1 };
  let frame = 0, last = 0, time = 0, inView = true, placed = false;
  let mouse: { x: number; y: number } | null = null;

  function measure() {
    const [outer, inner] = [area.getBoundingClientRect(), spot.getBoundingClientRect()];
    const sharp = Math.min(devicePixelRatio || 1, 2);
    const old = { width, height };
    width = outer.width;
    height = outer.height;
    canvas.width = Math.round(width * sharp);
    canvas.height = Math.round(height * sharp);
    context!.setTransform(sharp, 0, 0, sharp, 0, 0);
    const scale = Math.min(inner.width / SIZE.width, inner.height / SIZE.height);
    place = { scale, x: inner.left - outer.left + (inner.width - SIZE.width * scale) / 2, y: inner.top - outer.top + (inner.height - SIZE.height * scale) / 2 };
    if (!placed) {
      placed = true;
      for (const dot of mark) [dot.x, dot.y] = [dot.x * width, dot.y * height];
    }
    if (Math.abs(old.width - width) > 1) {
      loose = Array.from({ length: Math.min(90, Math.round((width * height) / 9000)) }, (_, n) => ({
        x: Math.random() * width, y: Math.random() * height, dx: (Math.random() - 0.5) * 9, dy: -2 - Math.random() * 7,
        size: 0.8 + Math.random() * 1.1, color: n % 9 ? "loose" : "orange", phase: Math.random() * 6.28,
      }));
    }
  }

  function draw(seconds: number, still: boolean) {
    const c = context!;
    c.clearRect(0, 0, width, height);
    for (const dot of loose) {
      if (!still) {
        dot.x = (dot.x + dot.dx * seconds + width) % width;
        dot.y = (dot.y + dot.dy * seconds + height) % height;
      }
      c.globalAlpha = 0.22 + 0.14 * Math.sin(time * 0.8 + dot.phase);
      c.fillStyle = COLORS[dot.color];
      c.beginPath();
      c.arc(dot.x, dot.y, dot.size, 0, 6.284);
      c.fill();
    }
    const light = ((time % PRINT_SECONDS) / PRINT_SECONDS) * SIZE.height * 1.9 - 30;
    const pull = still ? 1 : 1 - Math.exp(-seconds * 3.2);
    const radius = STEP * place.scale * 0.3;
    for (const color of ["receipt", "line", "orange"] as const) {
      c.fillStyle = COLORS[color];
      for (const near of [false, true]) { // two groups: the dots in the light, and all the others
        c.globalAlpha = near ? 1 : color === "receipt" ? 0.72 : 0.95;
        c.beginPath();
        for (const dot of mark) {
          if (dot.color !== color) continue;
          const lit = !still && Math.abs(dot.v - light) < 9;
          if (lit !== near) continue;
          let toX = place.x + dot.u * place.scale;
          let toY = place.y + dot.v * place.scale;
          if (!still) {
            toX += Math.sin(time * 0.9 + dot.phase) * 1.3;
            toY += Math.cos(time * 0.7 + dot.phase) * 1.3;
            const away = mouse ? Math.hypot(toX - mouse.x, toY - mouse.y) : REACH;
            if (mouse && away < REACH) {
              const push = ((REACH - away) / REACH) * 34;
              toX += ((toX - mouse.x) / (away || 1)) * push;
              toY += ((toY - mouse.y) / (away || 1)) * push;
            }
          }
          dot.x += (toX - dot.x) * pull;
          dot.y += (toY - dot.y) * pull;
          const size = lit ? radius * 1.35 : radius;
          c.moveTo(dot.x + size, dot.y);
          c.arc(dot.x, dot.y, size, 0, 6.284);
        }
        c.fill();
      }
    }
    c.globalAlpha = 1;
  }

  function next(now: number) {
    const seconds = Math.min((now - last) / 1000, 0.05);
    last = now;
    time += seconds;
    draw(seconds, false);
    frame = requestAnimationFrame(next);
  }

  /** Moves, stands still or stops, after anything that decides it has changed */
  function decide() {
    cancelAnimationFrame(frame);
    if (calm.matches) {
      draw(0, true);
      canvas.dataset.dots = "still";
    } else if (document.hidden || !inView) {
      canvas.dataset.dots = "stopped";
    } else {
      last = performance.now();
      frame = requestAnimationFrame(next);
      canvas.dataset.dots = "moving";
    }
  }

  const follow = (event: PointerEvent) => {
    if (event.pointerType !== "mouse") return;
    const box = area.getBoundingClientRect();
    mouse = { x: event.clientX - box.left, y: event.clientY - box.top };
  };
  const leave = () => (mouse = null);
  const size = new ResizeObserver(() => {
    measure();
    if (canvas.dataset.dots !== "moving") draw(0, true);
  });
  const view = new IntersectionObserver(([entry]) => {
    inView = entry.isIntersecting;
    decide();
  });
  measure();
  decide();
  size.observe(area);
  view.observe(area);
  calm.addEventListener("change", decide);
  document.addEventListener("visibilitychange", decide);
  area.addEventListener("pointermove", follow);
  area.addEventListener("pointerleave", leave);
  return () => {
    cancelAnimationFrame(frame);
    size.disconnect();
    view.disconnect();
    calm.removeEventListener("change", decide);
    document.removeEventListener("visibilitychange", decide);
    area.removeEventListener("pointermove", follow);
    area.removeEventListener("pointerleave", leave);
  };
}

/** The background of the <section> around it: loose dots, and dots that form the mark of the logo in its empty place */
export function Dots({ className }: { className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const spot = useRef<HTMLDivElement>(null);
  useEffect(() => start(canvas.current!, spot.current!), []);
  return (
    <>
      <canvas ref={canvas} data-dots="stopped" aria-hidden className="pointer-events-none absolute inset-0 size-full" />
      <div ref={spot} aria-hidden className={className} />
    </>
  );
}
