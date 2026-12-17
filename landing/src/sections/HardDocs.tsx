import { useState } from "react";
import { Marked } from "@/components/Marked";
import { Section, TextLink } from "@/components/Section";
import { HARD_DOCS, type HardDoc } from "@/data/hardDocs";
import { cn } from "@/lib/utils";

/** Whole real documents: every page as a person sees it, beside what the model gets. */
export function HardDocs() {
  const [first] = HARD_DOCS as [HardDoc, ...HardDoc[]];
  const [id, setId] = useState(first.id);
  const doc = HARD_DOCS.find((d) => d.id === id) ?? first;
  return (
    <Section id="documents" title="See complydoc in action">
      <div role="tablist" className="mb-6 flex flex-wrap gap-2">
        {HARD_DOCS.map((d) => (
          <button
            type="button"
            key={d.id}
            role="tab"
            aria-selected={d.id === id}
            onClick={() => setId(d.id)}
            className={cn(
              "h-9 rounded-full border px-4 text-sm font-medium transition-colors",
              d.id === id
                ? "border-foreground bg-foreground text-background"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            {d.name}
          </button>
        ))}
      </div>
      <div className="overflow-hidden rounded-2xl border bg-card">
        <div className="grid grid-cols-1 border-b lg:grid-cols-[1fr_auto]">
          <div className="flex min-w-0 flex-col justify-center gap-2 p-6 md:px-8">
            <span className="text-sm text-muted-foreground">{doc.kind}</span>
          </div>
          <dl className="grid grid-cols-3 border-t lg:border-t-0 lg:border-l">
            {doc.facts.map((f) => (
              <div key={f.name} className="flex min-w-0 flex-col gap-1 px-3 py-5 first:pl-6 sm:min-w-28 sm:p-6">
                <dt className="font-mono text-xs text-muted-foreground sm:text-sm">{f.name}</dt>
                <dd className="font-mono text-2xl tabular-nums">{f.value}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div className="hidden grid-cols-[2fr_3fr] border-b text-sm text-muted-foreground lg:grid">
          <span className="border-r px-8 py-3">As you see it</span>
          <span className="px-8 py-3">What your model gets</span>
        </div>
        <ol className="max-h-[46rem] overflow-y-auto">
          {doc.pages.map((page) => (
            <li key={page.number} className="grid grid-cols-1 border-b last:border-b-0 lg:grid-cols-[2fr_3fr]">
              <figure className="flex min-w-0 flex-col gap-2 bg-muted/40 p-6 md:px-8 lg:border-r">
                <img
                  src={page.image}
                  alt={`Page ${page.number} of the ${doc.name.toLowerCase()}`}
                  loading="lazy"
                  decoding="async"
                  className="w-full rounded-md border bg-white"
                />
                <figcaption className="text-sm text-muted-foreground">Page {page.number}</figcaption>
              </figure>
              <pre className="min-w-0 overflow-x-auto p-6 font-mono text-[12.5px] leading-6 whitespace-pre-wrap [overflow-wrap:anywhere] md:px-8">
                <code>
                  <Marked text={page.text} />
                </code>
              </pre>
            </li>
          ))}
        </ol>
      </div>
      <p className="mt-6 text-sm text-muted-foreground">
        Real cd.load output for two of the sample files, with the default install. Veil 1 Mini, a separate download,
        also masks the names of people and companies. <TextLink href="documents/">Whole filings, every page</TextLink>
      </p>
    </Section>
  );
}
