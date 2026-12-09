import { useEffect, useRef, useState } from "react";
import { INSTRUCTION_ROWS, PARSEBENCH_2, PIIMB } from "@/data/results";
import { cn } from "@/lib/utils";
import { Page, PageHeader } from "@/pages/Page";
import { InstructionResults, PiiResults, RouterResults } from "@/sections/Results";

const ROUTER = PARSEBENCH_2.find((row) => row.fill === "brand");
const PII = PIIMB.find((row) => row.fill === "brand");
const [CAUGHT] = (INSTRUCTION_ROWS[0]?.cells[0] ?? "").split(" / ");

/** One tab for each area, each with the complydoc figure that opens it. */
const AREAS = [
  {
    id: "router",
    name: "Extraction router",
    figure: ROUTER?.value.toFixed(1),
    line: `on ParseBench 2 for ${ROUTER?.note} a page. LlamaParse Agentic scores the same at 1.25¢.`,
  },
  {
    id: "pii",
    name: "PII masking",
    figure: PII?.value.toFixed(1),
    line: `F1 on PIIMB for Veil 1 Mini, the highest of five detectors, with ${PII?.note} of text flagged wrongly.`,
  },
  {
    id: "instructions",
    name: "Hidden instructions",
    figure: CAUGHT,
    line: "of injections caught on held-out documents by Veil Instructions Mini, with no false alarms.",
  },
] as const;

type Area = (typeof AREAS)[number]["id"];

const areaOf = (hash: string): Area | undefined => AREAS.find((area) => area.id === hash.replace(/^#/, ""))?.id;

/** Where complydoc stands today, one area at a time. */
export function BenchmarksPage() {
  const [area, setArea] = useState<Area>("router");
  const tabs = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const follow = () => {
      const next = areaOf(window.location.hash);
      if (!next) return;
      setArea(next);
      requestAnimationFrame(() => tabs.current?.scrollIntoView({ block: "start" }));
    };
    follow();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  const choose = (next: Area) => {
    setArea(next);
    history.replaceState(null, "", `#${next}`);
  };

  return (
    <Page>
      <PageHeader
        title="Benchmarks"
        art="head-contributors"
        lead="Where complydoc stands today, on public benchmarks run the same way for every system."
      />
      <div ref={tabs} className="mx-auto max-w-[100rem] scroll-mt-14 px-6 pt-4 xl:px-12">
        <div role="tablist" aria-label="Benchmark area" className="grid gap-3 md:grid-cols-3 md:gap-4">
          {AREAS.map((item) => {
            const active = item.id === area;
            return (
              <button
                type="button"
                key={item.id}
                role="tab"
                id={`${item.id}-tab`}
                aria-selected={active}
                aria-controls={`${item.id}-panel`}
                onClick={() => choose(item.id)}
                className={cn(
                  "flex cursor-pointer flex-col gap-2 rounded-2xl border p-5 text-left text-sm transition-colors md:gap-4 md:p-8 md:text-base",
                  active
                    ? "border-brand bg-brand/10"
                    : "border-foreground/15 text-muted-foreground hover:border-foreground/40 hover:text-foreground",
                )}
              >
                <span className="text-sm font-medium text-foreground">{item.name}</span>
                <span
                  className={cn(
                    "text-4xl leading-none font-medium tracking-[-0.04em] tabular-nums md:text-6xl",
                    active ? "text-brand" : "text-foreground",
                  )}
                >
                  {item.figure}
                </span>
                <span className="max-w-xs text-pretty">{item.line}</span>
              </button>
            );
          })}
        </div>
      </div>
      <div id={`${area}-panel`} role="tabpanel" aria-labelledby={`${area}-tab`}>
        {area === "router" && <RouterResults title="Extraction router" tight />}
        {area === "pii" && <PiiResults tight />}
        {area === "instructions" && <InstructionResults tight />}
      </div>
    </Page>
  );
}
