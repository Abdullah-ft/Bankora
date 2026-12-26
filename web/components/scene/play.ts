/** What a drawing gets each time. ink: the main colour of the theme, spark: the orange of the logo */
export type View = { c: CanvasRenderingContext2D; width: number; height: number; time: number; seconds: number; still: boolean; ink: string; spark: string };
export type Drawing = (view: View) => void;
type Options = { area: HTMLElement; perSecond: number; draw: Drawing; onSize?: (width: number, height: number) => void };

/** Runs a drawing on the canvas until stop() is called. It fills "area". It stops in a hidden tab and out of view. If the visitor wants less motion,
    one still picture is drawn. data-scene on the canvas says which of the three it is. */
export function play(canvas: HTMLCanvasElement, { area, perSecond, draw, onSize }: Options) {
  const c = canvas.getContext("2d");
  if (!c) return () => {};
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  let width = 0, height = 0, frame = 0, last = 0, time = 0, inView = true, ink = "", spark = "";

  function paint(seconds: number) {
    if (!width || !height) return;
    c!.clearRect(0, 0, width, height);
    draw({ c: c!, width, height, time, seconds, still: calm.matches, ink, spark });
    c!.globalAlpha = 1;
  }

  function measure() {
    const box = area.getBoundingClientRect();
    const sharp = Math.min(devicePixelRatio || 1, 2);
    [width, height] = [box.width, box.height];
    canvas.width = Math.round(width * sharp);
    canvas.height = Math.round(height * sharp);
    c!.setTransform(sharp, 0, 0, sharp, 0, 0);
    const style = getComputedStyle(canvas);
    ink = style.color;
    spark = style.getPropertyValue("--highlight");
    onSize?.(width, height);
    paint(0);
  }

  function next(now: number) {
    frame = requestAnimationFrame(next);
    const seconds = (now - last) / 1000;
    if (seconds < 1 / perSecond - 0.002) return;
    last = now;
    const step = Math.min(seconds, 0.05); // no jump after a pause
    time += step;
    paint(step);
  }

  /** Moves, stands still or stops, after anything that decides it has changed */
  function decide() {
    cancelAnimationFrame(frame);
    if (calm.matches) {
      paint(0);
      canvas.dataset.scene = "still";
    } else if (document.hidden || !inView) {
      canvas.dataset.scene = "stopped";
    } else {
      last = performance.now();
      frame = requestAnimationFrame(next);
      canvas.dataset.scene = "moving";
    }
  }

  const size = new ResizeObserver(measure);
  const theme = new MutationObserver(measure); // the colours change with the theme
  const view = new IntersectionObserver(([entry]) => {
    inView = entry.isIntersecting;
    decide();
  });
  measure();
  decide();
  size.observe(area);
  view.observe(area);
  theme.observe(document.documentElement, { attributeFilter: ["class"] });
  calm.addEventListener("change", decide);
  document.addEventListener("visibilitychange", decide);
  return () => {
    cancelAnimationFrame(frame);
    size.disconnect();
    view.disconnect();
    theme.disconnect();
    calm.removeEventListener("change", decide);
    document.removeEventListener("visibilitychange", decide);
  };
}
