import { TextLink } from "@/components/Section";
import contributors from "@/data/contributors.json";
import { CONTACT_EMAIL, links } from "@/links";
import { Page, PageHeader } from "@/pages/Page";
import { useActivity, when } from "@/sections/Activity";

const AVATARS = import.meta.glob<string>("@/assets/contributors/*.png", { eager: true, import: "default" });

const avatar = (login: string) => Object.entries(AVATARS).find(([path]) => path.endsWith(`/${login}.png`))?.[1];

const MAINTAINER = "duartecaldascardoso";

const AREAS = [
  {
    title: "Try it in your assistant",
    why: "Install the MCP server in the assistant you use and tell us what broke.",
    needs: "No code, about an hour",
  },
  {
    title: "Measure it on real documents",
    why: "Run detection on contracts, invoices, CVs or another language, and report what it missed or flagged wrongly.",
    needs: "Documents you can share, some Python",
  },
  {
    title: "Test it at scale",
    why: "Thousands of documents, many reports, big folders: find where it slows down or runs out of memory.",
    needs: "Python, profiling",
  },
];

const TEACH = [
  {
    title: "Add an identifier",
    href: links.identifiers,
    more: "A national ID or account number from your country, with its check digits.",
  },
  {
    title: "Report a document it reads wrong",
    href: links.newIssue,
    more: "A page it misreads, masks wrongly or misses hidden text on.",
  },
  { title: "Fix a guide", href: links.docs, more: "Anything in the docs that was unclear the first time you read it." },
  { title: "Work on complydoc4j", href: links.java, more: "The Java port, tested against the same answers as Python." },
];

export function ContributorsPage() {
  const people = contributors.contributors;
  const { merged, live } = useActivity();
  return (
    <Page>
      <PageHeader
        title="Built in the open"
        art="head-contributors"
        lead={`complydoc is MIT licensed. ${people.length} people have contributed so far, and the maintainer reads every pull request.`}
      >
        <div className="flex flex-wrap items-center gap-6">
          <a href={links.contributing} className="font-medium underline underline-offset-4">
            Read CONTRIBUTING.md
          </a>
          <a href="#lab" className="font-medium underline underline-offset-4">
            Work on the internal models
          </a>
        </div>
      </PageHeader>

      <section id="ways" aria-labelledby="ways-title">
        <div className="mx-auto flex max-w-[100rem] flex-col gap-12 px-6 py-24 md:py-32 xl:px-12">
          <div className="grid gap-6 md:grid-cols-2 md:gap-16">
            <h2 id="ways-title" className="text-4xl leading-[1.05] font-medium tracking-[-0.035em] md:text-5xl">
              Where you can help
            </h2>
            <p className="text-lg text-pretty md:pt-1">Pick the kind of work you like.</p>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            {AREAS.map((area) => (
              <article key={area.title} className="flex flex-col gap-2 rounded-2xl border bg-card p-6 md:p-8">
                <h3 className="text-2xl font-medium tracking-tight">{area.title}</h3>
                <p className="text-pretty text-muted-foreground">{area.why}</p>
                <span className="mt-4 font-mono text-sm">{area.needs}</span>
              </article>
            ))}
          </div>
          <div className="flex flex-col gap-6 pt-8">
            <h3 className="text-2xl font-medium tracking-tight">Or teach it something new</h3>
            <dl className="grid gap-x-8 gap-y-6 border-t pt-6 sm:grid-cols-2 lg:grid-cols-4">
              {TEACH.map((way) => (
                <div key={way.title} className="flex flex-col gap-2">
                  <dt>
                    <TextLink href={way.href}>{way.title}</TextLink>
                  </dt>
                  <dd className="text-pretty text-muted-foreground">{way.more}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </section>

      <section id="activity" aria-labelledby="activity-title">
        <div className="mx-auto flex max-w-[100rem] flex-col gap-10 px-6 py-24 md:py-32 xl:px-12">
          <div className="flex flex-wrap items-baseline justify-between gap-4 border-t pt-10">
            <h2 id="activity-title" className="text-3xl font-medium tracking-tight md:text-4xl">
              What complydoc is doing
            </h2>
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
        </div>
      </section>
      <section id="lab" aria-labelledby="lab-title">
        <div className="mx-auto grid max-w-[100rem] gap-6 px-6 pb-24 md:grid-cols-2 md:gap-16 md:pb-32 xl:px-12">
          <h2
            id="lab-title"
            className="text-4xl leading-[1.05] font-medium tracking-[-0.035em] text-balance md:text-5xl"
          >
            The complydoc lab
          </h2>
          <div className="flex flex-col gap-6 text-lg text-pretty">
            <p>
              complydoc also has a lab for machine learning. It is not public. It is where we do research and train the
              models behind complydoc and Veil.
            </p>
            <p>
              To work on the internal models, email an explanation of your experience and your CV to{" "}
              <TextLink href={`mailto:${CONTACT_EMAIL}?subject=Internal%20models`}>{CONTACT_EMAIL}</TextLink>.
            </p>
          </div>
        </div>
      </section>

      <section id="people" aria-labelledby="people-title">
        <div className="mx-auto flex max-w-[100rem] flex-col gap-12 px-6 xl:px-12 py-24 md:py-32">
          <h2 id="people-title" className="text-3xl font-medium tracking-tight md:text-4xl">
            Contributors
          </h2>
          <ul className="grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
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
        </div>
      </section>
    </Page>
  );
}
