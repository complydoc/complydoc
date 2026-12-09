import { FILL, type Fill } from "@/components/Figures";
import { cn } from "@/lib/utils";

export interface Point {
  label: string;
  /** Cost. A value of 0 sits on the dashed "free" line at the left edge. */
  x: number;
  /** Score. */
  y: number;
  fill: Fill;
  /** Where the name sits beside its dot. */
  side?: "left" | "right" | "top" | "bottom";
  /** The figure at the end of the point's row in the table. */
  note?: string;
}

interface Axis {
  min: number;
  max: number;
  ticks: { value: number; label: string }[];
  title: string;
}

/** Share of the width kept left of the first tick for points at zero. */
const FREE = 0.06;
const PAD_RIGHT = 0.04;

/**
 * Score against cost, one dot for each system, on a log scale. Higher and further left is better; the
 * white line joins the systems that nothing beats on both.
 */
export function ScatterChart({
  points,
  x,
  y,
  heads,
  highlight,
}: {
  points: Point[];
  x: Axis;
  y: Axis;
  heads: [name: string, score: string, cost: string];
  highlight: string;
}) {
  const logMin = Math.log(x.min);
  const logMax = Math.log(x.max);
  const left = (value: number) =>
    value <= 0 ? 0 : (FREE + (1 - FREE - PAD_RIGHT) * ((Math.log(value) - logMin) / (logMax - logMin))) * 100;
  const bottom = (value: number) => ((value - y.min) / (y.max - y.min)) * 100;

  const frontier: Point[] = [];
  let best = Number.NEGATIVE_INFINITY;
  for (const point of [...points].sort((a, b) => a.x - b.x || b.y - a.y)) {
    if (point.y > best) {
      frontier.push(point);
      best = point.y;
    }
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <span className="text-sm text-muted-foreground">{y.title}</span>
        <div aria-hidden="true" className="relative mb-8 ml-8 h-72 sm:h-96">
          {y.ticks.map((tick) => (
            <div
              key={tick.value}
              className="absolute inset-x-0 border-t border-white/10"
              style={{ bottom: `${bottom(tick.value)}%` }}
            >
              <span className="absolute -left-8 -translate-y-1/2 font-mono text-xs text-muted-foreground">
                {tick.label}
              </span>
            </div>
          ))}
          {x.ticks.map((tick) => (
            <div
              key={tick.value}
              className="absolute inset-y-0 border-l border-white/10"
              style={{ left: `${left(tick.value)}%` }}
            >
              <span className="absolute top-full mt-2 -translate-x-1/2 font-mono text-xs whitespace-nowrap text-muted-foreground">
                {tick.label}
              </span>
            </div>
          ))}
          <div className="absolute inset-y-0 left-0 border-l border-dashed border-white/40">
            <span className="absolute top-0 left-2 font-mono text-xs text-muted-foreground">free</span>
          </div>
          <svg className="absolute inset-0 size-full overflow-visible" viewBox="0 0 100 100" preserveAspectRatio="none">
            <polyline
              points={frontier.map((p) => `${left(p.x)},${100 - bottom(p.y)}`).join(" ")}
              fill="none"
              stroke="white"
              strokeWidth="2"
              vectorEffect="non-scaling-stroke"
            />
          </svg>
          {points.map((point) => {
            const on = point.label === highlight;
            const side = point.side ?? "right";
            return (
              <div
                key={point.label}
                className="absolute"
                style={{ left: `${left(point.x)}%`, bottom: `${bottom(point.y)}%` }}
              >
                <span
                  className={cn(
                    "absolute bottom-0 left-0 block -translate-x-1/2 translate-y-1/2 rounded-full ring-2 ring-black",
                    FILL[point.fill],
                    on ? "size-5" : "size-3.5",
                  )}
                />
                <span
                  className={cn(
                    "absolute text-xs leading-tight whitespace-nowrap sm:text-base",
                    on ? "font-medium text-brand" : "text-foreground",
                    side === "right" && "bottom-0 left-4 translate-y-1/2",
                    side === "left" && "right-4 bottom-0 translate-y-1/2",
                    side === "top" && "bottom-4 left-0 -translate-x-1/2",
                    side === "bottom" && "top-4 left-0 -translate-x-1/2",
                  )}
                >
                  {point.label}
                </span>
              </div>
            );
          })}
        </div>
        <span className="ml-8 text-sm text-muted-foreground">{x.title}</span>
      </div>
      <table className="w-full text-left text-sm">
        <thead className="sr-only">
          <tr>
            {heads.map((head) => (
              <th key={head} scope="col">
                {head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {[...points]
            .sort((a, b) => b.y - a.y)
            .map((point) => (
              <tr key={point.label} className="border-t border-white/10">
                <th scope="row" className="w-full py-2 font-normal">
                  <span className="flex items-center gap-3">
                    <span aria-hidden="true" className={cn("size-3 shrink-0", FILL[point.fill])} />
                    {point.label}
                  </span>
                </th>
                <td className="py-2 pl-4 text-right whitespace-nowrap tabular-nums">{point.y.toFixed(1)}</td>
                <td className="py-2 pl-4 text-right whitespace-nowrap text-muted-foreground tabular-nums">
                  {point.note}
                </td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}
