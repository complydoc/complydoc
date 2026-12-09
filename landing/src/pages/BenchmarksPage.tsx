import { useEffect, useRef, useState } from "react";
import { INSTRUCTION_ROWS, PARSEBENCH_2, PIIMB } from "@/data/results";
import { cn } from "@/lib/utils";
import { Page, PageHeader } from "@/pages/Page";
import { InstructionResults, PiiResults, RouterResults } from "@/sections/Results";

const AREAS = [
  { id: "router", name: "Extraction router", hashes: ["router"] },
  { id: "pii", name: "PII masking", hashes: ["pii"] },
  { id: "instructions", name: "Hidden instructions", hashes: ["instructions"] },
] as const;

const complydoc = (rows: { fill: string; label: string; value: number; note?: string }[]) =>
  rows.find((row) => row.fill === "brand");
const ROUTER = complydoc(PARSEBENCH_2);
const PII = complydoc(PIIMB);
const [CAUGHT] = (INSTRUCTION_ROWS[0]?.cells[0] ?? "").split(" / ");

const HEADLINES = [
  {
    area: "router",
    figure: ROUTER?.value.toFixed(1),
    line: `on ParseBench 2 for ${ROUTER?.note} a page. LlamaParse Agentic scores the same at 1.25¢.`,
  },
  {
    area: "pii",
    figure: PII?.value.toFixed(1),
    line: `F1 on PIIMB for Veil 1 Mini, the highest of five detectors, with ${PII?.note} of text flagged wrongly.`,
  },
  {
    area: "instructions",
    figure: CAUGHT,
    line: "of hidden instructions caught on held-out documents by Veil Instructions Mini, with no false alarms.",
  },
];

type Area = (typeof AREAS)[number]["id"];

function areaOf(hash: string): Area | undefined {
  const key = hash.replace(/^#/, "");
  return AREAS.find((a) => (a.hashes as readonly string[]).includes(key))?.id;
}

/** Every result, one area at a time: what the home page's summary and the menu lead to. */
export function BenchmarksPage() {
  const [area, setArea] = useState<Area>("router");
  const tabs = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const follow = (scroll: boolean) => {
      const next = areaOf(window.location.hash);
      if (!next) return;
      setArea(next);
      if (scroll) requestAnimationFrame(() => tabs.current?.scrollIntoView({ block: "start" }));
    };
    follow(true);
    const onHash = () => follow(true);
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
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
      <section aria-label="complydoc today">
        <div className="mx-auto max-w-[100rem] px-6 pt-16 pb-4 md:pt-24 xl:px-12">
          <ul className="grid gap-x-8 gap-y-10 md:grid-cols-3">
            {HEADLINES.map((item) => (
              <li key={item.area} className="flex flex-col gap-3 border-t pt-6">
                <a href={`#${item.area}`} className="group flex flex-col gap-3">
                  <span className="text-6xl leading-none font-medium tracking-[-0.04em] text-primary-ink tabular-nums md:text-7xl">
                    {item.figure}
                  </span>
                  <span className="max-w-xs text-pretty text-muted-foreground group-hover:text-foreground">
                    {item.line}
                  </span>
                </a>
              </li>
            ))}
          </ul>
        </div>
      </section>
      <div ref={tabs} className="sticky top-14 z-20 scroll-mt-14 border-b bg-background/90 backdrop-blur">
        <div role="tablist" className="mx-auto flex max-w-[100rem] gap-2 overflow-x-auto px-6 py-3 xl:px-12">
          {AREAS.map((a) => (
            <button
              type="button"
              key={a.id}
              role="tab"
              aria-selected={a.id === area}
              aria-controls={`${a.id}-panel`}
              onClick={() => choose(a.id)}
              className={cn(
                "h-9 shrink-0 rounded-full border px-3 text-sm sm:px-4 font-medium transition-colors",
                a.id === area
                  ? "border-foreground bg-foreground text-background"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              {a.name}
            </button>
          ))}
        </div>
      </div>
      <div id={`${area}-panel`} role="tabpanel">
        {area === "router" && <RouterResults title="Extraction router" />}
        {area === "pii" && <PiiResults />}
        {area === "instructions" && <InstructionResults />}
      </div>
    </Page>
  );
}
