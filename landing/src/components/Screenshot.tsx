import { AspectRatio } from "@/components/ui/aspect-ratio";
import { cn } from "@/lib/utils";

interface ScreenshotProps {
  /** One picture, or one for each theme, shown as the page's theme is. */
  src: string | { dark: string; light: string };
  alt: string;
  /** Width over height of the picture: a whole window is 16:10, a panel is its own shape. */
  ratio?: number;
  className?: string | undefined;
}

/** Every file in the screenshots folder, so a screenshot can find its narrower copies: `trace-light-960.webp` beside `trace-light.webp`. */
const FILES = import.meta.glob<string>("../assets/screens/*.webp", { eager: true, import: "default" });

/** The widths a screenshot comes in, as the `srcset` and `sizes` for it, or nothing for a picture with no copies. */
function widths(src: string) {
  const own = Object.entries(FILES).find(([, url]) => url === src)?.[0];
  if (!own) return {};
  const stem = own.replace(/\.webp$/, "");
  const copies = Object.entries(FILES)
    .map(([path, url]) => [path.startsWith(`${stem}-`) ? Number(/-(\d+)\.webp$/.exec(path)?.[1]) : 0, url] as const)
    .filter(([width]) => width > 0);
  if (!copies.length) return {};
  const all = [...copies, [2880, src] as const].toSorted((a, b) => a[0] - b[0]);
  return {
    srcSet: all.map(([width, url]) => `${url} ${width}w`).join(", "),
    sizes: "(min-width: 100rem) 1536px, 100vw",
  };
}

/** A screenshot of the viewer, in a hairline frame, loaded when it comes near the screen. */
export function Screenshot({ src, alt, ratio = 16 / 10, className }: ScreenshotProps) {
  const image = "size-full object-cover object-top-left";
  return (
    <div className={cn("overflow-hidden rounded-2xl border bg-card shadow-sm", className)}>
      <AspectRatio ratio={ratio}>
        {typeof src === "string" ? (
          <img src={src} {...widths(src)} alt={alt} loading="lazy" decoding="async" className={image} />
        ) : (
          <>
            {/* A hidden picture is not fetched: each reader loads the one for their theme. */}
            <img
              src={src.light}
              {...widths(src.light)}
              alt={alt}
              loading="lazy"
              decoding="async"
              className={cn(image, "dark:hidden")}
            />
            <img
              src={src.dark}
              {...widths(src.dark)}
              alt={alt}
              loading="lazy"
              decoding="async"
              className={cn(image, "hidden dark:block")}
            />
          </>
        )}
      </AspectRatio>
    </div>
  );
}
