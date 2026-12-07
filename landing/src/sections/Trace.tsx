import traceDark from "@/assets/screens/trace-dark.webp";
import traceLight from "@/assets/screens/trace-light.webp";
import { Screenshot } from "@/components/Screenshot";

/** The local viewer: where every page went and why. */
export function Trace() {
  return (
    <section aria-label="The report viewer">
      <div className="mx-auto flex max-w-[100rem] flex-col gap-14 px-6 pt-24 md:pt-32 xl:px-12">
        <p className="max-w-4xl text-4xl leading-[1.05] font-medium tracking-[-0.035em] text-balance md:text-5xl">
          See how every page was read: which reader, what was masked, what it
          cost.
        </p>
        <Screenshot
          src={{ dark: traceDark, light: traceLight }}
          className="shadow-none"
          alt="The viewer's dashboard for a run: where the time went step by step, readiness, the identifiers that need attention, the documents to look at first and what each one cost"
        />
        <p className="-mt-8 text-sm text-muted-foreground">
          complydoc runs on your machine, needs no account or API key, and is
          MIT licensed.
        </p>
      </div>
    </section>
  );
}
