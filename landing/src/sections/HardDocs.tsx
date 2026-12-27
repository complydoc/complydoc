import { useState } from "react";
import { Marked } from "@/components/Marked";
import { Section, TextLink } from "@/components/Section";
import { HARD_DOCS, type HardDoc } from "@/data/hardDocs";
import { cn } from "@/lib/utils";

/** Whether complydoc masked or removed something on the page. */
const changed = (text: string) => /•|\[hidden text removed\]/.test(text);

/** The page a document opens on: the first one complydoc changed. */
const opening = (doc: HardDoc) => (doc.pages.find((page) => changed(page.text)) ?? doc.pages[0])?.number ?? 1;

/** Real documents, one page at a time, beside what the model gets. */
export function HardDocs() {
  const [first] = HARD_DOCS as [HardDoc, ...HardDoc[]];
  const [doc, setDoc] = useState(first);
  const [number, setNumber] = useState(opening(first));
  const page = doc.pages.find((p) => p.number === number) ?? doc.pages[0];
  if (!page) return null;
  return (
    <Section id="documents" title="What your model gets">
      <div className="mb-6 flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div role="tablist" aria-label="Document" className="flex flex-wrap gap-2">
          {HARD_DOCS.map((d) => (
            <button
              type="button"
              key={d.id}
              role="tab"
              aria-selected={d.id === doc.id}
              onClick={() => {
                setDoc(d);
                setNumber(opening(d));
              }}
              className={cn(
                "h-9 cursor-pointer rounded-full border px-4 text-sm font-medium transition-colors",
                d.id === doc.id
                  ? "border-foreground bg-foreground text-background"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              {d.name}
            </button>
          ))}
        </div>
        <p className="text-sm text-muted-foreground">{doc.kind}</p>
      </div>
      <div className="grid overflow-hidden rounded-2xl border bg-card lg:grid-cols-[minmax(0,5fr)_minmax(0,8fr)]">
        <div className="flex min-w-0 flex-col gap-5 border-b bg-muted/40 p-6 md:p-8 lg:border-r lg:border-b-0">
          <img
            src={page.image}
            alt={`Page ${page.number} of the ${doc.name.toLowerCase()}`}
            loading="lazy"
            decoding="async"
            className="w-full rounded-md border bg-white"
          />
          <nav aria-label="Pages of the document" className="flex flex-wrap items-center gap-1">
            <span className="mr-2 text-sm text-muted-foreground">Page</span>
            {doc.pages.map((p) => (
              <button
                type="button"
                key={p.number}
                aria-label={`Page ${p.number}${changed(p.text) ? ", changed by complydoc" : ""}`}
                aria-current={p.number === page.number ? "page" : undefined}
                onClick={() => setNumber(p.number)}
                className={cn(
                  "relative size-8 cursor-pointer rounded-md text-sm tabular-nums transition-colors",
                  p.number === page.number
                    ? "bg-foreground text-background"
                    : "text-muted-foreground hover:bg-foreground/5 hover:text-foreground",
                )}
              >
                {p.number}
                {changed(p.text) && (
                  <span aria-hidden="true" className="absolute top-1 right-1 size-1.5 rounded-full bg-brand" />
                )}
              </button>
            ))}
          </nav>
        </div>
        <div className="flex min-w-0 flex-col justify-between">
          <pre className="min-w-0 p-6 font-mono text-[13px] leading-6 whitespace-pre-wrap [overflow-wrap:anywhere] md:p-8">
            <code>
              <Marked text={page.text} />
            </code>
          </pre>
          <dl className="grid grid-cols-3 border-t">
            {doc.facts.map((fact) => (
              <div key={fact.name} className="flex min-w-0 flex-col gap-1 border-l px-4 py-5 first:border-l-0 md:px-8">
                <dt className="font-mono text-xs text-muted-foreground sm:text-sm">{fact.name}</dt>
                <dd className="font-mono text-xl tabular-nums">{fact.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
      <p className="mt-6 max-w-3xl text-sm text-pretty text-muted-foreground">
        Real cd.load output, with the default install. Veil 1 Mini, a separate download, also masks the names of people
        and companies. <TextLink href="documents/">See two whole filings</TextLink>
      </p>
    </Section>
  );
}
