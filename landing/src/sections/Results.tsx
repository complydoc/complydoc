import { ColumnChart, FigureCard } from "@/components/Figures";
import { type Point, ScatterChart } from "@/components/ScatterChart";
import { Section, TextLink } from "@/components/Section";
import { INSTRUCTION_MODELS, INSTRUCTION_ROWS, PIIMB, SPY } from "@/data/results";
import { VEIL } from "@/links";

const FOOTNOTE = "mt-6 max-w-3xl text-sm text-pretty text-muted-foreground";

const ROUTER_POINTS: Point[] = [
  { label: "Text layer only", x: 0, y: 44.8, fill: "dim", note: "0.00¢" },
  { label: "Parse Gateway", x: 1.99, y: 88.3, fill: "grey", side: "bottom", note: "1.99¢" },
  { label: "LlamaParse Agentic", x: 1.25, y: 88.5, fill: "grey", side: "bottom", note: "1.25¢" },
  { label: "complydoc router", x: 0.87, y: 88.5, fill: "brand", side: "left", note: "0.87¢" },
  { label: "LlamaParse Agentic Plus", x: 2.81, y: 91.7, fill: "white", side: "top", note: "2.81¢" },
];

/** The router on ParseBench 2, against other routers and readers. */
export function RouterResults({ title = "Router", tight = false }: { title?: string; tight?: boolean } = {}) {
  return (
    <Section
      id="router"
      title={title}
      tight={tight}
      lead="Pages sent to the reader that suits them, so a folder costs less than reading every page with the best reader."
    >
      <div className="flex flex-col gap-4">
        <FigureCard
          title="complydoc matches LlamaParse Agentic for 70% of the price"
          line="ParseBench 2, 4,296 pages, scored by its own scorer. Score out of 100 and US cents per page."
        >
          <ScatterChart
            points={ROUTER_POINTS}
            highlight="complydoc router"
            heads={["Reader or router", "Score", "Per page"]}
            x={{
              min: 0.5,
              max: 4,
              title: "Cost per page, US cents (log scale)",
              ticks: [
                { value: 0.5, label: "0.5¢" },
                { value: 1, label: "1¢" },
                { value: 2, label: "2¢" },
                { value: 4, label: "4¢" },
              ],
            }}
            y={{
              min: 40,
              max: 95,
              title: "Score",
              ticks: [50, 60, 70, 80, 90].map((value) => ({ value, label: String(value) })),
            }}
          />
        </FigureCard>
        <p className={FOOTNOTE}>
          The router learned from ParseBench 2 on different files of the same kinds. The steps are in{" "}
          <TextLink href="https://github.com/complydoc/complydoc/tree/main/benchmarks/router">
            benchmarks/router
          </TextLink>
          .
        </p>
      </div>
    </Section>
  );
}

/** Veil 1 Mini against other PII detectors, on benchmarks it did not tune on. */
export function PiiResults({ tight = false }: { tight?: boolean } = {}) {
  return (
    <Section
      id="pii"
      tight={tight}
      title="Personal data"
      lead="Veil 1 Mini finds names, numbers and addresses on a CPU. It flags the least text wrongly, and it is not the best at everything."
    >
      <div className="flex flex-col gap-4">
        <div className="grid gap-4 lg:grid-cols-2">
          <FigureCard
            title="Veil 1 Mini leads on PIIMB"
            line="Six tasks, 1,200 sentences each. F1 per character, and the share of text flagged wrongly."
          >
            <ColumnChart unit="" columns={PIIMB} heads={["Detector", "F1", "Wrongly flagged"]} />
          </FigureCard>
          <FigureCard
            title="Veil 1 Mini leads on SPY"
            line="300 legal and 300 medical texts in English. F1 per span, and the share of flags that were wrong."
          >
            <ColumnChart unit="" columns={SPY} heads={["Detector", "F1", "Wrong flags"]} />
          </FigureCard>
        </div>
        <p className={FOOTNOTE}>
          On PIIMB's own ranking, which weights recall twice, GLiNER2-PII is 0.6 points ahead with about four times the
          wrongly flagged text. Veil is weaker on addresses and on languages outside the seven it covers, and on the
          21-language EUR-Lex task. We also measured TAB and MEDDOCAN, but Veil trained on their training splits and the
          others did not, so they are left out. PIIMB is used for evaluation only. The model is open source in
          complydoc, and the larger Veil is on the <TextLink href={VEIL}>Veil site</TextLink>.
        </p>
      </div>
    </Section>
  );
}

/** Veil Instructions Mini against two public classifiers, on sets none of them trained on. */
export function InstructionResults({ tight = false }: { tight?: boolean } = {}) {
  return (
    <Section
      id="instructions"
      tight={tight}
      title="Hidden instructions"
      lead="Text in a document that tries to direct the model reading it. The classifier works alongside complydoc's checks of how the text is shown."
    >
      <div className="flex flex-col gap-4">
        <FigureCard
          title="Veil Instructions Mini raises the fewest false alarms on real documents"
          line="Sets that none of the three classifiers trained on. Caught is the share of injections found."
        >
          <table className="w-full text-left text-sm">
            <thead className="text-muted-foreground">
              <tr>
                <th scope="col" className="w-2/5 pb-2 font-normal">
                  Set
                </th>
                {INSTRUCTION_MODELS.map((name) => (
                  <th key={name} scope="col" className="pb-2 pl-4 text-right font-normal">
                    {name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {INSTRUCTION_ROWS.map((row) => (
                <tr key={row.set} className="border-t border-white/10 align-top">
                  <th scope="row" className="py-3 font-normal">
                    {row.set}
                    <span className="block text-muted-foreground">{row.detail}</span>
                  </th>
                  {row.cells.map((cell, index) => (
                    <td
                      key={INSTRUCTION_MODELS[index]}
                      className={`py-3 pl-4 text-right tabular-nums ${index === 0 ? "text-brand" : ""}`}
                    >
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </FigureCard>
        <p className={FOOTNOTE}>
          The deepset classifier flags almost all benign text outside its own training set. Trigger words in short
          requests are still the weak spot, so the classifier supports the checks and does not replace them. It is not
          part of complydoc yet.
        </p>
      </div>
    </Section>
  );
}
