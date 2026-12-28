/** The palette's hues, as Tailwind classes spelled out so the stylesheet keeps each. */
export type Hue = "blue" | "sky" | "stone" | "iris" | "slate" | "indigo";

/** Spelled out, so the stylesheet keeps each class. */
export const HUE_TEXT: Record<Hue, string> = {
  blue: "text-viz-blue",
  sky: "text-viz-sky",
  stone: "text-viz-stone",
  iris: "text-viz-iris",
  slate: "text-viz-slate",
  indigo: "text-viz-indigo",
};

export const HUE_BG: Record<Hue, string> = {
  blue: "bg-viz-blue",
  sky: "bg-viz-sky",
  stone: "bg-viz-stone",
  iris: "bg-viz-iris",
  slate: "bg-viz-slate",
  indigo: "bg-viz-indigo",
};
