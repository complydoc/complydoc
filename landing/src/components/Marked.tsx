/** Marks what complydoc changed in a page's text: masked values and removed passages. */
export function Marked({ text }: { text: string }) {
  const parts = text.split(/(\[hidden text removed\]|[•][•\s-]*[•](?:[\s-]?\d+)*)/g);
  return (
    <>
      {parts.map((part, i) =>
        i % 2 === 0 ? (
          part
        ) : part.startsWith("[") ? (
          <span key={i} className="text-muted-foreground">
            {part}
          </span>
        ) : (
          <span key={i} className="text-foreground">
            {part}
          </span>
        ),
      )}
    </>
  );
}
