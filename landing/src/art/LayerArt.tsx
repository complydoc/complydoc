import { BrandLogo } from "@/components/BrandLogo";
import { FlowBand, FlowList, FlowStep } from "@/components/FlowBand";
import type { Brand } from "@/lib/logos";

/** A few of the sample documents complydoc ships with. */
const DOCUMENTS = ["contract.pdf", "invoices-2026.pdf", "cv-candidate.pdf", "handbook.docx"];

/** What complydoc does to every document before an assistant sees it. */
const STEPS = [
  "Reads each file, with local OCR for scans",
  "Masks personal and financial details",
  "Removes hidden passages",
  "Says if the file is ready to send",
];

/** Assistants that speak MCP, and so read documents through complydoc. */
const ASSISTANTS: { name: string; brand: Brand }[] = [
  { name: "Claude", brand: "claude" },
  { name: "Cursor", brand: "cursor" },
  { name: "GitHub Copilot", brand: "githubcopilot" },
  { name: "Gemini", brand: "gemini" },
  { name: "Any MCP client", brand: "mcp" },
];

/** complydoc as a layer: documents on the left, assistants on the right, and only clean copies between them. */
export function LayerArt() {
  return (
    <FlowBand
      label="The gateway between a folder and the assistants"
      note="complydoc cleans every document on your computer and sends the assistant the clean text."
    >
      <FlowStep title="Your documents" line="The originals stay on your computer.">
        <FlowList items={DOCUMENTS.map((name) => ({ key: name, content: name }))} />
      </FlowStep>
      <FlowStep focus title="complydoc" line="It runs on the same computer.">
        <FlowList items={STEPS.map((step) => ({ key: step, content: step }))} />
      </FlowStep>
      <FlowStep title="Your assistants" line="They receive clean copies.">
        <FlowList
          items={ASSISTANTS.map(({ name, brand }) => ({
            key: name,
            content: (
              <>
                <BrandLogo brand={brand} className="size-4" />
                {name}
              </>
            ),
          }))}
        />
      </FlowStep>
    </FlowBand>
  );
}
