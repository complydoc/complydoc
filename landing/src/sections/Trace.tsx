import traceDark from "@/assets/screens/trace-dark.webp";
import traceLight from "@/assets/screens/trace-light.webp";
import { Screenshot } from "@/components/Screenshot";

/** The local viewer: where every page went and why. */
export function Trace() {
  return (
    <section aria-label="The report viewer">
      <div className="mx-auto flex max-w-[100rem] flex-col gap-10 px-6 py-14 md:py-20 xl:px-12">
        <p className="max-w-3xl text-2xl leading-snug font-medium tracking-[-0.02em] text-balance md:text-3xl">
          Every run leaves a report you can open: where the time went, what was found, and what each document costs to
          read.
        </p>
        <Screenshot
          src={{ dark: traceDark, light: traceLight }}
          className="shadow-none"
          alt="The viewer's dashboard for a run: where the time went step by step, readiness, the identifiers that need attention, the documents to look at first and what each one cost"
        />
      </div>
    </section>
  );
}
