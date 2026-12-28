/**
 * The complydoc mark: a page with a cat's ears and a folded corner. It is the document and the reader in one shape.
 *
 * Every edge is straight or at 45 degrees, on a grid of 48 by 56. One colour, the theme's ink.
 * The same geometry as brand/logo/mark-flat.svg in complydoc.io.
 */
const MARK =
  "M0 0L12 12H36L48 0V41H33V56H0Z" + // the page, its two top corners raised as ears
  "M10 20h7v12h-7ZM31 20h7v12h-7Z" + // the eyes
  "M36 44H48L36 56Z"; // the corner, folded over

interface LogoProps {
  /** Show the wordmark beside the mark. */
  withName?: boolean;
  /** Height of the mark in pixels; the wordmark scales with it. */
  size?: number;
}

export function Logo({ withName = true, size = 24 }: LogoProps) {
  return (
    <span className="inline-flex items-center gap-2 text-foreground" role="img" aria-label="complydoc">
      <svg viewBox="0 0 48 56" width={size * (48 / 56)} height={size} aria-hidden="true" className="shrink-0">
        <path fill="currentColor" fillRule="evenodd" d={MARK} />
      </svg>
      {withName && (
        <span
          aria-hidden="true"
          className="font-semibold tracking-tight text-foreground"
          style={{ fontSize: size * 0.8 }}
        >
          complydoc
        </span>
      )}
    </span>
  );
}
