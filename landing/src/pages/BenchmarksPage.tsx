import { useEffect, useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Page, PageHeader } from "@/pages/Page";
import { RouterMeasured } from "@/sections/Measured";
import { InstructionResults, PiiResults, RouterResults } from "@/sections/Results";

const AREAS = [
  { id: "router", label: "Router" },
  { id: "pii", label: "Personal data" },
  { id: "instructions", label: "Hidden instructions" },
];

const PANEL = "text-base data-[state=inactive]:hidden";

/** Every result, in one place, one tab an area. The address names the tab, so a link opens it. */
export function BenchmarksPage() {
  const [area, setArea] = useState("router");

  useEffect(() => {
    const follow = () => {
      const id = window.location.hash.slice(1);
      if (!AREAS.some((entry) => entry.id === id)) return;
      setArea(id);
      requestAnimationFrame(() => document.getElementById("areas")?.scrollIntoView());
    };
    follow();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  const choose = (id: string) => {
    setArea(id);
    window.history.replaceState(null, "", `#${id}`);
  };

  return (
    <Page>
      <PageHeader
        title="Benchmarks"
        art="head-contributors"
        lead="Public benchmarks, run the same way for every system we compare with."
      />
      <Tabs value={area} onValueChange={choose} className="gap-0">
        <div id="areas" className="mx-auto w-full max-w-[100rem] scroll-mt-16 px-6 pt-10 xl:px-12">
          <TabsList
            variant="line"
            aria-label="Benchmark area"
            className="w-full justify-start gap-4 overflow-x-auto border-b group-data-horizontal/tabs:h-12 sm:gap-6"
          >
            {AREAS.map((entry) => (
              <TabsTrigger
                key={entry.id}
                value={entry.id}
                className="flex-none px-0 text-sm group-data-horizontal/tabs:after:bottom-0 sm:text-base"
              >
                {entry.label}
              </TabsTrigger>
            ))}
          </TabsList>
        </div>
        <TabsContent value="router" forceMount className={PANEL}>
          <RouterResults />
          <RouterMeasured />
        </TabsContent>
        <TabsContent value="pii" forceMount className={PANEL}>
          <PiiResults />
        </TabsContent>
        <TabsContent value="instructions" forceMount className={PANEL}>
          <InstructionResults />
        </TabsContent>
      </Tabs>
    </Page>
  );
}
