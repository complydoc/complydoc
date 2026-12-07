import { FigureCard } from "@/components/Figures";
import { Section } from "@/components/Section";
import {
  INSTRUCTION_ROWS,
  PARSEBENCH_2,
  PIIMB,
  type Result,
} from "@/data/results";
import { cn } from "@/lib/utils";

const FILL: Record<string, string> = {
  brand: "bg-brand",
  white: "bg-white",
  grey: "bg-[#2b87b3]",
  dim: "bg-[#164e6b]",
  best: "bg-white/30",
};

/** Bars across, one row each, scaled to the largest value shown. */
function Rows({ rows }: { rows: Result[] }) {
  const max = Math.max(...rows.map((row) => row.value));
  return (
    <ul className="flex flex-col gap-3">
      {rows.map((row) => (
        <li key={row.label} className="flex flex-col gap-1.5">
          <div className="flex justify-between gap-4 text-sm">
            <span
              className={cn(
                row.fill === "brand"
                  ? "text-foreground"
                  : "text-muted-foreground",
              )}
            >
              {row.label}
            </span>
            <span className="font-mono tabular-nums">
              {row.value.toFixed(1)}
            </span>
          </div>
          <div className="h-1.5 rounded-full bg-white/10">
            <div
              className={cn("h-full rounded-full", FILL[row.fill])}
              style={{ width: `${(row.value / max) * 100}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}

const pick = (rows: Result[], labels: string[]) =>
  labels.flatMap((label) => rows.filter((row) => row.label === label));

const [INJECTED] = INSTRUCTION_ROWS;
const [CAUGHT, ALARMS] = (INJECTED?.cells[0] ?? "").split(" / ");

/** The three things load does, each with the public benchmark it is measured on. */
export function Measured3() {
  return (
    <Section
      id="measured"
      title="See how our models perform"
      lead="Each model is measured on public benchmarks. Open a chart for the full results."
    >
      <div className="grid gap-4 lg:grid-cols-3">
        <a href="benchmarks/#router" className="group flex rounded-2xl outline-offset-4 transition-opacity hover:opacity-90">
        <FigureCard
          className="w-full"
          title="Extraction router"
          line="ParseBench 2, 4,296 pages. Score out of 100. The router matches LlamaParse Agentic for 30% less a page."
        >
          <Rows
            rows={pick(PARSEBENCH_2, [
              "complydoc router over nine readers",
              "LlamaParse Agentic, every page",
              "Parse Gateway (LlamaIndex)",
              "Text layer only",
            ])}
          />
        </FigureCard>
        </a>
        <a href="benchmarks/#pii" className="group flex rounded-2xl outline-offset-4 transition-opacity hover:opacity-90">
        <FigureCard
          className="w-full"
          title="PII masking"
          line="PIIMB, six tasks. F1 per character. Veil 1 Mini runs on a laptop, offline."
        >
          <Rows
            rows={pick(PIIMB, [
              "Veil 1 Mini",
              "OpenAI Privacy Filter",
              "GLiNER2-PII",
              "Presidio",
            ])}
          />
        </FigureCard>
        </a>
        <a href="benchmarks/#instructions" className="group flex rounded-2xl outline-offset-4 transition-opacity hover:opacity-90">
        <FigureCard
          className="w-full"
          title="Hidden instructions"
          line="Held-out documents with an injection inside. Veil Instructions Mini, with the hidden-text checks."
        >
          <div className="grid grid-cols-2 gap-6">
            <div className="flex flex-col gap-1">
              <span className="text-4xl font-medium tracking-tight tabular-nums sm:text-5xl">
                {CAUGHT}
              </span>
              <span className="text-sm text-muted-foreground">caught</span>
            </div>
            <div className="flex flex-col gap-1">
              <span className="text-4xl font-medium tracking-tight tabular-nums sm:text-5xl">
                {ALARMS}
              </span>
              <span className="text-sm text-muted-foreground">
                false alarms
              </span>
            </div>
          </div>
        </FigureCard>
        </a>
      </div>
    </Section>
  );
}
