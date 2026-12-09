import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

interface SectionProps {
  id: string;
  title: ReactNode;
  lead?: ReactNode;
  children: ReactNode;
  className?: string;
  /** Less space above and below, for a section that sits under tabs. */
  tight?: boolean;
}

/** One idea per section: the heading on the left, what it means on the right, then the evidence. */
export function Section({ id, title, lead, children, className, tight = false }: SectionProps) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={cn("scroll-mt-14", className)}>
      <div className={cn("mx-auto max-w-[100rem] px-6 xl:px-12", tight ? "py-12 md:py-16" : "py-24 md:py-32")}>
        <header className={cn("grid gap-6 md:grid-cols-2 md:gap-16", tight ? "mb-10" : "mb-14")}>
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
