/** A run of mask dots, with the spaces and hyphens a value keeps between its groups. */
const COVERED = /(•(?:[ -]*•)*)/;

/**
 * Text with its masked characters drawn as the weave: the one sign, across complydoc,
 * for a value that was here and is covered. The dots stay in the text underneath, so it
 * reads, copies and searches as before, and what the mask left showing is untouched.
 */
export function Masked({ text }: { text: string }) {
  if (!text.includes("•")) return text;
  return text.split(COVERED).map((part, index) =>
    index % 2 === 0 ? (
      part
    ) : (
      <span key={index} className="weave">
        {part}
      </span>
    ),
  );
}
