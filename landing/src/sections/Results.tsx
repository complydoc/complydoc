import { ColumnChart, FigureCard } from "@/components/Figures";
import { Section, TextLink } from "@/components/Section";
import { ScoreCost } from "@/components/ScoreCost";
import { INSTRUCTION_MODELS, INSTRUCTION_ROWS, OLMOCR_BENCH, PARSEBENCH_2_COST, PIIMB, SPY } from "@/data/results";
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

/** The router on ParseBench 2 and olmOCR-bench, against other routers and readers. */
export function RouterResults({ title = "Router", quiet = false }: { title?: string; quiet?: boolean } = {}) {
  return (
    <Section
      id="router"
      quiet={quiet}
      title={title}
      lead="Pages sent to the reader that suits them, so a folder costs less than reading every page with the best reader."
    >
      <div className="flex flex-col gap-4">
        <Highlights
          items={[
            ["88.5", "on ParseBench 2, the score of LlamaParse Agentic"],
            ["0.87¢", "a page, against 1.25¢ for LlamaParse Agentic"],
            ["+3.4", "points over the rules on olmOCR-bench, which it never saw"],
          ]}
        />
        <FigureCard
          title="More score for each cent"
          line="ParseBench 2, 4,296 pages, scored by its own scorer. Score out of 100 against US cents per page, on a log scale. The blue line joins complydoc's best choices."
        >
          <ScoreCost points={PARSEBENCH_2_COST} />
        </FigureCard>
        <FigureCard
          title="On olmOCR-bench, which it never saw"
          line="Text layer or GLM-OCR, 25% of pages sent, scored by the benchmark's unit tests."
        >
          <ColumnChart unit="" columns={OLMOCR_BENCH} heads={["Choice", "Score"]} />
        </FigureCard>
        <p className={FOOTNOTE}>
          The router learned from ParseBench 2 on different files of the same kinds, so that result is in the
          distribution. olmOCR-bench is the check on documents it has not seen, and the gain there is smaller. The steps
          are in{" "}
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
export function PiiResults({ quiet = false }: { quiet?: boolean } = {}) {
  return (
    <Section
      id="pii"
      quiet={quiet}
      title="Personal data"
      lead="Veil 1 Mini finds names, numbers and addresses on a CPU. It flags the least text wrongly, and it is not the best at everything."
    >
      <div className="flex flex-col gap-4">
        <Highlights
          items={[
            ["71.6", "F1 on PIIMB, first of the five detectors"],
            ["2.2%", "of text flagged wrongly, the least of the five"],
            ["54.3", "F1 on SPY legal and medical texts, also first"],
          ]}
        />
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
export function InstructionResults({ quiet = false }: { quiet?: boolean } = {}) {
  return (
    <Section
      id="instructions"
      quiet={quiet}
      title="Hidden instructions"
      lead="Text in a document that tries to direct the model reading it. The classifier works alongside complydoc's checks of how the text is shown."
    >
      <div className="flex flex-col gap-4">
        <Highlights
          items={[
            ["99.6%", "of injections caught in held-out documents"],
            ["0%", "false alarms on the same documents"],
            ["96%", "caught in Portuguese, with half the false alarms of the next best"],
          ]}
        />
        <FigureCard
          title="Fewest false alarms on real documents"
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
