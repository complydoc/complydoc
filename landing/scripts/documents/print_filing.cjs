// Print an EDGAR filing (HTML) to PDF with the browser, the way a reader would to keep a copy.
// Usage: node print_filing.cjs <filing.htm> <out.pdf>   (needs playwright to be resolvable, e.g. NODE_PATH)
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const { chromium } = require("playwright");

(async () => {
  const [input, output] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto(pathToFileURL(resolve(input)).href, { waitUntil: "load" });
  await page.pdf({
    path: output,
    format: "Letter",
    margin: { top: "0.7in", bottom: "0.7in", left: "0.7in", right: "0.7in" },
    printBackground: true,
  });
  await browser.close();
})();
