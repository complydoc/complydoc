import artDark from "@/assets/art/head-contributors-dark.webp";
import artLight from "@/assets/art/head-contributors-light.webp";
import { Page, PageHeader } from "@/pages/Page";
import { RouterMeasured } from "@/sections/Measured";

/** Every result, in one place: what the home page's summary and the menu lead to. */
export function BenchmarksPage() {
  return (
    <Page>
      <PageHeader
        title="Benchmarks"
        art={{ light: artLight, dark: artDark }}
        lead="We compare the router with other ways to read the same pages, on quality and on cost."
      />
      <RouterMeasured />
    </Page>
  );
}
