import { Page, PageHeader } from "@/pages/Page";
import { RouterMeasured } from "@/sections/Measured";
import { InstructionResults, PiiResults, RouterResults } from "@/sections/Results";

/** Every result, in one place: what the home page's summary and the menu lead to. */
export function BenchmarksPage() {
  return (
    <Page>
      <PageHeader
        title="Benchmarks"
        art="head-contributors"
        lead="Public benchmarks, run the same way for every system we compare with."
      />
      <RouterResults />
      <PiiResults />
      <InstructionResults />
      <RouterMeasured />
    </Page>
  );
}
