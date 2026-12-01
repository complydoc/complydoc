import { type Column, ColumnChart, FigureCard, type Fill } from "@/components/Figures";
import { PageGrid } from "@/components/PageGrid";
import { Section, TextLink } from "@/components/Section";
import { BENCHMARKS, type Benchmark, LOST_SENTENCE, WEB_PAGES } from "@/data/benchmarks";

const FILLS: Fill[] = ["dim", "grey", "brand", "white", "best"];

const columnsOf = (benchmark: Benchmark): Column[] =>
  benchmark.policies.map((policy, index) => ({
    label: policy.name,
    value: policy.passed,
    fill: FILLS[index] ?? "grey",
    note: `$${policy.cost.toFixed(2)}`,
  }));

const [PARSEBENCH] = BENCHMARKS as [Benchmark, ...Benchmark[]];

const SHARES = [
  { label: "Text layer", value: WEB_PAGES.text, className: "bg-[#164e6b]" },
  { label: "Vision model, table with merged headers", value: WEB_PAGES.table, className: "bg-brand" },
  { label: "Vision model, no text on the page", value: WEB_PAGES.noLayer, className: "bg-white" },
  { label: "Vision model, mostly picture", value: WEB_PAGES.picture, className: "bg-[#2b87b3]" },
  { label: "Vision model, unreadable text", value: WEB_PAGES.notText, className: "bg-[#0e3347]" },
];

function WebPages() {
  return (
    <FigureCard title="69% of pages go to the text layer" line="3,073 pages of PDFs from the open web.">
      <PageGrid shares={SHARES} />
    </FigureCard>
  );
}

/** The router against every other way to read the same pages. */
export function RouterMeasured() {
  return (
    <>
      <Section id="measured" title="Measured on two public benchmarks">
        <div className="flex flex-col gap-4">
          <div className="grid gap-4 lg:grid-cols-2">
            {BENCHMARKS.map((benchmark) => (
              <FigureCard
                key={benchmark.name}
                title={benchmark.name}
                line={`${benchmark.pages} held-out pages. The router is ${benchmark.gap}.`}
              >
                <ColumnChart columns={columnsOf(benchmark)} heads={["Method", "Tests passed", "Per 1,000 pages"]} />
              </FigureCard>
            ))}
          </div>
        </div>
      </Section>
      <Section id="pages" title="When a page needs a vision model">
        <div className="flex flex-col gap-4">
          <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
            <WebPages />
            <FigureCard
              title="A lost sentence costs answers"
              line={`${LOST_SENTENCE.questions} questions about sentences that the text layer lost and a vision model kept.`}
            >
              <ColumnChart
                columns={[
                  { label: "From the text layer", value: LOST_SENTENCE.text, fill: "grey" },
                  { label: "From the vision model", value: LOST_SENTENCE.vision, fill: "white" },
                ]}
                heads={["Reading", "Correct answers"]}
              />
            </FigureCard>
          </div>
          <p className="mt-6 max-w-3xl text-sm text-pretty text-muted-foreground">
            These are the results of Router C in our routing study. Since 0.7.2 complydoc ships a variant with a
            narrower picture rule, which passes 74.9% and 67.5%. The price is for the vision model, deepseek-flash.
            Unstructured uses none.
          </p>
        </div>
      </Section>
    </>
  );
}

/** The short form for the home page: what the router keeps and costs, and how often it needs vision. */
export function MeasuredSummary() {
  const columns = columnsOf(PARSEBENCH).filter((column) => column.fill !== "best" && column.fill !== "grey");
  return (
    <Section
      id="measured"
      title="Close to a vision model, at less than half the cost"
      lead={<TextLink href="benchmarks/">See all the results</TextLink>}
    >
      <div className="grid gap-4 lg:grid-cols-2">
        <FigureCard title="ParseBench" line={`Tests passed on ${PARSEBENCH.pages} held-out pages, with Router C.`}>
          <ColumnChart columns={columns} heads={["Method", "Tests passed", "Per 1,000 pages"]} />
        </FigureCard>
        <WebPages />
      </div>
    </Section>
  );
}
