import { useState } from "react";
import { Section } from "@/components/Section";
import { HARD_DOCS, type HardDoc } from "@/data/hardDocs";
import { cn } from "@/lib/utils";

const SHADES = ["bg-[#164e6b]", "bg-[#2b87b3]", "bg-brand"];

/** Marks what complydoc changed in a page's text: masked values and removed passages. */
function Marked({ text }: { text: string }) {
  const parts = text.split(/(\[hidden text removed\]|[•][•\s\-]*[•](?:[\s\-]?\d+)*)/g);
  return (
    <>
      {parts.map((part, i) =>
        i % 2 === 0 ? (
          part
        ) : part.startsWith("[") ? (
          <span key={i} className="rounded-sm bg-warning-soft px-1 text-warning">
            {part}
          </span>
        ) : (
          <span key={i} className="rounded-sm bg-primary-soft px-0.5 text-primary-ink">
            {part}
          </span>
        ),
      )}
    </>
  );
}

/** Whole real documents: every page as a person sees it, beside what the model gets. */
export function HardDocs() {
  const [first] = HARD_DOCS as [HardDoc, ...HardDoc[]];
  const [id, setId] = useState(first.id);
  const doc = HARD_DOCS.find((d) => d.id === id) ?? first;
  const total = doc.readers.reduce((sum, r) => sum + r.pages, 0);
  return (
    <Section
      id="documents"
      title="See complydoc in action"
      lead="Whole documents, read end to end. Every page as you see it, beside what your model gets."
    >
      <div role="tablist" className="mb-6 flex flex-wrap gap-2">
        {HARD_DOCS.map((d) => (
          <button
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
          <div className="flex min-w-0 flex-col gap-3 p-6 md:px-8">
            <span className="text-sm text-muted-foreground">{doc.kind}</span>
            <div className="flex h-2 overflow-hidden rounded-full bg-muted">
              {doc.readers.map((r, i) => (
                <div key={r.reader} className={cn("h-full", SHADES[i])} style={{ width: `${(r.pages / total) * 100}%` }} />
              ))}
            </div>
            <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
              {doc.readers.map((r, i) => (
                <span key={r.reader} className="inline-flex items-center gap-2">
                  <span className={cn("size-2 rounded-full", SHADES[i])} />
                  {r.reader} <span className="font-mono text-muted-foreground tabular-nums">{r.pages}</span>
                </span>
              ))}
            </div>
          </div>
          <dl className="grid grid-cols-2 border-t sm:grid-cols-4 lg:border-t-0 lg:border-l">
            {doc.facts.map((f) => (
              <div key={f.name} className="flex min-w-28 flex-col gap-1 p-6">
                <dt className="text-sm text-muted-foreground">{f.name}</dt>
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
    </Section>
  );
}
