"""Build the data for the Documents page: whole public filings and what `cd.load` returns for them.

Run from the repository root with:

    uv run --with pypdf --with pypdfium2 --with pillow python landing/scripts/documents/make_documents.py

Downloads each filing from SEC EDGAR (public domain), prints it to a PDF with the browser, drops the pages the
print left empty, runs `cd.load` with the default install, renders every page, and writes to
landing/public/documents/: one folder of page pictures and one JSON file of page texts and facts per document.
Nothing is edited by hand: the text is `cd.load` output. Needs node with playwright for the print step.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
import urllib.request
from pathlib import Path

import pypdf
import pypdfium2 as pdfium

import complydoc as cd

HERE = Path(__file__).parent
OUT = HERE.parents[1] / "public" / "documents"
WORK = Path("/tmp/complydoc-documents")
# SEC asks automated clients to identify themselves.
AGENT = "complydoc-site-build/1.0 (build@example.com)"

DOCUMENTS = [
    {
        "id": "annual-report",
        "name": "Annual report",
        "title": "Apple Inc., Form 10-K, fiscal year 2025",
        "url": "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm",
    },
    {
        "id": "lease",
        "name": "Lease agreement",
        "title": "Lease for an office and warehouse, filed as an exhibit by SomaLogic, 2022",
        "url": "https://www.sec.gov/Archives/edgar/data/1837412/000121390022008085/ea155798ex10-2_somalogic.htm",
    },
]
WIDTH = 760


def fetch(url: str, target: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    target.write_bytes(urllib.request.urlopen(request, timeout=60).read())


def unread_pages(note: str) -> list[int]:
    """The page numbers in cd's note on pages it could not read, e.g. "pages 35, 40 have no text layer"."""
    match = re.match(r"pages? ([\d, and]+) ha", note or "")
    return [int(n) for n in re.findall(r"\d+", match.group(1))] if match else []


def drop_empty_pages(source: Path, target: Path) -> int:
    reader, writer = pypdf.PdfReader(source), pypdf.PdfWriter()
    for page in reader.pages:
        if len((page.extract_text() or "").strip()) > 60:  # a page of only a footer line is a print leftover
            writer.add_page(page)
    writer.write(target)
    return len(reader.pages) - len(writer.pages)


def main() -> None:
    WORK.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for spec in DOCUMENTS:
        name = spec["id"]
        html, printed, pdf = WORK / f"{name}.htm", WORK / f"{name}.printed.pdf", WORK / f"{name}.pdf"
        if not html.exists():
            fetch(spec["url"], html)
        subprocess.run(["node", str(HERE / "print_filing.cjs"), str(html), str(printed)], check=True)
        empty = drop_empty_pages(printed, pdf)

        started = time.perf_counter()
        doc = cd.load(str(pdf))
        seconds = time.perf_counter() - started

        folder = OUT / name
        folder.mkdir(exist_ok=True)
        for old in folder.glob("*.webp"):
            old.unlink()
        rendered = pdfium.PdfDocument(str(pdf))
        pages = []
        for number, text in doc.pages:
            page = rendered[number - 1]
            image = page.render(scale=WIDTH / page.get_width()).to_pil().convert("RGB")
            image.save(folder / f"p{number}.webp", quality=68, method=6)
            pages.append({"n": number, "w": image.width, "h": image.height, "text": text.replace("\r\n", "\n").strip()})
        data = {
            "id": name,
            "name": spec["name"],
            "title": spec["title"],
            "source": spec["url"],
            "pages": pages,
            "facts": {
                "pages": len(rendered),
                "verdict": doc.verdict,
                "unread": unread_pages(doc.unread),
                "masked": doc.masked,
                "removed": doc.removed,
                "seconds": round(seconds),
                "emptyPagesDropped": empty,
            },
        }
        (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
        print(name, data["facts"])


if __name__ == "__main__":
    main()
