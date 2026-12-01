import { Page, PageHeader } from "@/pages/Page";
import { RouterMeasured } from "@/sections/Measured";

/** Every result, in one place: what the home page's summary and the menu lead to. */
export function BenchmarksPage() {
  return (
    <Page>
      <PageHeader
        title="Benchmarks"
        art="head-contributors"
        lead="We compare the router with other ways to read the same pages, on quality and on cost."
      />
      <RouterMeasured />
    </Page>
  );
}
