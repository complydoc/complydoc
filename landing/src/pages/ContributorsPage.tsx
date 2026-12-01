import artDark from "@/assets/art/head-contributors-dark.webp";
import artLight from "@/assets/art/head-contributors-light.webp";
import { TextLink } from "@/components/Section";
import { Separator } from "@/components/ui/separator";
import contributors from "@/data/contributors.json";
import { links } from "@/links";
import { Page, PageHeader } from "@/pages/Page";

const AVATARS = import.meta.glob<string>("@/assets/contributors/*.png", { eager: true, import: "default" });

const avatar = (login: string) => Object.entries(AVATARS).find(([path]) => path.endsWith(`/${login}.png`))?.[1];

const MAINTAINER = "duartecaldascardoso";

const WAYS = [
  {
    title: "Add an identifier",
    href: links.identifiers,
    more: "Identifiers it finds",
  },
  {
    title: "Report a document it reads wrong",
    href: links.newIssue,
    more: "Open an issue",
  },
  {
    title: "Fix a guide",
    href: links.docs,
    more: "The docs",
  },
  {
    title: "Work on complydoc4j",
    href: links.java,
    more: "From Java",
  },
];

export function ContributorsPage() {
  const people = contributors.contributors;
  return (
    <Page>
      <PageHeader
        title="Built in the open"
        art={{ light: artLight, dark: artDark }}
        lead={`complydoc is MIT licensed. ${people.length} people have contributed so far, and the maintainer reads every pull request.`}
      >
        <div className="flex flex-wrap items-center gap-6">
          <a href={links.goodFirstIssues} className="font-medium underline underline-offset-4">
            Find a first issue
          </a>
          <a href={links.contributing} className="font-medium underline underline-offset-4">
            Read CONTRIBUTING.md
          </a>
        </div>
      </PageHeader>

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

      <section id="ways" aria-labelledby="ways-title">
        <div className="mx-auto flex max-w-[100rem] flex-col gap-12 px-6 xl:px-12 pb-24 md:pb-32">
          <Separator />
          <div className="grid gap-6 md:grid-cols-2 md:gap-16">
            <h2 id="ways-title" className="text-3xl font-medium tracking-tight md:text-4xl">
              Ways to help
            </h2>
          </div>
          <dl className="grid gap-10 sm:grid-cols-2 lg:grid-cols-4">
            {WAYS.map((way) => (
              <div key={way.title} className="flex flex-col gap-2">
                <dt className="text-lg font-medium">{way.title}</dt>
                <dd className="flex flex-col gap-3 text-pretty text-muted-foreground">
                  <TextLink href={way.href}>{way.more}</TextLink>
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </section>
    </Page>
  );
}
