import { ImageBrokenIcon } from "@phosphor-icons/react";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useReportSource } from "@/hooks/useFolderRuns";
import { cn } from "@/lib/utils";
import { plural } from "@/report/format";
import { type BoxRef, hasPicture, isIgnoredBox, isMarked, pictureUrl } from "@/report/picture";
import type { Box, PagePreview } from "@/report/types";

function place(box: Box) {
  return {
    left: `${box.x * 100}%`,
    top: `${box.y * 100}%`,
    width: `${box.w * 100}%`,
    height: `${box.h * 100}%`,
  };
}

/**
 * The page as it looks: its picture when the run took one, otherwise the
 * layout of its text, with every identifier found marked where it sits.
 * It fills its space as far as the page's proportions allow, so the marks
 * stay on the words they belong to at any size.
 */
interface PagePictureProps {
  preview: PagePreview | undefined;
  /** A finding's box to mark, found by its masked value and label. */
  mark?: BoxRef | null;
  /** Findings ignored as not a problem, drawn faintly rather than flagged. */
  ignored?: BoxRef[];
  /** The run kept its values, so the picture shows them: mark them without covering them. */
  revealed?: boolean;
}

export function PagePicture({ preview, mark = null, ignored = [], revealed = false }: PagePictureProps) {
  const source = useReportSource();
  if (!hasPicture(preview)) {
    return (
      <Empty className="h-full p-4">
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <ImageBrokenIcon />
          </EmptyMedia>
          <EmptyTitle>No picture of this page</EmptyTitle>
          <EmptyDescription>
            Run the audit with <code>--page-images --detail full</code> to see the page beside its text.
          </EmptyDescription>
        </EmptyHeader>
      </Empty>
    );
  }

  const ratio = preview.width_pt / preview.height_pt;
  const picture = pictureUrl(preview, source);
  return (
    // A size container, so the page can take the largest size that fits both ways.
    <div className="flex size-full items-center justify-center" style={{ containerType: "size" }}>
      <figure
        aria-label={`Page ${preview.number}`}
        className="relative m-0 overflow-hidden rounded-md bg-card ring-1 ring-foreground/10"
        style={{
          width: `min(100cqw, calc(100cqh * ${ratio}))`,
          aspectRatio: `${ratio}`,
        }}
      >
        {picture ? (
          <img src={picture} alt="" loading="lazy" decoding="async" className="absolute inset-0 size-full" />
        ) : (
          preview.text_blocks.map((box, index) => (
            <span
              key={index}
              aria-hidden="true"
              className="absolute rounded-xs bg-muted-foreground/25"
              style={place(box)}
            />
          ))
        )}
        {!picture && (preview.image_withheld ?? 0) > 0 && (
          // The picture was asked for and left out: say why, where it would have been.
          <figcaption className="absolute inset-x-2 bottom-2 rounded-md bg-background/90 px-2 py-1.5 text-center text-xs text-muted-foreground ring-1 ring-foreground/10">
            No picture of this page: {plural(preview.image_withheld ?? 0, "identifier")} on it could not be covered.
          </figcaption>
        )}
        {preview.sensitive.map((box, index) => {
          const marked = isMarked(box, mark);
          const quiet = !marked && isIgnoredBox(box, ignored);
          return (
            // The finding asked for opens with its tooltip showing, so the reader sees what and where at once.
            <Tooltip key={index} {...(marked && { defaultOpen: true })}>
              <TooltipTrigger asChild>
                <span
                  tabIndex={0}
                  aria-label={`${box.title ?? "Sensitive item"}${quiet ? " (ignored)" : ""}`}
                  data-finding={marked || undefined}
                  className={cn(
                    "absolute rounded-xs",
                    // Covered in the picture already: the same weave, sharp at any size.
                    !revealed && "weave weave-paper",
                    marked
                      ? cn("z-10 ring-2 ring-foreground", revealed && "bg-viz-iris/40")
                      : quiet
                        ? "outline-1 outline-muted-foreground/50 outline-dashed"
                        : revealed && "bg-viz-blue/25 ring-1 ring-viz-blue",
                  )}
                  style={place(box)}
                />
              </TooltipTrigger>
              <TooltipContent className="max-w-xs whitespace-pre-line">{box.title}</TooltipContent>
            </Tooltip>
          );
        })}
      </figure>
    </div>
  );
}
