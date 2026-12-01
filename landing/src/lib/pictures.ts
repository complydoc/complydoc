import blur from "@/assets/art/blur.json";

/** Every width of every picture, by name: `hero-1600.avif` is `hero` at 1600 pixels. */
const FILES = import.meta.glob<string>("../assets/art/*.avif", { eager: true, import: "default" });

const WIDTHS: Record<string, [width: number, src: string][]> = {};
for (const [path, src] of Object.entries(FILES)) {
  const [, name, width] = /([^/]+)-(\d+)\.avif$/.exec(path) ?? [];
  if (name) WIDTHS[name] = [...(WIDTHS[name] ?? []), [Number(width), src]];
}

/** What an `img` needs to show a picture at the right width, with a blurred stand-in until it arrives. */
export function picture(name: string, sizes: string) {
  const files = (WIDTHS[name] ?? []).toSorted((a, b) => a[0] - b[0]);
  const stand = (blur as Record<string, string>)[name];
  return {
    // Before `src`, so the browser picks a width before it asks for anything.
    sizes,
    srcSet: files.map(([width, src]) => `${src} ${width}w`).join(", "),
    src: files.at(-2)?.[1] ?? files[0]?.[1],
    style: { backgroundImage: stand ? `url(${stand})` : undefined },
  };
}

/** A picture that covers a block as tall as the screen, 2.2 times as wide as it is tall. */
export const COVER = "(min-width: 80rem) max(100vw, min(220vh, 137vw)), (min-width: 48rem) 100vw, 560px";

/** A picture behind a page's header. */
export const HEADER = "(min-width: 80rem) 110vw, (min-width: 48rem) 890px, 440px";
