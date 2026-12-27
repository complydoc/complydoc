/** Marks what complydoc changed in a page's text: masked values and removed passages. */
export function Marked({ text }: { text: string }) {
  const parts = text.split(/(\[hidden text removed\]|[•][•\s-]*[•](?:[\s-]?\d+)*)/g);
  return (
    <>
      {parts.map((part, i) =>
        i % 2 === 0 ? (
          part
        ) : part.startsWith("[") ? (
          <mark key={i} className="rounded-sm bg-warning-soft px-1 text-foreground">
            {part}
          </mark>
        ) : (
          <mark key={i} className="rounded-sm bg-primary-soft px-1 text-foreground">
            {part}
          </mark>
        ),
      )}
    </>
  );
}
