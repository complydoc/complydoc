import type { CostPoint } from "@/data/results";

const W = 960;
const H = 480;
const PAD = { left: 56, right: 24, top: 24, bottom: 48 };
const FREE_X = PAD.left + 24;
const LOG_MIN = Math.log10(0.1);
const LOG_MAX = Math.log10(4);
const PLOT_LEFT = FREE_X + 56;
const Y_MIN = 40;
const Y_MAX = 95;

const x = (cents: number) =>
  cents === 0
    ? FREE_X
    : PLOT_LEFT + ((Math.log10(cents) - LOG_MIN) / (LOG_MAX - LOG_MIN)) * (W - PAD.right - PLOT_LEFT);
const y = (score: number) => PAD.top + (1 - (score - Y_MIN) / (Y_MAX - Y_MIN)) * (H - PAD.top - PAD.bottom);

/** Points where nothing scores more for the same price or less: the line complydoc offers. */
function frontier(points: CostPoint[]) {
  const sorted = [...points].sort((a, b) => a.cents - b.cents || b.score - a.score);
  const line: CostPoint[] = [];
  for (const point of sorted) if (!line.length || point.score > (line.at(-1)?.score ?? 0)) line.push(point);
  return line;
}

/** Names drawn next to a point, by label and score: [text, dx, dy, anchor]. The rest are in the table. */
const LABELS: Record<string, [string, number, number, "start" | "middle" | "end"]> = {
  "complydoc free tier 44.8": ["complydoc free tier", 14, 6, "start"],
  "complydoc quality tier 71.1": ["complydoc quality tier", -14, -12, "end"],
  "complydoc vision tier 84.2": ["complydoc vision tier", -14, -12, "end"],
  "complydoc router, nine readers 88.5": ["complydoc router", 0, -18, "middle"],
  "LlamaParse Agentic 88.5": ["LlamaParse Agentic", 0, 34, "end"],
  "Parse Gateway 88.3": ["Parse Gateway", 0, 34, "start"],
  "LlamaParse Agentic Plus 91.7": ["LlamaParse Agentic Plus", 0, -18, "end"],
};

/** Score against price per page, log scale, with complydoc's best choices joined by a line. */
export function ScoreCost({ points }: { points: CostPoint[] }) {
  const ours = frontier(points.filter((p) => p.complydoc));
  const ticks = [0.1, 0.3, 1, 3];
  return (
    <div className="flex flex-col gap-8">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full overflow-visible"
        role="img"
        aria-label="Score against cents per page"
      >
        {[40, 50, 60, 70, 80, 90].map((s) => (
          <g key={s}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(s)} y2={y(s)} className="stroke-white/10" />
            <text
              x={PAD.left - 12}
              y={y(s) + 5}
              textAnchor="end"
              className={`fill-muted-foreground text-[36px] sm:text-[15px] ${s === 40 ? "hidden sm:block" : ""}`}
            >
              {s}
            </text>
          </g>
        ))}
        <line
          x1={FREE_X}
          x2={FREE_X}
          y1={PAD.top}
          y2={H - PAD.bottom}
          strokeDasharray="4 4"
          className="stroke-white/25"
        />
        <text
          x={FREE_X}
          y={H - PAD.bottom + 28}
          textAnchor="middle"
          className="fill-muted-foreground text-[36px] sm:text-[15px]"
        >
          free
        </text>
        {ticks.map((t) => (
          <text
            key={t}
            x={x(t)}
            y={H - PAD.bottom + 28}
            textAnchor="middle"
            className={`fill-muted-foreground text-[36px] sm:text-[15px] ${t === 0.1 ? "hidden sm:block" : ""}`}
          >
            {t}¢
          </text>
        ))}
        <polyline
          points={ours.map((p) => `${x(p.cents)},${y(p.score)}`).join(" ")}
          fill="none"
          strokeWidth={2.5}
          className="stroke-brand"
        />
        {points.map((p) => {
          const label = LABELS[`${p.label} ${p.score}`];
          const onLine = ours.includes(p);
          return (
            <g key={`${p.label}-${p.score}`}>
              <circle
                cx={x(p.cents)}
                cy={y(p.score)}
                r={onLine ? 8 : 6}
                className={
                  p.complydoc
                    ? onLine
                      ? "fill-brand stroke-[var(--figure)]"
                      : "fill-brand/40"
                    : "fill-white/80 stroke-[var(--figure)]"
                }
                strokeWidth={2}
              />
              {label && (
                <text
                  x={x(p.cents) + label[1]}
                  y={y(p.score) + label[2]}
                  textAnchor={label[3]}
                  className={`hidden text-[17px] sm:block ${p.complydoc ? "fill-brand" : "fill-foreground"}`}
                >
                  {label[0]}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <table className="w-full text-left text-sm">
        <thead className="text-muted-foreground">
          <tr>
            <th scope="col" className="w-full pb-2 font-normal">
              Reader or router
            </th>
            <th scope="col" className="pb-2 pl-4 text-right font-normal">
              Score
            </th>
            <th scope="col" className="pb-2 pl-4 text-right font-normal whitespace-nowrap">
              Per page
            </th>
          </tr>
        </thead>
        <tbody>
          {[...points]
            .sort((a, b) => a.cents - b.cents)
            .map((p) => (
              <tr
                key={`${p.label}-${p.score}`}
                className={`border-t border-white/10 ${p.complydoc ? "text-brand" : ""}`}
              >
                <th scope="row" className="py-2 font-normal">
                  {p.label}
                </th>
                <td className="py-2 pl-4 text-right tabular-nums">{p.score.toFixed(1)}</td>
                <td className="py-2 pl-4 text-right tabular-nums whitespace-nowrap">{p.cents.toFixed(2)}¢</td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  );
}
