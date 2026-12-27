import type { BoxRef } from "./picture";
import type { FindingRef } from "./route";
import type { DocumentEntry } from "./types";

export interface Highlight {
  /** The page the finding is on, as printed. */
  page: number | null;
  /** The box to mark on the page picture, found by its value and label. */
  box: BoxRef | null;
}

export function findingHighlight(document: DocumentEntry, ref: FindingRef): Highlight | null {
  if (ref.kind === "identifier") {
    const match = document.sensitive.matches[ref.index];
    if (!match) return null;
    return {
      page: match.page,
      box: { value: match.masked, label: match.label, revealed: match.revealed ?? null },
    };
  }
  const finding = document.content_findings[ref.index];
  if (!finding) return null;
  return { page: finding.page, box: null };
}
