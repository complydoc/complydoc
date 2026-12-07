import { Section, TextLink } from "@/components/Section";
import { LOAD_FACTS, LOAD_LINES, LOAD_SOURCE, type Run } from "@/data/load";
import { links } from "@/links";

const CODE = `import complydoc as cd

doc = cd.load("${LOAD_SOURCE}")
doc.text`;

function RunText({ run }: { run: Run }) {
  if (typeof run === "string") return <>{run}</>;
  if ("masked" in run)
    return (
      <span
        title={run.kind}
        className="rounded-sm bg-primary-soft px-1 text-primary-ink"
      >
        {run.masked}
      </span>
    );
  return (
    <span className="rounded-sm bg-warning-soft px-1 text-warning">
      {run.removed}
    </span>
  );
}

/** One call, and what it gave back for a real file. */
export function Load() {
  return (
    <Section
      id="load"
      title="One call before your model reads"
      lead={
        <>
          <code className="font-mono text-base">cd.load</code> reads every page
          with the cheapest reader that keeps it, masks personal data and takes
          out instructions hidden for a model. Nothing leaves your machine.{" "}
          <TextLink href={links.load}>How load works</TextLink>
        </>
      }
    >
      <div className="grid grid-cols-1 overflow-hidden rounded-2xl border bg-card lg:grid-cols-[2fr_3fr]">
        <pre className="min-w-0 overflow-x-auto border-b p-6 font-mono text-sm leading-7 lg:border-r lg:border-b-0 md:p-8">
          <code>{CODE}</code>
        </pre>
        <div className="flex min-w-0 flex-col">
          <ol className="flex flex-col gap-3 p-6 font-mono text-[13px] leading-6 md:p-8 md:text-sm">
            {LOAD_LINES.map((line, index) => (
              <li key={index} className="flex gap-4">
                <span className="w-10 shrink-0 text-muted-foreground">
                  p. {line.page}
                </span>
                <span className="min-w-0 [overflow-wrap:anywhere]">
                  {line.runs.map((run, i) => (
                    <RunText key={i} run={run} />
                  ))}
                </span>
              </li>
            ))}
          </ol>
          <dl className="mt-auto grid border-t sm:grid-cols-3">
            {LOAD_FACTS.map((fact) => (
              <div
                key={fact.name}
                className="flex flex-col gap-1 border-b p-6 sm:border-r sm:border-b-0 last:border-0"
              >
                <dt className="font-mono text-sm text-muted-foreground">
                  {fact.name}
                </dt>
                <dd className="font-mono text-2xl">{fact.value}</dd>
                <dd className="text-sm text-pretty text-muted-foreground">
                  {fact.note}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
      <p className="mt-6 text-sm text-muted-foreground">
        The real output for one of the sample files, with Veil 1 Mini
        downloaded.
      </p>
    </Section>
  );
}
