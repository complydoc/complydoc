import contributors from "@/data/contributors.json";
import { CONTACT_EMAIL, links } from "@/links";
import { Page, PlainHeader } from "@/pages/Page";
import { useActivity, when } from "@/sections/Activity";

const AVATARS = import.meta.glob<string>("@/assets/contributors/*.png", { eager: true, import: "default" });

const avatar = (login: string) => Object.entries(AVATARS).find(([path]) => path.endsWith(`/${login}.png`))?.[1];

const MAINTAINER = "duartecaldascardoso";

/** What the maintainers are building now. */
const NOW = [
  {
    title: "One call to load a document",
    more: "cd.load returns the text with identifiers masked and hidden instructions taken out, read with the cheapest reader for each page. In the next release.",
  },
  {
    title: "Routing tiers",
    more: "One setting for how many pages go to your own vision model, from none to every page, with ParseBench 2 scores for each.",
  },
  {
    title: "The hidden-instruction model in the package",
    more: "Veil Instructions Mini next to the checks complydoc already runs on how text is shown.",
  },
  {
    title: "The Java port",
    more: "complydoc4j gives the same answers as Python, checked on every pull request.",
  },
];

/** Work anyone can pick up, and what it takes. */
const HELP = [
  {
    title: "Try it in your assistant",
    more: "Install the MCP server in the assistant you use and tell us what broke.",
    needs: "No code",
    href: links.assistant,
  },
  {
    title: "Measure it on real documents",
    more: "Contracts, invoices, CVs or another language: report what it missed or flagged wrongly.",
    needs: "Documents you can share",
    href: links.accuracy,
  },
  {
    title: "Test it at scale",
    more: "Thousands of documents and big folders: find where it slows down or runs out of memory.",
    needs: "Python, profiling",
    href: links.contributing,
  },
  {
    title: "Add an identifier",
    more: "A national ID or account number from your country, with its check digits.",
    needs: "Python",
    href: links.identifiers,
  },
  {
    title: "Report a document it reads wrong",
    more: "A page it misreads, masks wrongly or misses hidden text on.",
    needs: "One file",
    href: links.newIssue,
  },
  {
    title: "Work on complydoc4j",
    more: "The Java port, tested against the same answers as Python.",
    needs: "Java",
    href: links.java,
  },
];

const LAB_MAIL = `mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent("ML lab application")}`;

function Heading({ id, children }: { id: string; children: string }) {
  return (
    <h2 id={id} className="text-3xl leading-[1.05] font-medium tracking-[-0.035em] md:text-4xl">
      {children}
    </h2>
  );
}

export function ContributorsPage() {
  const people = contributors.contributors;
  const { merged, live } = useActivity();
  return (
    <Page>
      <PlainHeader
        title="Contributors"
        lead={`complydoc is MIT licensed and built in the open. ${people.length} people have contributed so far, and the maintainer reads every pull request.`}
      />

      <div className="mx-auto flex max-w-[100rem] flex-col gap-24 px-6 py-20 md:gap-32 md:py-28 xl:px-12">
        <section aria-labelledby="now-title" className="flex flex-col gap-10">
          <Heading id="now-title">What we are working on</Heading>
          <dl className="grid gap-x-8 gap-y-8 border-t pt-8 sm:grid-cols-2 lg:grid-cols-4">
            {NOW.map((item) => (
              <div key={item.title} className="flex flex-col gap-2">
                <dt className="text-lg font-medium">{item.title}</dt>
                <dd className="text-pretty text-muted-foreground">{item.more}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section aria-labelledby="help-title" className="flex flex-col gap-10">
          <div className="flex flex-wrap items-baseline justify-between gap-4">
            <Heading id="help-title">What you can work on</Heading>
            <a href={links.contributing} className="font-medium underline underline-offset-4">
              Read CONTRIBUTING.md
            </a>
          </div>
          <ul className="grid border-t sm:grid-cols-2 lg:grid-cols-3">
            {HELP.map((item) => (
              <li key={item.title} className="border-b">
                <a href={item.href} className="group flex h-full flex-col gap-2 py-6 sm:pr-8">
                  <span className="text-lg font-medium group-hover:underline group-hover:underline-offset-4">
                    {item.title}
                  </span>
                  <span className="text-pretty text-muted-foreground">{item.more}</span>
                  <span className="mt-1 font-mono text-sm">{item.needs}</span>
                </a>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="lab-title" className="rounded-2xl border bg-card p-8 md:p-12">
          <div className="grid gap-8 md:grid-cols-2 md:gap-16">
            <Heading id="lab-title">The ML lab</Heading>
            <div className="flex flex-col gap-6">
              <p className="text-lg text-pretty">
                The research and the models behind complydoc are made in a lab that is not public. To apply to work on
                the internal models, send an email explaining your experience, with your CV attached.
              </p>
              <a href={LAB_MAIL} className="font-medium underline underline-offset-4">
                {CONTACT_EMAIL}
              </a>
            </div>
          </div>
        </section>

        <section aria-labelledby="people-title" className="flex flex-col gap-10">
          <Heading id="people-title">People</Heading>
          <ul className="grid gap-x-8 gap-y-10 border-t pt-10 sm:grid-cols-2 lg:grid-cols-3">
            {people.map((person) => (
              <li key={person.login}>
                <a href={person.url} className="group flex items-start gap-4">
                  <img
                    src={avatar(person.login)}
                    alt=""
                    width={56}
                    height={56}
                    className="size-14 shrink-0 rounded-full bg-muted"
                  />
                  <span className="flex min-w-0 flex-col gap-1 pt-1">
                    <span className="truncate text-lg font-medium group-hover:underline group-hover:underline-offset-4">
                      @{person.login}
                    </span>
                    <span className="text-pretty text-muted-foreground">
                      {person.login === MAINTAINER ? "Maintainer" : person.latest}
                    </span>
                  </span>
                </a>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="activity-title" className="flex flex-col gap-10">
          <div className="flex flex-wrap items-baseline justify-between gap-4">
            <Heading id="activity-title">Recently merged</Heading>
            <span className="inline-flex items-center gap-2 text-sm text-muted-foreground">
              <span className={live ? "size-2 rounded-full bg-brand" : "size-2 rounded-full bg-muted-foreground/40"} />
              {live ? "Live from GitHub" : "From the last build"}
            </span>
          </div>
          <ol className="flex flex-col border-t">
            {merged.map((item) => (
              <li key={item.number} className="border-b">
                <a
                  href={item.url}
                  className="grid gap-1 py-4 hover:underline hover:underline-offset-4 sm:grid-cols-[1fr_12rem_8rem] sm:gap-6"
                >
                  <span className="text-pretty">{item.title}</span>
                  <span className="text-muted-foreground">@{item.login}</span>
                  <span className="text-muted-foreground sm:text-right">{when(item.at)}</span>
                </a>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </Page>
  );
}
