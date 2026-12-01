import { ArrowUpRightIcon } from "@phosphor-icons/react";
import { PrintEdge } from "@/art/PrintFall";
import fieldDark from "@/assets/art/field-dark.webp";
import fieldLight from "@/assets/art/field-light.webp";
import { CopyButton } from "@/components/CopyButton";
import { Poster } from "@/components/Poster";
import { Button } from "@/components/ui/button";
import { links } from "@/links";

const STEPS = ["uv tool install complydoc", "complydoc audit ./documents", "complydoc ui"];

export function GetStarted() {
  return (
    <>
      <PrintEdge className="text-poster" />
      <section
        id="start"
        aria-labelledby="start-title"
        className="relative isolate flex flex-col overflow-hidden bg-poster xl:min-h-[min(100svh,62vw)]"
      >
        <div className="relative z-10 mx-auto w-full max-w-[100rem] px-6 pt-24 xl:px-12 xl:pt-[clamp(6rem,13svh,9rem)]">
          <div className="xl:grid xl:grid-cols-3 xl:gap-8">
            <div className="flex flex-col items-start gap-7 xl:col-start-3">
              <h2
                id="start-title"
                className="max-w-[10ch] text-[clamp(2.75rem,4.6vw,5rem)] leading-none font-medium tracking-[-0.045em]"
              >
                Run it on your own folder
              </h2>
              <p className="max-w-md text-lg leading-snug text-pretty">
                complydoc blocks network access while it reads documents, and each report records that.
              </p>
              <div className="flex w-full max-w-md items-start justify-between border-t border-foreground/25 pt-4">
                <pre className="font-mono text-sm leading-7">{STEPS.join("\n")}</pre>
                <CopyButton
                  text={STEPS.join("\n")}
                  label="Copy the three commands"
                  size="icon"
                  className="hover:bg-foreground/10 dark:hover:bg-foreground/10"
                />
              </div>
              <div className="flex flex-wrap items-center gap-6">
                <Button
                  size="lg"
                  asChild
                  className="h-12 bg-foreground px-6 text-base text-background hover:bg-foreground/85"
                >
                  <a href={links.docs}>
                    Read the docs
                    <ArrowUpRightIcon data-icon="inline-end" />
                  </a>
                </Button>
                <a href={links.github} className="font-medium underline underline-offset-4">
                  View on GitHub
                </a>
              </div>
            </div>
          </div>
        </div>
        <Poster
          falls
          light={fieldLight}
          dark={fieldDark}
          width={2640}
          height={1200}
          alt="An old filing cabinet in a meadow, plants growing out of its open drawer and three sheets flying off"
          className="pointer-events-none mt-8 h-[24rem] w-full md:h-auto object-[12%_100%] xl:absolute xl:inset-0 xl:-z-10 xl:mt-0 xl:size-full xl:object-[0%_100%]"
        />
      </section>
    </>
  );
}
