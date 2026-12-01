import { Section, TextLink } from "@/components/Section";
import { links } from "@/links";

const STAGES = [
  {
    title: "Route",
    text: "Each page goes to the cheapest reader that keeps its content.",
    href: "router/",
    more: "The router",
  },
  {
    title: "Check",
    text: "Rules find personal data, hidden text and instructions written to an AI.",
    href: links.hiddenContent,
    more: "How hidden text is found",
  },
  {
    title: "Trace",
    text: "The report records every page's text, findings, route and timing.",
    href: links.reportSchema,
    more: "The report format",
  },
];

/** How the core works: the router, the checks and the trace. */
export function HowItWorks() {
  return (
    <Section id="how" title="What happens to every document">
      <ol className="grid gap-12 md:grid-cols-3 md:gap-8">
        {STAGES.map((stage) => (
          <li key={stage.title} className="flex flex-col gap-3 border-t pt-6">
            <h3 className="text-2xl font-medium tracking-tight md:text-3xl">{stage.title}</h3>
            <p className="max-w-sm text-lg text-pretty text-muted-foreground">{stage.text}</p>
            <p>
              <TextLink href={stage.href}>{stage.more}</TextLink>
            </p>
          </li>
        ))}
      </ol>
    </Section>
  );
}
