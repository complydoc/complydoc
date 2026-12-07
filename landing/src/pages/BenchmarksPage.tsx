import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import { Page, PageHeader } from "@/pages/Page";
import { RouterMeasured } from "@/sections/Measured";
import { InstructionResults, PiiResults, RouterResults } from "@/sections/Results";

const AREAS = [
  { id: "router", name: "Extraction router", hashes: ["router", "measured", "pages"] },
  { id: "pii", name: "PII masking", hashes: ["pii"] },
  { id: "instructions", name: "Hidden instructions", hashes: ["instructions"] },
] as const;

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
        lead="Public benchmarks, run the same way for every system we compare with."
      />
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
        {area === "router" && (
          <>
            <RouterResults title="Extraction router" />
            <RouterMeasured />
          </>
        )}
        {area === "pii" && <PiiResults />}
        {area === "instructions" && <InstructionResults />}
      </div>
    </Page>
  );
}
