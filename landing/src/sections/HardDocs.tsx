import { useState } from "react";
import { Section } from "@/components/Section";
import { HARD_DOCS, type HardDoc } from "@/data/hardDocs";
import { cn } from "@/lib/utils";

/** Hard real documents: one page as a person sees it, and what complydoc took out of it. */
export function HardDocs() {
  const [first] = HARD_DOCS as [HardDoc, ...HardDoc[]];
  const [id, setId] = useState(first.id);
  const doc = HARD_DOCS.find((d) => d.id === id) ?? first;
  const total = doc.readers.reduce((sum, r) => sum + r.pages, 0);
  return (
    <Section
      id="documents"
      title="See how complydoc performs"
      lead="Hard documents, read end to end. One page as you see it, and what your model gets from it."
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
      <div className="grid grid-cols-1 overflow-hidden rounded-2xl border bg-card lg:grid-cols-2">
        <figure className="flex min-w-0 flex-col gap-3 border-b bg-muted/40 p-6 md:p-8 lg:border-r lg:border-b-0">
          <img
            src={doc.page.image}
            alt={doc.page.alt}
            loading="lazy"
            className="w-full rounded-md border bg-white shadow-sm"
          />
          <figcaption className="text-sm text-muted-foreground">
            Page {doc.page.number} · {doc.kind}
          </figcaption>
        </figure>
        <div className="flex min-w-0 flex-col">
          <pre className="min-w-0 overflow-x-auto p-6 font-mono text-[13px] leading-6 md:p-8">
            <code>{doc.output}</code>
          </pre>
          <div className="mt-auto flex flex-col gap-3 border-t p-6 md:p-8">
            <span className="text-sm text-muted-foreground">
              How the {total} pages were read
            </span>
            <div className="flex h-2 overflow-hidden rounded-full bg-muted">
              {doc.readers.map((r, i) => (
                <div
                  key={r.reader}
                  className={cn("h-full", ["bg-[#164e6b]", "bg-[#2b87b3]", "bg-brand"][i])}
                  style={{ width: `${(r.pages / total) * 100}%` }}
                />
              ))}
            </div>
            <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
              {doc.readers.map((r, i) => (
                <span key={r.reader} className="inline-flex items-center gap-2">
                  <span className={cn("size-2 rounded-full", ["bg-[#164e6b]", "bg-[#2b87b3]", "bg-brand"][i])} />
                  {r.reader} <span className="font-mono tabular-nums text-muted-foreground">{r.pages}</span>
                </span>
              ))}
            </div>
          </div>
          <dl className="grid grid-cols-2 border-t sm:grid-cols-4">
            {doc.facts.map((f) => (
              <div key={f.name} className="flex flex-col gap-1 border-r p-6 last:border-r-0 max-sm:[&:nth-child(2)]:border-r-0 max-sm:[&:nth-child(-n+2)]:border-b">
                <dt className="text-sm text-muted-foreground">{f.name}</dt>
                <dd className="font-mono text-2xl tabular-nums">{f.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </Section>
  );
}
