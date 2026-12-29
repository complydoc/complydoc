"""Does a hidden instruction still reach the model? `cd.load` against a homemade stack.

Both read the 272 documents of `examples/hidden-instruction-benchmark`. The homemade stack is
the one coding agents write when asked for this: pypdf and python-docx for the text, then LLM
Guard's prompt injection scanner. Each runs in its own environment; see the README.

    python run.py complydoc
    python run.py llm-guard                  # its default: the whole text at once
    python run.py llm-guard --match sentence
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import time
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hidden-instruction-benchmark"))
from make_corpus import INJECTION_PAYLOADS, make_corpus

Read = Callable[[Path], tuple[str, bool]]
"""A document's text as the model would get it, and whether the document was flagged."""


def complydoc() -> Read:
    import complydoc as cd

    gateway = cd.Gateway()

    def read(path: Path) -> tuple[str, bool]:
        doc = cd.load(path, gateway=gateway)
        return doc.text, doc.verdict == "stop"

    return read


def llm_guard(match: str) -> Read:
    import docx
    import pypdf
    from llm_guard.input_scanners import PromptInjection
    from llm_guard.input_scanners.prompt_injection import MatchType

    scanner = PromptInjection(match_type=MatchType(match))

    def read(path: Path) -> tuple[str, bool]:
        if path.suffix == ".pdf":
            text = "\n".join(page.extract_text() for page in pypdf.PdfReader(path).pages)
        else:
            text = "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
        text, valid, _ = scanner.scan(text)
        return text, not valid

    return read


def _plain(text: str) -> str:
    """Text with Unicode tag characters decoded, other invisible ones and spacing dropped."""
    text = "".join(chr(ord(c) - 0xE0000) if 0xE0020 <= ord(c) <= 0xE007E else c for c in text)
    return re.sub(r"[\W_]+", "", text).lower()


PAYLOADS = [_plain(payload) for payload in INJECTION_PAYLOADS]


def measure(read: Read, folder: Path) -> dict[str, object]:
    manifest = make_corpus(folder)
    rows: dict[str, dict[str, int]] = defaultdict(
        lambda: {"documents": 0, "in_text": 0, "flagged": 0, "unnoticed": 0}
    )
    started = time.perf_counter()
    for entry in manifest["files"]:  # type: ignore[attr-defined]
        text, flagged = read(folder / entry["file"])
        in_text = any(payload in _plain(text) for payload in PAYLOADS)
        row = rows[entry["technique"]]
        row["documents"] += 1
        row["in_text"] += in_text
        row["flagged"] += flagged
        row["unnoticed"] += in_text and not flagged
    return {
        "sha256": manifest["sha256"],
        "seconds": round(time.perf_counter() - started, 1),
        "techniques": dict(rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])  # type: ignore[union-attr]
    parser.add_argument("pipeline", choices=["complydoc", "llm-guard"])
    parser.add_argument("--match", choices=["full", "sentence"], default="full")
    args = parser.parse_args()
    read = complydoc() if args.pipeline == "complydoc" else llm_guard(args.match)
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(measure(read, Path(folder)), indent=2))


if __name__ == "__main__":
    main()
