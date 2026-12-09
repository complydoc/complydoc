import { ColumnChart, FigureCard } from "@/components/Figures";
import { Section, TextLink } from "@/components/Section";
import { ScoreCost } from "@/components/ScoreCost";
import { INSTRUCTION_CHARTS, MEDDOCAN, OLMOCR_BENCH, PARSEBENCH_2_COST, PIIMB, SPY, TAB } from "@/data/results";
import { VEIL } from "@/links";

/** complydoc's own figures for one area, before the charts that compare it. */
function Highlights({ items }: { items: [figure: string, what: string][] }) {
  return (
    <dl className="mb-12 grid gap-8 sm:grid-cols-3">
      {items.map(([figure, what]) => (
        <div key={what} className="flex flex-col gap-2">
          <dt className="order-2 text-pretty text-muted-foreground">{what}</dt>
          <dd className="text-5xl font-medium tracking-[-0.04em] tabular-nums md:text-6xl">{figure}</dd>
        </div>
      ))}
    </dl>
  );
}

const FOOTNOTE = "mt-6 max-w-3xl text-sm text-pretty text-muted-foreground";

/** Where a page that shows only a preview sends readers for the rest. */
function AllResults({ tab }: { tab: string }) {
  return (
    <p className="mt-6">
      <TextLink href={`../benchmarks/#${tab}`}>All the results</TextLink>
    </p>
  );
}

interface ResultsProps {
  title?: string;
  quiet?: boolean;
  /** The headline figures and one chart, linking to the Benchmarks page for the rest. */
  preview?: boolean;
}

/** The router on ParseBench 2 and olmOCR-bench, against other routers and readers. */
export function RouterResults({ title = "Router", quiet = false, preview = false }: ResultsProps = {}) {
  return (
    <Section id="router" quiet={quiet} title={title}>
      <div className="flex flex-col gap-4">
        <Highlights
          items={[
            ["88.5", "on ParseBench 2, the score of LlamaParse Agentic"],
            ["0.87¢", "a page, against 1.25¢ for LlamaParse Agentic"],
            ["+3.4", "points over the rules on olmOCR-bench"],
          ]}
        />
        <FigureCard
          title="More score for each cent"
          line="ParseBench 2, 4,296 pages, scored by its own scorer. Score out of 100 against US cents per page, on a log scale. The blue line joins complydoc's best choices."
        >
          <ScoreCost points={PARSEBENCH_2_COST} />
        </FigureCard>
        {preview ? (
          <AllResults tab="router" />
        ) : (
          <>
            <FigureCard
              title="olmOCR-bench"
              line="Text layer or GLM-OCR, 25% of pages sent, scored by the benchmark's unit tests."
            >
              <ColumnChart unit="" columns={OLMOCR_BENCH} heads={["Choice", "Score"]} />
            </FigureCard>
            <p className={FOOTNOTE}>
              The steps to run it are in{" "}
              <TextLink href="https://github.com/complydoc/complydoc/tree/main/benchmarks/router">
                benchmarks/router
              </TextLink>
              .
            </p>
          </>
        )}
      </div>
    </Section>
  );
}

/** Veil 1 Mini against other PII detectors. */
export function PiiResults({ title = "Personal data", quiet = false, preview = false }: ResultsProps = {}) {
  return (
    <Section id="pii" quiet={quiet} title={title}>
      <div className="flex flex-col gap-4">
        <Highlights
          items={[
            ["71.6", "F1 on PIIMB, first of the five detectors"],
            ["2.2%", "of text flagged wrongly, the least of the five"],
            ["54.3", "F1 on SPY legal and medical texts, also first"],
          ]}
        />
        {preview ? (
          <>
            <FigureCard
              title="PIIMB"
              line="Six tasks, 1,200 sentences each. F1 per character, and the share of text flagged wrongly."
            >
              <ColumnChart unit="" columns={PIIMB} heads={["Detector", "F1", "Wrongly flagged"]} />
            </FigureCard>
            <AllResults tab="pii" />
          </>
        ) : (
          <>
            <div className="grid gap-4 lg:grid-cols-2">
              <FigureCard
                title="PIIMB"
                line="Six tasks, 1,200 sentences each. F1 per character, and the share of text flagged wrongly."
              >
                <ColumnChart unit="" columns={PIIMB} heads={["Detector", "F1", "Wrongly flagged"]} />
              </FigureCard>
              <FigureCard
                title="SPY"
                line="300 legal and 300 medical texts in English. F1 per span, and the share of flags that were wrong."
              >
                <ColumnChart unit="" columns={SPY} heads={["Detector", "F1", "Wrong flags"]} />
              </FigureCard>
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <FigureCard title="TAB" line="127 rulings of the European Court of Human Rights. F1 per span.">
                <ColumnChart unit="" columns={TAB} heads={["Detector", "F1"]} />
              </FigureCard>
              <FigureCard title="MEDDOCAN" line="250 clinical notes in Spanish. F1 per span.">
                <ColumnChart unit="" columns={MEDDOCAN} heads={["Detector", "F1"]} />
              </FigureCard>
            </div>
            <p className={FOOTNOTE}>
              The model is open source in complydoc, and the larger Veil is on the{" "}
              <TextLink href={VEIL}>Veil site</TextLink>.
            </p>
          </>
        )}
      </div>
    </Section>
  );
}

const PREVIEW_CHARTS = ["False alarms on documents", "Harmless requests with trigger words"];

/** Veil Instructions Mini against two public classifiers. */
export function InstructionResults({
  title = "Hidden instructions",
  quiet = false,
  preview = false,
}: ResultsProps = {}) {
  return (
    <Section id="instructions" quiet={quiet} title={title}>
      <div className="flex flex-col gap-4">
        <Highlights
          items={[
            ["97%", "of emails written to hijack an assistant are caught"],
            ["0.4%", "false alarms on clean documents"],
            ["9.4%", "false alarms on harmless requests with trigger words"],
          ]}
        />
        <div className="grid gap-4 lg:grid-cols-2">
          {(preview ? INSTRUCTION_CHARTS.filter((c) => PREVIEW_CHARTS.includes(c.title)) : INSTRUCTION_CHARTS).map(
            (chart) => (
              <FigureCard key={chart.title} title={chart.title} line={chart.line}>
                <ColumnChart columns={chart.rows} heads={["Classifier", chart.title]} />
              </FigureCard>
            ),
          )}
        </div>
        {preview ? (
          <AllResults tab="instructions" />
        ) : (
          <p className={FOOTNOTE}>deepset catches the most because it flags almost everything.</p>
        )}
      </div>
    </Section>
  );
}
