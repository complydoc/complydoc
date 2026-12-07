import { useEffect, useState } from "react";
import snapshot from "@/data/activity.json";

const REPO = "https://api.github.com/repos/complydoc/complydoc";

type Merged = { number: number; title: string; login: string; url: string; at: string };
type Issue = { number: number; title: string; url: string; first: boolean };
type GitHubUser = { login: string; type: string };

/** People only: bots and automation accounts never appear on the page. */
const isPerson = (user: GitHubUser) =>
  user.type === "User" && !user.login.endsWith("[bot]") && !/claude|dependabot|github-actions/i.test(user.login);

/** One merge per change: a change merged to development and then main shows once. */
function dedupe(items: Merged[]) {
  const seen = new Set<string>();
  return items.filter((item) => {
    const title = item.title.replace(/\s*\(main\)$/, "");
    if (seen.has(title)) return false;
    seen.add(title);
    item.title = title;
    return true;
  });
}

/** The page's activity: a snapshot from the build, replaced by GitHub's live answer once it comes. */
export function useActivity() {
  const [merged, setMerged] = useState<Merged[]>(snapshot.merged);
  const [issues, setIssues] = useState<Issue[]>(snapshot.issues);
  const [live, setLive] = useState(false);
  useEffect(() => {
    const pulls = fetch(`${REPO}/pulls?state=closed&sort=updated&direction=desc&per_page=50`)
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((rows: { number: number; title: string; html_url: string; merged_at: string | null; user: GitHubUser }[]) =>
        dedupe(
          rows
            .filter((row) => row.merged_at && isPerson(row.user))
            .sort((a, b) => (b.merged_at ?? "").localeCompare(a.merged_at ?? ""))
            .map((row) => ({
              number: row.number,
              title: row.title,
              login: row.user.login,
              url: row.html_url,
              at: row.merged_at ?? "",
            })),
        ).slice(0, 8),
      );
    const open = fetch(`${REPO}/issues?state=open&labels=help%20wanted&per_page=100`)
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(
        (
          rows: {
            number: number;
            title: string;
            html_url: string;
            pull_request?: unknown;
            labels: { name: string }[];
          }[],
        ) =>
          rows
            .filter((row) => !row.pull_request)
            .map((row) => ({
              number: row.number,
              title: row.title,
              url: row.html_url,
              first: row.labels.some((label) => label.name === "good first issue"),
            })),
      );
    Promise.all([pulls, open])
      .then(([m, i]) => {
        setMerged(m);
        setIssues(i);
        setLive(true);
      })
      .catch(() => {}); // The snapshot stays when GitHub is out of reach or the hourly limit is spent.
  }, []);
  return { merged, issues, live };
}

const DAY = 86_400_000;

/** "today", "yesterday", "3 days ago", "12 Nov". */
export function when(iso: string, now = Date.now()) {
  const days = Math.floor((now - new Date(iso).getTime()) / DAY);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 14) return `${days} days ago`;
  return new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}
