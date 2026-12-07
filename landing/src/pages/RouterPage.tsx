import { RouteMap } from "@/components/RouteMap";
import { Section, TextLink } from "@/components/Section";
import { ROUTED_DOCUMENTS, ROUTING_COST_USD, ROUTING_MODEL } from "@/data/routing";
import { cn } from "@/lib/utils";
import { links } from "@/links";
import { Page, PageHeader } from "@/pages/Page";
import { RouterResults } from "@/sections/Results";

const usd = (value: number) => `$${value.toFixed(3)}`;

/** How each page is decided, with a vision model available (the default). From docs/guides/routing.md. */
const RULES: { route: string; when: string }[] = [
  { route: "Text layer", when: "Pages with usable text" },
  {
    route: "Vision model",
    when: "Scans, unreadable text, tables with merged headers, and pages that are mostly picture",
  },
];

/** The readers a page can go to, cheapest first. */
const READERS: { name: string; cost: string; good: string }[] = [
  {
    name: "Text layer",
    cost: "Free, instant",
    good: "Pages typed into the file, with text a model can read as it is.",
  },
  { name: "Local OCR", cost: "Free, on your CPU", good: "Scans and photos with no text in the file." },
  {
    name: "Vision model",
    cost: "Cents a page",
    good: "Tables with merged headers, charts, forms and pages that are mostly picture.",
  },
];

/** What it takes into account for each page, before choosing. */
const SIGNALS = [
  "How much of the page is text, and how much is picture",
  "Whether the text layer reads as words or as broken characters",
  "Tables, and whether their headers span several columns",
  "A small model that predicts the score each reader would get on the page",
];

/** The four prices a plan quotes, for the sample folder. */
const PRICES: { label: string; value: number }[] = [
  { label: "By the route each page needs", value: ROUTING_COST_USD.routed },
  { label: "Every page from its text layer", value: ROUTING_COST_USD.text_layer },
  { label: "Every page as an image to a vision model", value: ROUTING_COST_USD.vision },
];

function RuleTable({ rows }: { rows: { route: string; when: string }[] }) {
  return (
    <dl className="flex flex-col border-t">
      {rows.map((row) => (
        <div key={row.route} className="grid gap-1 border-b py-4 sm:grid-cols-[8rem_1fr] sm:gap-6">
          <dt className="font-medium">{row.route}</dt>
          <dd className="text-pretty text-muted-foreground">{row.when}</dd>
        </div>
      ))}
    </dl>
  );
}

export function RouterPage() {
  return (
    <Page>
      <PageHeader
        title="The router"
        art="head-router"
        lead="The router reads each page with the cheapest reader that keeps its content, and records why."
      />

      <section aria-label="A routed folder">
        <figure className="mx-auto flex max-w-[100rem] flex-col gap-14 px-6 py-24 md:py-32 xl:px-12">
          <div className="grid gap-14 lg:grid-cols-[7fr_5fr] lg:gap-20">
            <div className="flex flex-col gap-8 border-t border-foreground/20 pt-8">
              <p className="text-2xl font-medium tracking-tight md:text-3xl">The route of every page</p>
              <RouteMap documents={ROUTED_DOCUMENTS} />
            </div>
            <div className="flex flex-col gap-8 border-t border-foreground/20 pt-8">
              <p className="text-2xl font-medium tracking-tight md:text-3xl">The cost with {ROUTING_MODEL}</p>
              <dl className="flex flex-col border-t border-border">
                {PRICES.map((price, i) => (
                  <div
                    key={price.label}
                    className={cn(
                      "flex items-baseline justify-between gap-4 border-b border-border py-3",
                      i === 0 ? "font-medium" : "text-muted-foreground",
                    )}
                  >
                    <dt>{price.label}</dt>
                    <dd className="tabular-nums">{usd(price.value)}</dd>
                  </div>
                ))}
              </dl>
            </div>
          </div>
          <figcaption className="text-muted-foreground">Hover a page to see the reason for its route.</figcaption>
        </figure>
      </section>

      <Section
        id="readers"
        title="Three readers, one choice per page"
        lead="The router sends each page to the cheapest reader that keeps its content, so a folder costs a fraction of reading every page with a vision model."
      >
        <div className="grid gap-4 md:grid-cols-3">
          {READERS.map((reader, i) => (
            <article key={reader.name} className="flex flex-col gap-3 border-t border-foreground/20 pt-6">
              <span className="font-mono text-sm text-muted-foreground">{i + 1}</span>
              <h3 className="text-2xl font-medium tracking-tight">{reader.name}</h3>
              <span className="font-mono text-sm">{reader.cost}</span>
              <p className="text-pretty text-muted-foreground">{reader.good}</p>
            </article>
          ))}
        </div>
      </Section>

      <Section id="rules" title="How it decides">
        <div className="flex flex-col gap-6">
          <RuleTable rows={RULES} />
          <ul className="flex flex-col gap-2 pt-4">
            {SIGNALS.map((signal) => (
              <li key={signal} className="flex gap-3 text-pretty">
                <span className="text-muted-foreground">·</span>
                {signal}
              </li>
            ))}
          </ul>
          <p className="flex gap-8">
            <TextLink href={links.routing}>The routing guide</TextLink>
            <TextLink href="../benchmarks/">The benchmarks</TextLink>
          </p>
        </div>
      </Section>

      <RouterResults title="Measured on public benchmarks" />
    </Page>
  );
}
