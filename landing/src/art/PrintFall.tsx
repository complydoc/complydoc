import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";

/**
 * How a page turns into its footer. Under a closing picture (the `img` marked `data-falls`), the dots the
 * picture is printed with come loose and thin out as they fall, each with the colour it had there. With no
 * picture, the footer's own black comes up into the page as printed dots. Drawn once per size, not animated.
 */
function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** The rows of dots are this far apart, and every other row is shifted by half, as in the pictures. */
const ROW = 3;

function fit(canvas: HTMLCanvasElement) {
  const { width, height } = canvas.getBoundingClientRect();
  const ctx = canvas.getContext("2d");
  if (!width || !height || !ctx) return null;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, width, height };
}

/** The picture as the page crops it, at one pixel for every `ROW` of the screen. */
function cropped(img: HTMLImageElement, width: number, height: number) {
  const small = document.createElement("canvas");
  small.width = Math.ceil(width / ROW);
  small.height = Math.ceil(height / ROW);
  const ctx = small.getContext("2d", { willReadFrequently: true });
  if (!ctx) return null;
  const scale = Math.max(width / img.naturalWidth, height / img.naturalHeight);
  const at = getComputedStyle(img)
    .objectPosition.split(" ")
    .map((part) => Number.parseFloat(part) / 100);
  const w = img.naturalWidth * scale;
  const h = img.naturalHeight * scale;
  ctx.scale(1 / ROW, 1 / ROW);
  ctx.drawImage(img, (width - w) * (at[0] ?? 0.5), (height - h) * (at[1] ?? 0.5), w, h);
  return ctx.getImageData(0, 0, small.width, small.height);
}

function drawFall(canvas: HTMLCanvasElement, footer: HTMLElement, img: HTMLImageElement) {
  const picture = img.getBoundingClientRect();
  const pixels = cropped(img, picture.width, picture.height);
  const space = fit(canvas);
  if (!space || !pixels) return;
  const { ctx, width, height } = space;
  const random = rng(7);
  const top = picture.top - canvas.getBoundingClientRect().top;
  const reach = Math.min(footer.getBoundingClientRect().height * 0.16, 120);
  const taken = new Set<number>();
  const columns = Math.ceil(width / ROW);
  const tries = width * picture.height * 0.16;
  for (let i = 0; i < tries; i++) {
    const fx = random() * width;
    const fy = picture.height * (0.7 + 0.26 * random());
    const at = (Math.floor(fy / ROW) * pixels.width + Math.floor(fx / ROW)) * 4;
    const [r = 0, g = 0, b = 0] = pixels.data.subarray(at, at + 3);
    const light = Math.max(r, g, b) / 255;
    if (light < 0.16 || random() > light) continue;
    const fall = -Math.log(1 - random()) * reach;
    const y = top + fy + fall;
    const t = fall / (reach * 5);
    const x = fx + fall * 0.35 * Math.sin(fx / 170 + fall / 120);
    const column = Math.round(x / ROW);
    const row = Math.round(y / ROW);
    const key = row * columns + column;
    if ((column + row) % 2 || column < 0 || column >= columns || y > height || taken.has(key)) continue;
    taken.add(key);
    // The dots show up where the picture has already sunk into black.
    const below = Math.min(1, Math.max(0, (y - top - picture.height * 0.8) / (picture.height * 0.14)));
    ctx.fillStyle = `rgba(${r}, ${g}, ${b}, ${below * Math.max(0, 1 - t * 0.9)})`;
    ctx.beginPath();
    ctx.arc(column * ROW, row * ROW, 1.7 * Math.max(0.35, 1 - t), 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawEdge(canvas: HTMLCanvasElement, at: number, colour: string) {
  const rise = Math.min(at, 72);
  const space = fit(canvas);
  if (!space) return;
  const { ctx, width } = space;
  const pitch = 4;
  ctx.fillStyle = colour;
  for (let row = 0; row * pitch <= rise; row++) {
    const radius = pitch * 1.05 * (1 - (row * pitch) / rise) ** 0.8;
    for (let x = (row % 2) * pitch; x <= width + pitch; x += pitch * 2) {
      ctx.beginPath();
      ctx.arc(x, at - row * pitch, radius, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}

export function PrintFall() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    const footer = canvas?.closest("footer");
    if (!canvas || !footer) return;
    let frame = 0;
    // The fall is the costliest drawing on the page and sits at its very bottom: wait until it is near the screen.
    let near = false;
    const pictures = [...document.querySelectorAll<HTMLImageElement>("img[data-falls]")];
    const draw = () => {
      const img = pictures.find((picture) => picture.offsetWidth > 0);
      if (!img) {
        const rise = footer.getBoundingClientRect().top - canvas.getBoundingClientRect().top;
        drawEdge(canvas, rise, getComputedStyle(footer).backgroundColor);
      } else if (img.complete && img.naturalWidth) drawFall(canvas, footer, img);
    };
    const redraw = () => {
      cancelAnimationFrame(frame);
      if (near) frame = requestAnimationFrame(draw);
    };
    const nearby = new IntersectionObserver(
      ([entry]) => {
        const was = near;
        near = !!entry?.isIntersecting;
        if (near && !was) redraw();
      },
      { rootMargin: "800px 0px" },
    );
    nearby.observe(footer);
    const size = new ResizeObserver(redraw);
    size.observe(canvas);
    const theme = new MutationObserver(redraw);
    theme.observe(document.documentElement, { attributeFilter: ["class"] });
    for (const picture of pictures) picture.addEventListener("load", redraw);
    return () => {
      nearby.disconnect();
      size.disconnect();
      theme.disconnect();
      for (const picture of pictures) picture.removeEventListener("load", redraw);
      cancelAnimationFrame(frame);
    };
  }, []);
  return (
    <canvas
      ref={ref}
      aria-hidden="true"
      className="pointer-events-none absolute inset-x-0 bottom-0 h-[calc(100%+16rem)] w-full"
    />
  );
}

/** The edge of a block of colour, printed as dots that thin out into what is above it. Its ink is its text colour. */
export function PrintEdge({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const draw = () => drawEdge(canvas, canvas.clientHeight, getComputedStyle(canvas).color);
    const size = new ResizeObserver(draw);
    size.observe(canvas);
    const theme = new MutationObserver(draw);
    theme.observe(document.documentElement, { attributeFilter: ["class"] });
    return () => {
      size.disconnect();
      theme.disconnect();
    };
  }, []);
  return (
    <div aria-hidden="true" className="relative z-10 h-0">
      <canvas
        ref={ref}
        className={cn("pointer-events-none absolute inset-x-0 bottom-0 h-[4.5rem] w-full", className)}
      />
    </div>
  );
}
