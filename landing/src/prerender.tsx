import { type ReactNode, StrictMode } from "react";
import { renderToString } from "react-dom/server";
import { App } from "@/App";
import { BenchmarksPage } from "@/pages/BenchmarksPage";
import { ContributorsPage } from "@/pages/ContributorsPage";
import { CookiesPage } from "@/pages/CookiesPage";
import { DocumentsPage } from "@/pages/DocumentsPage";
import { GatewayPage } from "@/pages/GatewayPage";
import { RouterPage } from "@/pages/RouterPage";
import { SecurityPage } from "@/pages/SecurityPage";

/**
 * Each page rendered to HTML at build time (scripts/prerender.mjs), so it shows at once
 * and the script only has to make it interactive.
 */
const PAGES: Record<string, () => ReactNode> = {
  "index.html": () => <App />,
  "contributors/index.html": () => <ContributorsPage />,
  "router/index.html": () => <RouterPage />,
  "security/index.html": () => <SecurityPage />,
  "benchmarks/index.html": () => <BenchmarksPage />,
  "gateway/index.html": () => <GatewayPage />,
  "documents/index.html": () => <DocumentsPage />,
  "cookies/index.html": () => <CookiesPage />,
};

export function render(file: string): string {
  const page = PAGES[file];
  if (!page) throw new Error(`no page is rendered into ${file}`);
  return renderToString(<StrictMode>{page()}</StrictMode>);
}

export const files = Object.keys(PAGES);
