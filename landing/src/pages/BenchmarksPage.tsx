import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";
import { Page, PlainHeader } from "@/pages/Page";
import { InstructionResults, PiiResults, RouterResults } from "@/sections/Results";

const AREAS = [
  { id: "router", name: "Extraction router" },
  { id: "pii", name: "PII masking" },
  { id: "instructions", name: "Hidden instructions" },
] as const;

type Area = (typeof AREAS)[number]["id"];

const areaOf = (hash: string): Area | undefined => AREAS.find((a) => a.id === hash.replace(/^#/, ""))?.id;

/** Where complydoc stands now, one area at a time: what the home page's summary and the menu lead to. */
export function BenchmarksPage() {
  const [area, setArea] = useState<Area>("router");

  useEffect(() => {
    const follow = () => {
      const next = areaOf(window.location.hash);
      if (next) setArea(next);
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
      <PlainHeader
        title="Benchmarks"
        lead="complydoc on public benchmarks, run the same way for every system it is compared with."
      />
      <div className="sticky top-14 z-20 mt-12 bg-background md:mt-16">
        <div className="mx-auto max-w-[100rem] px-6 xl:px-12">
          <div
            role="tablist"
            aria-label="Area"
            className="flex gap-6 overflow-x-auto overflow-y-hidden [scrollbar-width:none] border-b sm:gap-8"
          >
            {AREAS.map((a) => (
              <button
                type="button"
                key={a.id}
                role="tab"
                aria-selected={a.id === area}
                aria-controls={`${a.id}-panel`}
                onClick={() => choose(a.id)}
                className={cn(
                  "-mb-px shrink-0 border-b-2 py-4 text-[0.9375rem] font-medium sm:text-base transition-colors",
                  a.id === area
                    ? "border-foreground text-foreground"
                    : "border-transparent text-muted-foreground hover:text-foreground",
                )}
              >
                {a.name}
              </button>
            ))}
          </div>
        </div>
      </div>
      <div id={`${area}-panel`} role="tabpanel">
        {area === "router" && <RouterResults title="Extraction router" quiet />}
        {area === "pii" && <PiiResults quiet />}
        {area === "instructions" && <InstructionResults quiet />}
      </div>
    </Page>
  );
}
