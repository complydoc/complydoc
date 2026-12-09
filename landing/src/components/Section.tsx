import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

interface SectionProps {
  id: string;
  title: ReactNode;
  lead?: ReactNode;
  children: ReactNode;
  className?: string;
  /** Under a tab that already names it: the heading is kept for screen readers only. */
  quiet?: boolean;
}

/** One idea per section: the heading on the left, what it means on the right, then the evidence. */
export function Section({ id, title, lead, children, className, quiet }: SectionProps) {
  if (quiet) {
    return (
      <section id={id} aria-labelledby={`${id}-title`} className={cn("scroll-mt-14", className)}>
        <div className="mx-auto max-w-[100rem] px-6 pt-16 pb-24 md:pt-20 md:pb-32 xl:px-12">
          <h2 id={`${id}-title`} className="sr-only">
            {title}
          </h2>
          {lead && <p className="mb-12 max-w-2xl text-lg text-pretty text-muted-foreground">{lead}</p>}
          {children}
        </div>
      </section>
    );
  }
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={cn("scroll-mt-14", className)}>
      <div className="mx-auto max-w-[100rem] px-6 xl:px-12 py-24 md:py-32">
        <header className="mb-14 grid gap-6 md:grid-cols-2 md:gap-16">
          <div className="flex flex-col gap-4">
            <h2
              id={`${id}-title`}
              className="text-4xl leading-[1.05] font-medium tracking-[-0.035em] text-balance md:text-5xl"
            >
              {title}
            </h2>
          </div>
          {lead && <p className="text-lg text-pretty text-foreground md:pt-1">{lead}</p>}
        </header>
        {children}
      </div>
    </section>
  );
}

/** A link in running text. */
export function TextLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} className="font-medium text-foreground underline underline-offset-4 hover:text-primary">
      {children}
    </a>
  );
}
