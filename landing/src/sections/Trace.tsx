import traceDark from "@/assets/screens/trace-dark.webp";
import traceLight from "@/assets/screens/trace-light.webp";
import { Screenshot } from "@/components/Screenshot";

/** The local viewer: where every page went and why. */
export function Trace() {
  return (
    <section aria-label="The report viewer">
      <div className="mx-auto flex max-w-[100rem] flex-col gap-10 px-6 pt-20 md:pt-28 xl:px-12">
        <p className="max-w-3xl text-2xl leading-snug font-medium tracking-[-0.02em] text-balance md:text-3xl">
          With state-of-the-art models for extraction routing, prompt injection
          flagging and PII masking, complydoc handles the boring part of
          document loading and gives you a pipeline you can inspect, improve
          and iterate on.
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
