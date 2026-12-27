"""Put the built documentation where GitHub Pages serves it: under `docs/`.

The public address is `https://complydoc.io/docs/`. The landing page, in the private
repository complydoc/complydoc-site, passes that address through to this Pages site,
`https://docs.complydoc.io/docs/`, so the two are published on their own.

The documentation used to be the root of the Pages site, and links to
`complydoc.github.io` still arrive there. Every page gets a small page at its old
address that sends the reader to the public one, keeping any `#section` they were
linked to. The documentation's 404 page becomes the site's, since Pages only looks
for one at the root.

    npm --prefix docs-site ci && npm --prefix docs-site run build
    uv run python src/scripts/assemble_site.py --docs docs-site/dist --out _site
"""

from __future__ import annotations

import argparse
import html
import shutil
from pathlib import Path

SITE = "https://complydoc.io/"
DOCS_PREFIX = "docs"

REDIRECT = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>complydoc has moved</title>
    <link rel="canonical" href="{target}">
    <meta name="robots" content="noindex">
    <meta http-equiv="refresh" content="0; url={target}">
    <script>location.replace({target_js} + location.hash);</script>
  </head>
  <body>
    <p>This page is now at <a href="{target}">{target}</a>.</p>
  </body>
</html>
"""


def redirect_page(target: str) -> str:
    """A page that sends the reader to `target`."""
    return REDIRECT.format(target=html.escape(target), target_js=repr(target))


def assemble(docs: Path, out: Path) -> int:
    """Write the site to `out` and return how many redirects it holds."""
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(docs, out / DOCS_PREFIX)

    redirects = 0
    for index in sorted(docs.rglob("index.html")):
        folder = index.parent.relative_to(docs)
        root = folder == Path(".")
        target = SITE if root else f"{SITE}{DOCS_PREFIX}/{folder.as_posix()}/"
        old = out / folder / "index.html"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text(redirect_page(target))
        redirects += 1

    not_found = docs / "404.html"
    if not_found.exists():
        shutil.copy(not_found, out / "404.html")
    return redirects


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--docs", type=Path, required=True, help="the built documentation")
    parser.add_argument("--out", type=Path, required=True, help="where to write the site")
    args = parser.parse_args()
    count = assemble(args.docs, args.out)
    print(f"site in {args.out}: documentation under {DOCS_PREFIX}/, {count} redirects")


if __name__ == "__main__":
    main()
