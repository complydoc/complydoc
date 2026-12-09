import type { ReactNode } from "react";
import { PrintEdge } from "@/art/PrintFall";
import { Poster } from "@/components/Poster";
import { TooltipProvider } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { Footer } from "@/sections/Footer";
import { Nav } from "@/sections/Nav";

/** A page in a folder of its own, one level below the landing page unless `home` says otherwise. */
export function Page({ children, home = "../" }: { children: ReactNode; home?: string }) {
  return (
    <TooltipProvider>
      <Nav home={home} />
      <main>{children}</main>
      <Footer home={home} />
    </TooltipProvider>
  );
}

interface PageHeaderProps {
  title: string;
  lead: ReactNode;
  /** The printed picture at the right, on the same flat colour as the header. */
  art?: string;
  children?: ReactNode;
}

/** The top of a page: what it is for, on a flat poster colour that runs under the nav bar. */
export function PageHeader({ title, lead, art, children }: PageHeaderProps) {
  return (
    <>
      <section
        id="top"
        aria-labelledby="page-title"
        className={cn(
          "relative isolate -mt-[57px] flex flex-col overflow-hidden bg-poster",
          art && "xl:min-h-[min(38rem,46vw)]",
        )}
      >
        <div className="relative z-10 mx-auto flex w-full max-w-[100rem] flex-1 flex-col items-start justify-center px-6 pt-32 pb-16 xl:px-12 xl:pb-40">
          <h1
            id="page-title"
            className="max-w-[14ch] text-[clamp(3rem,5vw,5.5rem)] leading-[0.98] font-medium tracking-[-0.045em] text-balance"
          >
            {title}
          </h1>
          <p className="mt-6 max-w-[29rem] text-lg leading-snug text-pretty xl:text-xl xl:leading-snug">{lead}</p>
          {children && <div className="mt-8">{children}</div>}
        </div>
        {art && (
          <Poster
            eager
            width={2400}
            height={860}
            name={art}
            alt=""
            className="pointer-events-none -mt-8 h-60 w-full [--at:100%_100%] md:h-80 xl:absolute xl:inset-0 xl:-z-10 xl:mt-0 xl:size-full"
          />
        )}
      </section>
      <PrintEdge className="text-background" />
    </>
  );
}

/** A quiet top for pages of results and lists: the title and one line, on the page colour. */
export function PlainHeader({ title, lead }: { title: string; lead: ReactNode }) {
  return (
    <header className="-mt-[57px] bg-background pt-36 md:pt-44">
      <div className="mx-auto flex max-w-[100rem] flex-col gap-6 px-6 xl:px-12">
        <h1 className="text-[clamp(3rem,5vw,5rem)] leading-none font-medium tracking-[-0.045em]">{title}</h1>
        <p className="max-w-xl text-lg text-pretty text-muted-foreground">{lead}</p>
      </div>
    </header>
  );
}
