import { useEffect, useRef, useState } from "react";
import { Marked } from "@/components/Marked";
import { cn } from "@/lib/utils";
import { Page, PlainHeader } from "@/pages/Page";

type DocPage = { n: number; w: number; h: number; text: string };
type Doc = {
  id: string;
  name: string;
  title: string;
  source: string;
  pages: DocPage[];
  facts: { pages: number; seconds: number; masked: number; unread: number[] };
};

/** The two filings, in the order of the tabs. Each is one file of page texts and a folder of page pictures. */
const TABS = [
  { id: "annual-report", name: "Annual report" },
  { id: "lease", name: "Lease agreement" },
];

/** Mounts its children only once the row is near the screen, so a hundred pages cost a hundred empty boxes. */
function Near({ children, className }: { children: React.ReactNode; className?: string }) {
  const ref = useRef<HTMLLIElement>(null);
  const [near, setNear] = useState(false);
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const watch = new IntersectionObserver(([entry]) => entry?.isIntersecting && setNear(true), {
      rootMargin: "1500px 0px",
    });
    watch.observe(node);
    return () => watch.disconnect();
  }, []);
  return (
    <li ref={ref} className={cn(className, !near && "min-h-[46rem]")}>
      {near ? children : null}
    </li>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 border-t border-foreground/20 pt-4">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="font-mono text-3xl tabular-nums">{value}</dd>
    </div>
  );
}

function Viewer({ doc }: { doc: Doc }) {
  const { facts } = doc;
  const unread = facts.unread.length;
  return (
    <div className="flex flex-col gap-10">
      <div className="flex flex-col gap-3">
        <p className="text-2xl font-medium tracking-tight">{doc.title}</p>
        <p className="text-muted-foreground">
          Public filing from{" "}
          <a href={doc.source} className="underline underline-offset-4 hover:text-foreground">
            SEC EDGAR
          </a>
          , printed to PDF. Every page below is as cd.load returned it, nothing edited.
        </p>
      </div>
      <dl className="grid grid-cols-2 gap-6 md:grid-cols-4">
        <Fact label="Pages" value={String(facts.pages)} />
        <Fact label="Load time" value={`${facts.seconds} s`} />
        <Fact label="Values masked" value={String(facts.masked)} />
        <Fact label="Pages not read" value={String(unread)} />
      </dl>
      {unread > 0 && (
        <p className="max-w-3xl text-sm text-pretty text-muted-foreground">
          {unread === 1 ? "Page" : "Pages"} {facts.unread.join(" and ")} {unread === 1 ? "is" : "are"} a picture with no
          text. complydoc reports that and does not guess; the OCR option reads them.
        </p>
      )}
      <div className="overflow-hidden rounded-2xl border bg-card">
        <div className="hidden grid-cols-[5fr_7fr] border-b text-sm text-muted-foreground lg:grid">
          <span className="border-r px-8 py-3">As you see it</span>
          <span className="px-8 py-3">What your model gets</span>
        </div>
        <ol>
          {doc.pages.map((page) => (
            <Near key={page.n} className="grid grid-cols-1 border-b last:border-b-0 lg:grid-cols-[5fr_7fr]">
              <figure
                id={`${doc.id}-${page.n}`}
                className="flex min-w-0 scroll-mt-20 flex-col gap-2 bg-muted/40 p-6 md:px-8 lg:border-r"
              >
                <img
                  src={`${doc.id}/p${page.n}.webp`}
                  width={page.w}
                  height={page.h}
                  alt={`Page ${page.n} of the ${doc.name.toLowerCase()}`}
                  loading="lazy"
                  decoding="async"
                  className="w-full rounded-md border bg-white"
                />
                <figcaption className="text-sm text-muted-foreground">Page {page.n}</figcaption>
              </figure>
              <pre className="min-w-0 overflow-x-auto p-6 font-mono text-[12px] leading-5 whitespace-pre-wrap [overflow-wrap:anywhere] md:px-8">
                <code>
                  <Marked text={page.text} />
                </code>
              </pre>
            </Near>
          ))}
        </ol>
      </div>
    </div>
  );
}

/** Whole real documents, page by page, beside what cd.load returned for them. */
export function DocumentsPage() {
  const [id, setId] = useState(TABS[0]?.id ?? "");
  const [docs, setDocs] = useState<Record<string, Doc>>({});

  // The tab is kept in the address, so a link can point at one document.
  useEffect(() => {
    const fromHash = () => {
      const hash = window.location.hash.slice(1);
      const tab = TABS.find((t) => hash.startsWith(t.id));
      if (tab) setId(tab.id);
    };
    fromHash();
    window.addEventListener("hashchange", fromHash);
    return () => window.removeEventListener("hashchange", fromHash);
  }, []);

  useEffect(() => {
    if (docs[id]) return;
    fetch(`${id}.json`)
      .then((response) => response.json())
      .then((doc: Doc) => setDocs((all) => ({ ...all, [id]: doc })));
  }, [id, docs]);

  const doc = docs[id];
  return (
    <Page>
      <PlainHeader
        title="Whole documents"
        lead="Real filings, every page, next to what cd.load returns for them. Nothing here is written by hand."
      />
      <section aria-label="Documents" className="mx-auto max-w-[100rem] px-6 pt-16 pb-32 xl:px-12">
        <div role="tablist" className="mb-12 flex gap-8 border-b">
          {TABS.map((tab) => (
            <button
              type="button"
              key={tab.id}
              role="tab"
              aria-selected={tab.id === id}
              onClick={() => {
                setId(tab.id);
                history.replaceState(null, "", `#${tab.id}`);
              }}
              className={cn(
                "-mb-px border-b-2 pb-3 text-lg font-medium transition-colors",
                tab.id === id
                  ? "border-foreground text-foreground"
                  : "border-transparent text-muted-foreground hover:text-foreground",
              )}
            >
              {tab.name}
            </button>
          ))}
        </div>
        {doc ? <Viewer key={doc.id} doc={doc} /> : <p className="text-muted-foreground">Loading the pages.</p>}
        <p className="mt-10 max-w-3xl text-sm text-pretty text-muted-foreground">
          Default install. Veil 1 Mini, a separate download, also masks the names of people and companies. Filings are
          public documents.
        </p>
      </section>
    </Page>
  );
}
