/**
 * Two texts as a git diff, drawn by git-diff-view (MIT), the way GitHub draws one.
 *
 * Loaded only when a diff is opened: the library and its stylesheet are the
 * largest thing in the viewer, and most visits never ask for one.
 */
import { generateDiffFile } from "@git-diff-view/file";
import { DiffModeEnum, DiffView } from "@git-diff-view/react";
import "@git-diff-view/react/styles/diff-view-pure.css";
import { ArrowsInLineVerticalIcon, ArrowsOutLineVerticalIcon } from "@phosphor-icons/react";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { FindingRail } from "@/features/documents/detail/FindingRail";
import { useInlineMarks, type InlineFindings, type InlineMark, type MarkTick } from "@/hooks/useInlineMarks";
import { scrolledToEnd } from "@/lib/scrolledToEnd";
import { useIsDark } from "@/hooks/useIsDark";

export interface GitDiffProps {
  oldName: string;
  oldText: string;
  newName: string;
  newText: string;
  split: boolean;
  /** A page to scroll to; a new object each time it is asked for, so asking twice scrolls twice. */
  jump?: { page: number } | null;
  /** Called with the page whose lines are at the top of the view, as it scrolls. */
  onVisiblePage?: (page: number) => void;
  /** Findings to mark where they sit in the text. */
  inline?: InlineFindings;
  /** What leads the diff's header bar, such as which two readings it sets side by side. */
  lead?: ReactNode;
}

const NO_MARKS: InlineMark[] = [];

/** A page's first line, and whatever note follows its number. */
const MARKER = /^# Page (\d+)(?: · .*)?$/;

/** Every `# Page N` line drawn, as its page and element, in order down the view. */
function markers(container: HTMLElement): { page: number; element: Element }[] {
  const found: { page: number; element: Element }[] = [];
  const seen = new Set<number>();
  for (const element of container.querySelectorAll("*")) {
    if (element.childElementCount > 0) continue;
    const match = MARKER.exec(element.textContent?.trim() ?? "");
    // Split view draws each marker twice, once a side; the first is enough.
    if (match && !seen.has(Number(match[1]))) {
      seen.add(Number(match[1]));
      found.push({ page: Number(match[1]), element });
    }
  }
  return found;
}

/** Two readings that agree have no diff to draw, so their text is shown as it is. */
function SameText({ text }: { text: string }) {
  return (
    <div className="whitespace-pre-wrap px-5 py-4 text-sm leading-6">
      {text
        .replace(/\n$/, "")
        .split("\n")
        .map((line, index) =>
          MARKER.test(line) ? (
            <p key={index} className="mt-4 mb-1 text-xs font-medium text-muted-foreground first:mt-0">
              {line}
            </p>
          ) : (
            <p key={index}>{line}</p>
          ),
        )}
    </div>
  );
}

export default function GitDiff({
  oldName,
  oldText,
  newName,
  newText,
  split,
  jump,
  onVisiblePage,
  inline,
  lead,
}: GitDiffProps) {
  const scroller = useRef<HTMLDivElement>(null);
  const frame = useRef(0);
  const dark = useIsDark();
  const same = oldText === newText;
  const [unfolded, setUnfolded] = useState(false);
  const file = useMemo(() => {
    const diff = generateDiffFile(oldName, oldText, newName, newText, "plaintext", "plaintext");
    diff.initTheme(dark ? "dark" : "light");
    diff.init();
    diff.buildSplitDiffLines();
    diff.buildUnifiedDiffLines();
    return diff;
  }, [oldName, oldText, newName, newText, dark]);
  const mode = split ? "split" : "unified";

  useEffect(() => {
    if (unfolded) file.onAllExpand(mode);
    else file.onAllCollapse(mode);
  }, [file, mode, unfolded]);

  /** Scroll to a page's marker, unfolding every line first when it is folded away. */
  const scrollTo = useCallback(
    (page: number) => {
      // The diff draws after it mounts, and again after unfolding, so the marker
      // is looked for over a few frames before it is taken to be folded away.
      const go = (attempt: number) => {
        const container = scroller.current;
        const marker = container ? markers(container).find((m) => m.page === page) : undefined;
        if (!container || !marker) {
          if (attempt === 3 && !unfolded) setUnfolded(true);
          if (attempt < 20) setTimeout(() => go(attempt + 1), 60);
          return;
        }
        const top = marker.element.getBoundingClientRect().top - container.getBoundingClientRect().top;
        container.scrollTo({ top: container.scrollTop + top - 8, behavior: attempt === 0 ? "smooth" : "auto" });
      };
      go(0);
    },
    [unfolded],
  );

  useEffect(() => {
    if (jump) scrollTo(jump.page);
  }, [jump, scrollTo]);

  // Every finding marked where it sits in the text; one folded away is unfolded to.
  const [ticks, setTicks] = useState<MarkTick[]>([]);
  useInlineMarks(scroller, inline?.marks ?? NO_MARKS, {
    active: inline?.active ?? null,
    focus: inline?.focus ?? null,
    ...(inline && { onPick: inline.onPick, onHover: inline.onHover, onLeave: inline.onLeave }),
    onMissing: () => setUnfolded(true),
    onLaid: setTicks,
  });

  // Where the reader is: the page at the top of the view, and how far past its first line.
  const place = useRef<{ page: number; past: number } | null>(null);
  const onScroll = () => {
    // A short wait rather than an animation frame: frames stop in a hidden tab, and the
    // place has to be known whenever the text is redrawn.
    window.clearTimeout(frame.current);
    frame.current = window.setTimeout(() => {
      const container = scroller.current;
      if (!container) return;
      const view = container.getBoundingClientRect();
      const edge = view.top + 48;
      let current: { page: number; top: number } | null = null;
      let inSight: number | null = null;
      for (const marker of markers(container)) {
        const top = marker.element.getBoundingClientRect().top;
        if (top <= edge) current = { page: marker.page, top };
        if (top <= view.bottom) inSight = marker.page;
        else break;
      }
      if (current === null) return;
      // Where the reader is, kept from the top, to find the place again after a redraw.
      place.current = { page: current.page, past: edge - current.top };
      onVisiblePage?.(scrolledToEnd(container) && inSight !== null ? inSight : current.page);
    }, 60);
  };

  // New text, as when the values are shown or masked, is drawn afresh from the top.
  // The reader stays where they were: the same page, as far into it as they had read.
  const drawn = useRef(file);
  useEffect(() => {
    if (drawn.current === file) return;
    drawn.current = file;
    const kept = place.current;
    if (!kept) return;
    let attempts = 0;
    let timer = 0;
    const back = () => {
      const container = scroller.current;
      const marker = container ? markers(container).find((m) => m.page === kept.page) : undefined;
      if (!container || !marker) {
        attempts += 1;
        if (attempts < 10) timer = window.setTimeout(back, 50);
        else scrollTo(kept.page);
        return;
      }
      const edge = container.getBoundingClientRect().top + 48;
      const top = marker.element.getBoundingClientRect().top;
      container.scrollTop += top - (edge - kept.past);
    };
    timer = window.setTimeout(back, 0);
    return () => window.clearTimeout(timer);
  }, [file, scrollTo]);

  return (
    // Fills the height it is given: the header keeps its line, and the diff scrolls in the rest.
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border bg-card">
      <div className="flex h-10 shrink-0 items-center gap-3 border-b px-2 text-xs text-muted-foreground">
        {lead}
        {same ? (
          <span>The two read the same</span>
        ) : (
          <>
            <span aria-label="Lines changed" className="flex gap-2 font-mono tabular-nums">
              <span className="text-success">+{file.additionLength}</span>
              <span className="text-destructive">−{file.deletionLength}</span>
            </span>
            <Button
              variant="ghost"
              size="xs"
              className="ml-auto text-muted-foreground"
              onClick={() => setUnfolded((current) => !current)}
            >
              {unfolded ? <ArrowsInLineVerticalIcon /> : <ArrowsOutLineVerticalIcon />}
              {unfolded ? "Only what differs" : "All lines"}
            </Button>
          </>
        )}
      </div>
      <div className="relative flex min-h-0 flex-1 flex-col">
        <div ref={scroller} onScroll={onScroll} data-testid="diff-scroller" className="min-h-0 flex-1 overflow-y-auto">
          {same ? (
            <SameText text={newText} />
          ) : (
            <DiffView
              diffFile={file}
              diffViewMode={mode === "split" ? DiffModeEnum.Split : DiffModeEnum.Unified}
              diffViewTheme={dark ? "dark" : "light"}
              diffViewWrap
              diffViewHighlight={false}
              diffViewFontSize={13}
            />
          )}
        </div>
        {inline && <FindingRail ticks={ticks} active={inline.active} onPick={inline.onRail} label={inline.label} />}
      </div>
    </div>
  );
}
