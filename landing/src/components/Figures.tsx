import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** How a column is filled. `best` is a limit nobody reaches, so it is only an outline. */
export type Fill = "brand" | "white" | "grey" | "dim" | "best";

const FILL: Record<Fill, string> = {
  brand: "bg-brand",
  white: "bg-white",
  grey: "bg-[#2b87b3]",
  dim: "bg-[#164e6b]",
  best: "bg-[repeating-linear-gradient(135deg,rgb(255_255_255/0.4)_0_1px,transparent_1px_7px)]",
};

export interface Column {
  label: string;
  value: number;
  fill: Fill;
  /** A second figure, at the end of the column's row. */
  note?: string;
}

/** One black card for one idea: a title, a line, and the figure at the bottom. */
export function FigureCard({
  title,
  line,
  children,
  className,
}: {
  title: string;
  line?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <figure
      className={cn(
        "dark flex min-w-0 flex-col justify-between gap-12 rounded-2xl bg-[var(--figure)] [--figure:#0a0a0a] dark:[--figure:#000] p-6 text-foreground sm:p-8 xl:p-10 dark:ring-1 dark:ring-white/10",
        className,
      )}
    >
      <figcaption className="flex flex-col gap-2">
        <span className="text-2xl leading-tight font-medium tracking-tight text-balance md:text-3xl">{title}</span>
        {line && <span className="text-pretty text-muted-foreground">{line}</span>}
      </figcaption>
      {children}
    </figure>
  );
}

/** Solid columns side by side from zero, each with its value on a dashed line, and their names below. */
export function ColumnChart({
  columns,
  unit = "%",
  max = 100,
  heads,
}: {
  columns: Column[];
  unit?: string;
  max?: number;
  heads: [name: string, value: string, note?: string];
}) {
  return (
    <div className="flex flex-col gap-8">
      <div aria-hidden="true" className="relative h-64 pt-8 sm:h-80">
        <div className="relative flex h-full items-end">
          {columns.map((column, index) => (
            <div key={column.label} className="relative h-full flex-1">
              <span
                className="absolute border-t border-dashed border-white/20"
                style={{
                  bottom: `${(column.value / max) * 100}%`,
                  left: `-${index * 100}%`,
                  width: `${columns.length * 100}%`,
                }}
              />
            </div>
          ))}
          <div className="absolute inset-0 flex items-end">
            {columns.map((column) => (
              <div key={column.label} className="relative h-full flex-1">
                <span
                  className={cn("absolute inset-x-px bottom-0", FILL[column.fill])}
                  style={{ height: `${(column.value / max) * 100}%` }}
                />
                <span
                  className={cn(
                    "absolute left-2 mb-1.5 bg-[var(--figure)] pr-1 text-xs leading-tight tabular-nums sm:text-base",
                    column.fill === "brand" ? "text-brand" : "text-foreground",
                  )}
                  style={{ bottom: `${(column.value / max) * 100}%` }}
                >
                  {column.value.toFixed(1)}
                  {unit}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
      <table className="w-full text-left text-sm">
        <thead className={heads[2] ? "text-muted-foreground" : "sr-only"}>
          <tr>
            {heads.map((head, index) => (
              <th
                key={head}
                scope="col"
                className={cn(
                  "pb-2 font-normal",
                  index === 0 && "w-full",
                  index === 1 && "sr-only",
                  index === 2 && "pl-4 text-right whitespace-nowrap",
                )}
              >
                {head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {columns.map((column) => (
            <tr key={column.label} className={cn("border-t border-white/10", column.fill === "brand" && "text-brand")}>
              <th scope="row" className={cn("py-2", column.fill === "brand" ? "font-medium" : "font-normal")}>
                <span className="flex items-center gap-3">
                  <span
                    aria-hidden="true"
                    className={cn(
                      "size-3 shrink-0",
                      FILL[column.fill],
                      column.fill === "best" && "ring-1 ring-white/40 ring-inset",
                    )}
                  />
                  {column.label}
                </span>
              </th>
              <td className="sr-only">
                {column.value.toFixed(1)}
                {unit}
              </td>
              {column.note && <td className="py-2 pl-4 text-right whitespace-nowrap tabular-nums">{column.note}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
