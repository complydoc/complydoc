// Put each page's HTML into its file in dist/, rendered from the server build in dist-ssr/.
// Asset addresses come out of the server build as `__BASE__/assets/...` and are made
// relative to the page here: `./` for the landing page, `../` for one in a folder, `../../` a level deeper.
import { readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const root = path.resolve(import.meta.dirname, "..");
const { render, files } = await import(pathToFileURL(path.join(root, "dist-ssr/prerender.js")).href);

// The text's own typeface, so it does not change shape after the first paint.
const font = readdirSync(path.join(root, "dist/assets")).find((name) => /^manrope-latin-wght-normal.*\.woff2$/.test(name));

/** Preload the picture at the top in the reader's theme only. Runs after the script that sets the theme. */
function preload(html) {
  const [light, dark] = [...html.matchAll(/<img[^>]*data-preload[^>]*>/g)].map(([img]) => ({
    srcset: /srcset="([^"]+)"/i.exec(img)[1],
    sizes: /sizes="([^"]+)"/.exec(img)[1],
  }));
  if (!dark) return "";
  return `<script>
      (() => {
        const art = document.documentElement.classList.contains("dark") ? ${JSON.stringify(dark)} : ${JSON.stringify(light)};
        const link = Object.assign(document.createElement("link"), { rel: "preload", as: "image", imageSrcset: art.srcset, imageSizes: art.sizes });
        link.fetchPriority = "high";
        document.head.append(link);
      })();
    </script>
    `;
}

for (const file of files) {
  const target = path.join(root, "dist", file);
  const depth = file.split("/").length - 1;
  const base = depth ? Array(depth).fill("..").join("/") : ".";
  const html = render(file).replaceAll("__BASE__", base);
  const page = readFileSync(target, "utf8");
  if (!page.includes('<div id="root"></div>')) throw new Error(`${file} has no empty #root`);
  const head = `<link rel="preload" as="font" type="font/woff2" href="${base}/assets/${font}" crossorigin />`;
  const filled = page.replace("</title>", `</title>\n    ${head}`).replace("<!-- Visits are", () => `${preload(html)}<!-- Visits are`);
  writeFileSync(target, filled.replace('<div id="root"></div>', `<div id="root">${html}</div>`));
  console.log(`prerendered ${file} (${Math.round(html.length / 1024)} kB)`);
}
const urls = files
  .map((file) => {
    const route = file === "index.html" ? "" : file.replace(/index\.html$/, "");
    return `  <url><loc>https://complydoc.io/${route}</loc></url>`;
  })
  .join("\n");
writeFileSync(
  path.join(root, "dist/sitemap.xml"),
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`,
);
rmSync(path.join(root, "dist-ssr"), { recursive: true, force: true });
