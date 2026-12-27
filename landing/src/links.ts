/** Where the page points. The docs site is built from docs/ by docs-site/. */
const DOCS = "https://complydoc.io/docs";
const REPO = "https://github.com/complydoc/complydoc";

/** Where people write to the project. */
export const CONTACT_EMAIL = "hi@complydoc.io";

/** The project's LinkedIn page. The footer leaves the icon out while this is empty. */
export const LINKEDIN = "";

/**
 * Google Analytics 4 measurement ID, shared by complydoc.io and veil.complydoc.io. It loads only
 * after a visitor accepts cookies. Empty: nothing loads; visits are still counted by GoatCounter.
 */
export const GA_ID = "G-Y736EB7TXC";

/** Veil, the hosted product built on complydoc, with a site of its own. */
export const VEIL = "https://veil.complydoc.io/";

export const VERSION = "0.8.11";

export const links = {
  docs: `${DOCS}/`,
  github: REPO,
  changelog: `${REPO}/blob/main/CHANGELOG.md`,
  discussions: `${REPO}/discussions`,
  playground: "https://github.com/complydoc/playground",
  pypi: "https://pypi.org/project/complydoc/",
  viewer: `${REPO}/tree/main/viewer`,
  cli: `${DOCS}/reference/cli/`,
  api: `${DOCS}/reference/api/`,
  assistant: `${DOCS}/guides/assistant-mcp/`,
  accuracy: `${DOCS}/explanation/accuracy/`,
  hiddenContent: `${DOCS}/explanation/hidden-content/`,
  routing: `${DOCS}/guides/routing/`,
  load: `${DOCS}/guides/load/`,
  compareLoaders: `${DOCS}/guides/compare-loaders/`,
  identifiers: `${DOCS}/reference/identifiers/`,
  java: `${DOCS}/guides/java/`,
  license: `${REPO}/blob/main/LICENSE`,
  contributing: `${REPO}/blob/main/CONTRIBUTING.md`,
  newIssue: `${REPO}/issues/new`,
} as const;
