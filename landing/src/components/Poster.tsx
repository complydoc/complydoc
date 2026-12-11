import { COVER, HEADER, picture } from "@/lib/pictures";
import { cn } from "@/lib/utils";

interface PosterProps {
  /** The picture's name: `hero` is `hero-light` on a light page and `hero-dark` on a dark one. */
  name: string;
  alt: string;
  /** At the top of a page: the build preloads the one for the reader's theme (scripts/prerender.mjs). */
  eager?: boolean;
  /** Its dots fall into the footer. */
  falls?: boolean;
  width?: number;
  height?: number;
  /** Sets `--at`, the point of the picture that stays in view when the block crops it. */
  className?: string;
}

/** A printed illustration whose flat sky continues into the section behind it. */
export function Poster({
  name,
  alt,
  eager = false,
  falls = false,
  width = 2560,
  height = 1229,
  className,
}: PosterProps) {
  const shared = {
    width,
    height,
    // Lazy even at the top: a hidden picture is then not fetched, so each reader loads one theme's.
    loading: "lazy" as const,
    fetchPriority: eager ? ("high" as const) : undefined,
    "data-preload": eager || undefined,
    "data-falls": falls || undefined,
  };
  const sizes = name.startsWith("head-") ? HEADER : COVER;
  const base = "bg-[position:var(--at)] bg-cover object-[position:var(--at)] object-cover";
  return (
    <>
      <img {...picture(`${name}-light`, sizes)} {...shared} alt={alt} className={cn(base, "dark:hidden", className)} />
      <img
        {...picture(`${name}-dark`, sizes)}
        {...shared}
        alt={alt}
        className={cn(base, "hidden dark:block", className)}
      />
    </>
  );
}
