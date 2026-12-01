import { LayerArt } from "@/art/LayerArt";
import artDark from "@/assets/art/head-gateway-dark.webp";
import artLight from "@/assets/art/head-gateway-light.webp";
import { CopyButton } from "@/components/CopyButton";
import { Section, TextLink } from "@/components/Section";
import { links } from "@/links";
import { Page, PageHeader } from "@/pages/Page";

const INSTALL = "uvx complydoc mcp --folder ~/Documents/Contracts";

/** The four verdicts `check_document` gives, and when. From docs/guides/assistant-mcp.md. */
const VERDICTS: { verdict: string; when: string }[] = [
  { verdict: "Ready to send", when: "No identifiers and no hidden text" },
  { verdict: "Send with care", when: "Identifiers that are not sensitive, such as an email address or a phone number" },
  {
    verdict: "Do not send as it is",
    when: "A sensitive identifier, or any text hidden from a reader, even if it is not worded as an instruction",
  },
  {
    verdict: "Could not be read",
    when: "Empty, damaged, password protected, of a type complydoc does not read, or a scan with no text OCR could find",
  },
];

function Rows({ rows }: { rows: { key: string; value: string }[] }) {
  return (
    <dl className="flex flex-col border-t">
      {rows.map((row) => (
        <div key={row.key} className="grid gap-1 border-b py-4 sm:grid-cols-[13rem_1fr] sm:gap-6">
          <dt className="font-medium">{row.key}</dt>
          <dd className="text-pretty text-muted-foreground">{row.value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function GatewayPage() {
  return (
    <Page>
      <PageHeader
        title="The gateway"
        art={{ light: artLight, dark: artDark }}
        lead="Share a folder with any assistant over MCP. The assistant receives clean copies and never the files."
      >
        <div className="flex flex-wrap items-center gap-2">
          <code className="font-mono text-sm">
            <span className="text-muted-foreground select-none">$ </span>
            {INSTALL}
          </code>
          <CopyButton text={INSTALL} label="Copy the command" variant="ghost" size="icon" />
        </div>
      </PageHeader>

      <LayerArt />

      <Section id="verdicts" title="Check a file before you share it">
        <div className="flex flex-col gap-6">
          <Rows rows={VERDICTS.map((v) => ({ key: v.verdict, value: v.when }))} />
          <p>
            <TextLink href={links.assistant}>The gateway guide</TextLink>
          </p>
        </div>
      </Section>
    </Page>
  );
}
