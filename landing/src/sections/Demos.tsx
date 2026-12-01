import type { ReactNode } from "react";
import { Section, TextLink } from "@/components/Section";
import { HiddenTextDemo } from "@/demos/HiddenTextDemo";
import { LoaderDiffDemo } from "@/demos/LoaderDiffDemo";
import { links } from "@/links";

/** The two things people need to see happen to believe: loaders disagree, and pages hide text. */
export function Demos() {
  return (
    <Section id="try" title="See what your model receives">
      <div className="flex flex-col gap-24">
        <Demo
          title="Two loaders read the same page differently"
          more={<TextLink href={links.compareLoaders}>Compare yours</TextLink>}
          text="PyPDF reads each column in turn. PDFPlumber reads across both and mixes the clauses."
        >
          <LoaderDiffDemo />
        </Demo>
        <Demo
          title="A CV with a hidden instruction"
          more={<TextLink href={links.hiddenContent}>How hidden text is found</TextLink>}
          text="The line is set at half a point. complydoc finds it and says why."
        >
          <HiddenTextDemo />
        </Demo>
      </div>
    </Section>
  );
}

function Demo({ title, text, more, children }: { title: string; text: string; more: ReactNode; children: ReactNode }) {
  return (
    <div className="grid items-center gap-8 lg:grid-cols-[2fr_3fr] lg:gap-16">
      <div className="flex flex-col gap-4">
        <h3 className="text-2xl font-medium tracking-tight md:text-3xl text-balance">{title}</h3>
        <p className="text-pretty text-foreground">
          {text} {more}
        </p>
      </div>
      {children}
    </div>
  );
}
