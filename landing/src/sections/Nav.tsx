import { ArrowUpRightIcon } from "@phosphor-icons/react";
import { useEffect, useState } from "react";
import { Logo } from "@/components/Logo";
import { ModeToggle } from "@/components/ModeToggle";
import { Button } from "@/components/ui/button";
import { useTheme } from "@/hooks/useTheme";
import { cn } from "@/lib/utils";
import { links, VEIL, VERSION } from "@/links";

/** The pages besides this one, each in a folder of its own. */
const PAGES = [
  { href: "router/", label: "Router" },
  { href: "security/", label: "Security" },
  { href: "gateway/", label: "Gateway" },
  { href: "documents/", label: "Documents" },
  { href: "benchmarks/", label: "Benchmarks" },
  { href: "contributors/", label: "Contributors" },
];

/**
 * A thin bar across the top, as in the viewer: the mark, where to go, the theme at the right.
 *
 * `home` is the way back to the landing page from the page showing the bar:
 * empty on it, `../` on a page in a folder of its own.
 */
export function Nav({ home = "" }: { home?: string }) {
  const { dark, toggle } = useTheme();
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const sync = () => setScrolled(window.scrollY > 24);
    sync();
    window.addEventListener("scroll", sync, { passive: true });
    return () => window.removeEventListener("scroll", sync);
  }, []);

  const overPoster = !scrolled;
  return (
    <header
      className={cn("sticky top-0 z-40 border-b", overPoster ? "border-transparent bg-transparent" : "bg-background")}
    >
      <div className={cn("mx-auto flex h-14 items-center gap-6 px-6", "max-w-[100rem] xl:px-12")}>
        <a
          href={home || "#top"}
          data-page={home ? "" : undefined}
          aria-label={home ? "complydoc, home" : "complydoc, back to the top"}
          className="flex h-10 shrink-0 items-center"
        >
          <Logo withName={false} size={22} />
        </a>
        <nav aria-label="Pages" className="hidden items-center gap-1 md:flex">
          {PAGES.map((page) => (
            <Button key={page.href} variant="ghost" size="sm" asChild>
              <a href={`${home}${page.href}`} data-page={page.href.startsWith("#") ? undefined : ""}>
                {page.label}
              </a>
            </Button>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-1">
          <a
            href={links.changelog}
            className="hidden px-2 text-sm text-foreground tabular-nums hover:text-foreground md:inline"
          >
            v{VERSION}
          </a>
          <Button variant="ghost" size="sm" asChild>
            <a href={VEIL}>
              Meet Veil
              <ArrowUpRightIcon aria-hidden="true" />
            </a>
          </Button>
          <Button variant="ghost" size="sm" asChild>
            <a href={links.docs}>Docs</a>
          </Button>
          <Button variant="ghost" size="sm" asChild className="hidden sm:inline-flex">
            <a href={links.github}>GitHub</a>
          </Button>
          <ModeToggle dark={dark} onToggle={toggle} />
        </div>
      </div>
    </header>
  );
}
