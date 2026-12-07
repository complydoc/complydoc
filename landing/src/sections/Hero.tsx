import { ArrowUpRightIcon } from "@phosphor-icons/react";
import { PrintEdge } from "@/art/PrintFall";
import { CopyButton } from "@/components/CopyButton";
import { Poster } from "@/components/Poster";
import { Button } from "@/components/ui/button";
import { links } from "@/links";

const INSTALL = "uv tool install complydoc";

export function Hero() {
  return (
    <>
      <section
        id="top"
        aria-labelledby="hero-title"
        className="relative isolate -mt-[57px] flex flex-col overflow-hidden bg-poster text-foreground xl:min-h-[min(100svh,62vw)]"
      >
        <div className="relative z-10 mx-auto flex w-full max-w-[100rem] flex-col items-start px-6 pt-32 xl:px-12 xl:pt-[clamp(8rem,21svh,14rem)]">
          <h1
            id="hero-title"
            className="max-w-[13ch] text-[clamp(3rem,5.6vw,6.25rem)] leading-[0.98] font-medium tracking-[-0.045em]"
          >
            Secure, efficient and cheap document loading.
          </h1>
          <p className="mt-7 max-w-[30rem] text-lg leading-snug text-pretty xl:text-xl xl:leading-snug">
            With state-of-the-art models for extraction routing, prompt
            injection flagging and PII masking, complydoc handles the boring
            part of document loading and gives you a pipeline you can inspect,
            improve and iterate on.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-4">
            <Button
              size="lg"
              asChild
              className="h-12 bg-foreground px-6 text-base text-background hover:bg-foreground/85"
            >
              <a href={links.docs}>
                Get started
                <ArrowUpRightIcon data-icon="inline-end" />
              </a>
            </Button>
            <span className="inline-flex items-center gap-1 font-mono text-sm">
              {INSTALL}
              <CopyButton
                text={INSTALL}
                label="Copy the install command"
                size="icon"
                className="hover:bg-foreground/10 dark:hover:bg-foreground/10"
              />
            </span>
          </div>
        </div>
        <Poster
          eager
          name="hero"
          alt="A person in a meadow looks up at a cliff made of stacked paper, with a two-leaved plant growing from the top"
          className="pointer-events-none mt-4 h-[26rem] w-full md:-mt-32 md:h-auto [--at:84%_100%] xl:absolute xl:inset-0 xl:-z-10 xl:mt-0 xl:size-full xl:[--at:100%_100%]"
        />
      </section>
      <PrintEdge className="text-background" />
    </>
  );
}
