import type { ReactNode } from "react";

/** A step-by-step drawing, with its columns on the page's own grid. */
export function FlowBand({ label, note, children }: { label: string; note: ReactNode; children: ReactNode }) {
  return (
    <section aria-label={label}>
      <figure className="mx-auto flex max-w-[100rem] flex-col gap-14 px-6 py-24 md:py-32 xl:px-12">
        <ol className="grid gap-y-14 lg:auto-cols-fr lg:grid-flow-col">{children}</ol>
        <figcaption className="max-w-2xl text-pretty text-muted-foreground">{note}</figcaption>
      </figure>
    </section>
  );
}

interface FlowStepProps {
  title: string;
  line: string;
  /** The step this page is about: its dot is filled with the brand blue. */
  focus?: boolean;
  children: ReactNode;
}

export function FlowStep({ title, line, focus = false, children }: FlowStepProps) {
  return (
    <li className="group relative flex flex-col gap-6 border-l border-foreground/20 pl-8 lg:border-t lg:border-l-0 lg:pt-10 lg:pr-10 lg:pl-0">
      <span
        aria-hidden="true"
        className={
          focus
            ? "absolute top-1 -left-[7px] size-[13px] rounded-full bg-brand lg:-top-[7px] lg:left-0"
            : "absolute top-1 -left-[7px] size-[13px] rounded-full border-2 border-foreground/50 bg-background lg:-top-[7px] lg:left-0"
        }
      />
      <div className="flex flex-col gap-2">
        <p className="text-2xl font-medium tracking-tight md:text-3xl">{title}</p>
        <p className="text-pretty text-muted-foreground">{line}</p>
      </div>
      {children}
    </li>
  );
}

/** The lines of a step, divided by hairlines. */
export function FlowList({ items }: { items: { key: string; content: ReactNode }[] }) {
  return (
    <ul className="flex flex-col border-t border-border">
      {items.map((item) => (
        <li key={item.key} className="flex items-center gap-3 border-b border-border py-3">
          {item.content}
        </li>
      ))}
    </ul>
  );
}
