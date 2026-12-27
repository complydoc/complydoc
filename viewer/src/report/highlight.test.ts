import { required, sampleAudit } from "@/test/sample";
import { findingHighlight } from "./highlight";

describe("highlight", () => {
  it("points an identifier at its page, value and box", () => {
    const document = required(sampleAudit().documents.find((d) => d.relative_path === "master-services-agreement.pdf"));
    const found = findingHighlight(document, { kind: "identifier", index: 0 });
    const match = required(document.sensitive.matches[0]);
    expect(found?.box).toEqual({ value: match.masked, label: match.label, revealed: match.revealed ?? null });
    expect(found?.page).toBeGreaterThan(0);
  });

  it("opens the page of a hidden instruction without a box", () => {
    const document = required(sampleAudit().documents.find((d) => d.relative_path === "vendor-due-diligence.pdf"));
    const found = findingHighlight(document, { kind: "hidden", index: 0 });
    expect(found?.page).toBe(required(document.content_findings[0]).page);
    expect(found?.box).toBeNull();
    expect(findingHighlight(document, { kind: "hidden", index: 9 })).toBeNull();
  });
});
