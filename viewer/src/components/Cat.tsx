import { cn } from "cn";

const BODY = "M2 0h1v1h1v1h1v1h6v-1h1v-1h1v-1h1v1h1v3h1v11h-3v-1h-2v1h-6v-1h-2v1H0V4h1V1h1Z";

const EYES = {
  awake: "M4 6h2v3H4ZM10 6h2v3h-2Z",
  asleep: "M3 8h1v1h1v1H4V9H3ZM5 8h1v1H5ZM10 8h1v1h1v1h-1V9h-1ZM12 8h1v1h-1Z",
} as const;

interface CatProps {
  mood?: keyof typeof EYES;
  className?: string;
}

/** The mascot of complydoc.io, for places that would otherwise be empty. Decorative: the words beside it say it all. */
export function Cat({ mood = "awake", className }: CatProps) {
  return (
    <svg
      viewBox="0 0 16 15"
      shapeRendering="crispEdges"
      aria-hidden="true"
      className={cn("w-14 text-(--mark)", className)}
    >
      <path fill="currentColor" d={BODY} />
      <path fill="#101828" d={EYES[mood]} />
    </svg>
  );
}
