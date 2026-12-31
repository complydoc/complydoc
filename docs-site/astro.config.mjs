// The documentation site. Its pages are made from docs/ by src/scripts/build_docs.py,
// which inlines the tested examples and generates the reference from the code; nothing
// under src/content/docs is written by hand.
import starlight from "@astrojs/starlight";
import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://complydoc.io",
  base: "/docs",
  trailingSlash: "always",
  integrations: [
    starlight({
      title: "complydoc",
      description:
        "Open source secure document loader for Python. Masks personal data, removes hidden text and prompt injection, and runs on your machine.",
      logo: { light: "./public/mark.svg", dark: "./public/mark-dark.svg", alt: "complydoc" },
      favicon: "/favicon.svg",
      // Visits are counted without cookies and nothing is stored in the browser.
      head: [
        {
          tag: "script",
          attrs: { "data-goatcounter": "https://complydoc.goatcounter.com/count", async: true, src: "https://gc.zgo.at/count.js" },
        },
        // The card a shared docs link shows. The landing page's image, served by complydoc/complydoc-site.
        {
          tag: "meta",
          attrs: { property: "og:image", content: "https://complydoc.io/og.png" },
        },
        {
          tag: "meta",
          attrs: { name: "twitter:card", content: "summary_large_image" },
        },
        {
          tag: "meta",
          attrs: { name: "twitter:image", content: "https://complydoc.io/og.png" },
        },
      ],
      social: [{ icon: "github", label: "GitHub", href: "https://github.com/complydoc/complydoc" }],
      customCss: [
        "@fontsource-variable/manrope",
        "@fontsource-variable/jetbrains-mono",
        "./src/styles/complydoc.css",
      ],
      expressiveCode: {
        themes: ["github-dark-default", "github-light-default"],
        styleOverrides: {
          borderRadius: "0.6rem",
          codePaddingInline: "1.25rem",
          codePaddingBlock: "1rem",
          uiPaddingInline: "1.25rem",
          codeFontFamily: "'JetBrains Mono Variable', ui-monospace, monospace",
        },
      },
      sidebar: [
        { label: "Home", link: "/" },
        {
          label: "Observe",
          items: [
            "guides/observe-a-pipeline",
            "guides/langfuse-phoenix",
            "guides/java",
            "guides/viewer",
            "guides/inspect-a-loader",
            "guides/compare-loaders",
            "guides/inspect-chunks",
            "guides/evals",
            "guides/find-a-value",
            "guides/replace-langchain-community",
          ],
        },
        {
          label: "Audit",
          items: [
            "guides/audit-a-folder",
            "guides/routing",
            "guides/verify-with-vision",
            "guides/extract-masked-text",
            "guides/report-tables",
            "guides/clean",
          ],
        },
        {
          label: "Security",
          items: [{ label: "Secure document loader", slug: "guides/secure-document-loader" }, { label: "Mask a PDF before ChatGPT", slug: "guides/mask-pdf-before-chatgpt" }, { label: "Hidden text in a PDF or CV", slug: "guides/hidden-text-in-pdf-and-cv" }, "guides/assistant-mcp", "guides/mcp/claude-desktop", "guides/mcp/claude-code", "guides/mcp/codex", "guides/mcp/cursor", "guides/mcp/gemini-cli", "guides/mcp/pi-roam", "guides/mcp/vscode-copilot", "guides/mcp/windsurf", "guides/load", "guides/gateway", "guides/open-webui", "guides/litellm", "guides/ignore-findings", "guides/categories", "guides/custom-concepts", "guides/name-detection-models", "guides/veil-mini", "guides/veil-instructions-mini", "guides/veil-mono", "guides/assist"],
        },
        {
          label: "CI and code",
          items: [
            "guides/python-api",
            "guides/streaming-and-steps",
            "guides/baselines-and-tests",
            "guides/policy",
            "guides/github-action",
            "guides/container",
            "guides/team",
          ],
        },
        {
          label: "Reference",
          items: ["reference/cli", "reference/api", "reference/report", "reference/configuration", "reference/identifiers", "explanation/versioning"],
        },
        {
          label: "How it works",
          collapsed: true,
          items: [
            "explanation/offline",
            "explanation/not-measured",
            "explanation/evidence",
            "explanation/hidden-content",
            "explanation/pdf-loaders",
            "explanation/accuracy",
          ],
        },
      ],
    }),
  ],
});
