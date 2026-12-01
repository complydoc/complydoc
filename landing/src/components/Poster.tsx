import { cn } from "@/lib/utils";

interface PosterProps {
  light: string;
  dark: string;
  alt: string;
  eager?: boolean;
  /** Its dots fall into the footer. */
  falls?: boolean;
  width?: number;
  height?: number;
  className?: string;
}

/** A printed illustration whose flat sky continues into the section behind it. */
export function Poster({
  light,
  dark,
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
    loading: eager ? undefined : ("lazy" as const),
    decoding: "async" as const,
    "data-falls": falls || undefined,
  };
  return (
    <>
      <img {...shared} src={light} alt={alt} className={cn("object-cover dark:hidden", className)} />
      <img {...shared} src={dark} alt={alt} className={cn("hidden object-cover dark:block", className)} />
    </>
  );
}
