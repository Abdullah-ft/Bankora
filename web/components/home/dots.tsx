"use client";

import { useEffect, useRef } from "react";
import { play, type View } from "@/components/scene/play";

// The mark of the Bankora logo (public/logo-mark.svg, 202 x 213). The dots take their places from it.
const SIZE = { width: 202, height: 213 };
const RECEIPT =
  "M0 27A27 27 0 0 1 27 0L148 0A54 54 0 0 1 172.6 102.1A54 54 0 0 1 202 150.5L202 201.2A11 11 0 0 1 183.2 208.9L166.6 192.2A8 8 0 0 0 155.3 192.1L136.4 210.6A8 8 0 0 1 125.1 210.5L106.8 192.1A8 8 0 0 0 95.5 192.1L77.2 210.4A8 8 0 0 1 65.9 210.4L47.7 192.2A8 8 0 0 0 36.3 192.2L18.8 209.7A11 11 0 0 1 0 201.9Z";
const LINES = [{ from: 34, to: 149.2, y: 61 }, { from: 34, to: 103, y: 103.5 }, { from: 34, to: 149.2, y: 146.3 }]; // each is one row of dots
const ORANGE = { x: 134.5, y: 103.5, r: 13.8 };
const COLORS = { fill: "#1fa392", edge: "#2dd4bf", line: "#a7f3e6", orange: "#ff9800" };
const PARTS = ["fill", "edge", "line", "orange"] as const;
const EDGE = 4.6; // the distance between two dots on the edge of the mark, in units of the logo
const FILL = 7.4; // the same inside of it
const CLEAR = 6; // the free space between the edge or a line and the dots inside
const RADIUS = { edge: 1.2, line: 1.5, orange: 1.45, fill: 0.72 }; // of a dot, in units of the logo
const LEAST = { edge: 0.95, line: 1.15, orange: 1.1, fill: 0.7 }; // and in pixels, for a phone

const GRID = 24; // the distance between two dots of the background, in pixels
const REACH = 230; // how far the light goes
const PULL = 9; // how far a dot comes towards the cursor at most

type Part = (typeof PARTS)[number];
type Dot = { u: number; v: number; x: number; y: number };
type Mark = Record<Part, Dot[]>;

/** The mark in dots: its edge, its three lines and the orange dot, all evenly spaced, and small dots on a square grid inside */
function dotsOfMark(random: () => number): Mark {
  const at = (u: number, v: number): Dot => ({ u, v, x: random(), y: random() });
  const mark: Mark = { fill: [], edge: [], line: [], orange: [] };
  const context = document.createElement("canvas").getContext("2d");
  if (!context) return mark;

  const edge = document.createElementNS("http://www.w3.org/2000/svg", "path");
  edge.setAttribute("d", RECEIPT);
  const long = edge.getTotalLength();
  const many = Math.round(long / EDGE);
  for (let n = 0; n < many; n++) {
    const { x, y } = edge.getPointAtLength((n / many) * long);
    mark.edge.push(at(x, y));
  }
  for (const { from, to, y } of LINES) {
    const dots = Math.round((to - from) / EDGE);
    for (let n = 0; n <= dots; n++) mark.line.push(at(from + ((to - from) * n) / dots, y));
  }
  // Rings around the middle of the orange dot
  mark.orange.push(at(ORANGE.x, ORANGE.y));
  for (let ring = 1; ring <= 3; ring++) {
    for (let n = 0; n < ring * 6; n++) mark.orange.push(at(ORANGE.x + (ORANGE.r / 3) * ring * Math.cos((n / (ring * 6)) * 6.2832), ORANGE.y + (ORANGE.r / 3) * ring * Math.sin((n / (ring * 6)) * 6.2832)));
  }
  const receipt = new Path2D(RECEIPT);
  for (let v = (SIZE.height % FILL) / 2; v < SIZE.height; v += FILL) {
    for (let u = (SIZE.width % FILL) / 2; u < SIZE.width; u += FILL) {
      const taken = [...mark.edge, ...mark.line].some((dot) => Math.hypot(dot.u - u, dot.v - v) < CLEAR) || Math.hypot(ORANGE.x - u, ORANGE.y - v) < ORANGE.r + CLEAR;
      if (!taken && context.isPointInPath(receipt, u, v)) mark.fill.push(at(u, v));
    }
  }
  return mark;
}

/** A field of dots, and dots that fly together to the mark of the logo in the place of "spot". A soft light follows the cursor, and the dots near it
    come a little towards it. Without a mouse, as on a phone, the light goes slowly to and fro by itself. */
function start(canvas: HTMLCanvasElement, spot: HTMLElement) {
  const area = canvas.closest("section")!; // the canvas fills it
  const mark = dotsOfMark(Math.random);
  const receipt = new Path2D(RECEIPT);
  const plain = document.createElement("canvas").getContext("2d"); // answers only if a place is inside of the receipt
  let field: { x: number; y: number }[] = []; // the dots of the background, none of them behind the mark
  const place = { x: 0, y: 0, scale: 1 };
  const light = { x: 0, y: 0, strength: 0 };
  let placed = false;
  let mouse: { x: number; y: number } | null = null;

  function onSize(width: number, height: number) {
    const [outer, inner] = [area.getBoundingClientRect(), spot.getBoundingClientRect()];
    place.scale = Math.min(inner.width / SIZE.width, inner.height / SIZE.height);
    place.x = inner.left - outer.left + (inner.width - SIZE.width * place.scale) / 2;
    place.y = inner.top - outer.top + (inner.height - SIZE.height * place.scale) / 2;
    field = [];
    for (let y = GRID / 2; y < height; y += GRID) {
      for (let x = (width % GRID) / 2; x < width; x += GRID) if (!plain?.isPointInPath(receipt, (x - place.x) / place.scale, (y - place.y) / place.scale)) field.push({ x, y });
    }
    if (placed) return;
    placed = true;
    for (const dot of PARTS.flatMap((part) => mark[part])) [dot.x, dot.y] = [dot.x * width, dot.y * height];
    Object.assign(light, way(0));
  }

  const way = (time: number) => ({
    x: place.x + SIZE.width * place.scale * (0.5 - 0.75 * Math.cos(time * 0.35)),
    y: place.y + SIZE.height * place.scale * (0.5 + 0.35 * Math.sin(time * 0.55)),
  });

  /** Where a dot goes that belongs to (x, y): a little towards the light. The second value: how much light it has */
  function drawn(x: number, y: number, pull: number): [number, number, number] {
    const [dx, dy] = [light.x - x, light.y - y];
    const away = Math.hypot(dx, dy);
    if (away >= REACH || !light.strength) return [x, y, 0];
    const near = (1 - away / REACH) ** 2 * light.strength;
    const step = Math.min(pull * near * 2.2, away * 0.3) / (away || 1);
    return [x + dx * step, y + dy * step, near];
  }

  function draw({ c, width, height, time, seconds, still }: View) {
    const to = mouse ?? way(time);
    const follow = 1 - Math.exp(-seconds * (mouse ? 5 : 1.4));
    light.x += (to.x - light.x) * follow;
    light.y += (to.y - light.y) * follow;
    light.strength = still ? 0 : light.strength + ((mouse ? 1 : 0.7) - light.strength) * (1 - Math.exp(-seconds * 2));

    if (light.strength) {
      const glow = c.createRadialGradient(light.x, light.y, 0, light.x, light.y, REACH * 1.25);
      glow.addColorStop(0, `rgb(45 212 191 / ${0.17 * light.strength})`);
      glow.addColorStop(0.5, `rgb(45 212 191 / ${0.06 * light.strength})`);
      glow.addColorStop(1, "rgb(45 212 191 / 0)");
      c.fillStyle = glow;
      c.fillRect(0, 0, width, height);
    }

    c.fillStyle = "#2dd4bf";
    const lit: [number, number, number][] = [];
    c.globalAlpha = 0.2;
    c.beginPath();
    for (const { x, y } of field) {
      const dot = drawn(x, y, PULL);
      if (dot[2] > 0.02) lit.push(dot);
      else c.rect(x - 0.9, y - 0.9, 1.8, 1.8);
    }
    c.fill();
    for (const [x, y, near] of lit) {
      c.globalAlpha = 0.2 + 0.5 * near;
      c.beginPath();
      c.arc(x, y, 1.05 + near * 0.7, 0, 6.284);
      c.fill();
    }

    const pull = still ? 1 : 1 - Math.exp(-seconds * 3.2);
    for (const part of PARTS) {
      const radius = Math.max(RADIUS[part] * place.scale, LEAST[part]);
      c.fillStyle = COLORS[part];
      c.globalAlpha = part === "fill" ? 0.75 : 1;
      c.beginPath();
      for (const dot of mark[part]) {
        const [x, y] = drawn(place.x + dot.u * place.scale, place.y + dot.v * place.scale, PULL * 0.12);
        dot.x += (x - dot.x) * pull;
        dot.y += (y - dot.y) * pull;
        c.moveTo(dot.x + radius, dot.y);
        c.arc(dot.x, dot.y, radius, 0, 6.284);
      }
      c.fill();
    }
  }

  const move = (event: PointerEvent) => {
    if (event.pointerType !== "mouse") return;
    const box = area.getBoundingClientRect();
    mouse = { x: event.clientX - box.left, y: event.clientY - box.top };
  };
  const leave = () => void (mouse = null);
  const stop = play(canvas, { area, perSecond: 72, draw, onSize });
  area.addEventListener("pointermove", move);
  area.addEventListener("pointerleave", leave);
  return () => {
    stop();
    area.removeEventListener("pointermove", move);
    area.removeEventListener("pointerleave", leave);
  };
}

/** The background of the <section> around it. The mark stands in the empty place that this leaves. */
export function Dots({ className }: { className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const spot = useRef<HTMLDivElement>(null);
  useEffect(() => start(canvas.current!, spot.current!), []);
  return (
    <>
      <canvas ref={canvas} data-scene="stopped" data-name="mark" aria-hidden className="pointer-events-none absolute inset-0 size-full" />
      <div ref={spot} aria-hidden className={className} />
    </>
  );
}
