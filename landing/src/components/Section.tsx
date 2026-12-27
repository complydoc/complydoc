import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

interface SectionProps {
  id: string;
  title: ReactNode;
  children: ReactNode;
  className?: string;
  /** Under a tab that already names it: the heading is kept for screen readers only. */
  quiet?: boolean;
}

/** One idea per section: the heading, then the evidence. */
export function Section({ id, title, children, className, quiet }: SectionProps) {
  if (quiet) {
    return (
      <section id={id} aria-labelledby={`${id}-title`} className={cn("scroll-mt-14", className)}>
        <div className="mx-auto max-w-[100rem] px-6 pt-16 pb-24 md:pt-20 md:pb-32 xl:px-12">
          <h2 id={`${id}-title`} className="sr-only">
            {title}
          </h2>
          {children}
        </div>
      </section>
    );
  }
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={cn("scroll-mt-14 last:pb-10 md:last:pb-14", className)}>
      <div className="mx-auto max-w-[100rem] px-6 xl:px-12 py-14 md:py-20">
        <header className="mb-8 md:mb-10">
          <h2
            id={`${id}-title`}
            className="max-w-4xl text-4xl leading-[1.05] font-medium tracking-[-0.035em] text-balance md:text-5xl"
          >
            {title}
          </h2>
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
