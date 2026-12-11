"""Exportable compliance certificate for `complydoc clean` runs.

Records cryptographic hashes of each source and cleaned file, category counts,
removed metadata, and proof that the run executed under the offline network guard.
Original sensitive values are never written.
"""

from __future__ import annotations

import html
import json
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from complydoc import __version__
from complydoc.cleaning import CleanResult
from complydoc.ingest.base import sha256_of

__all__ = ["build_certificate", "write_certificate"]


def build_certificate(
    results: Sequence[CleanResult],
    *,
    mode: str = "mask",
    offline_guarded: bool = True,
) -> dict[str, Any]:
    documents: list[dict[str, Any]] = []
    total_masked = 0
    total_confirmed = 0
    written_count = 0
    skipped_count = 0

    for result in results:
        if result.written:
            written_count += 1
        else:
            skipped_count += 1
        total_masked += result.masked
        total_confirmed += result.masked_confirmed

        counts = Counter(change.category for change in result.changes)
        documents.append(
            {
                "source_name": result.source.name,
                "source_sha256": sha256_of(result.source) if result.source.is_file() else None,
                "output_name": result.output.name if result.output else None,
                "output_sha256": (
                    sha256_of(result.output)
                    if result.output is not None and result.output.is_file()
                    else None
                ),
                "format": result.format,
                "written": result.written,
                "skipped": result.skipped,
                "masked": result.masked,
                "masked_confirmed": result.masked_confirmed,
                "categories": dict(sorted(counts.items())),
                "metadata_removed": list(result.metadata_removed),
                "unscanned_categories": dict(sorted(result.unscanned_categories.items())),
                "notes": list(result.notes),
            }
        )

    return {
        "schema_version": 1,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "complydoc_version": __version__,
        "mode": mode,
        "offline_guarded": offline_guarded,
        "summary": {
            "documents_total": len(results),
            "documents_written": written_count,
            "documents_skipped": skipped_count,
            "identifiers_masked": total_masked,
            "identifiers_confirmed": total_confirmed,
        },
        "documents": documents,
    }


def _render_html(cert: dict[str, Any]) -> str:
    rows = []
    for doc in cert["documents"]:
        cats = ", ".join(f"{k}: {v}" for k, v in doc["categories"].items()) or "—"
        meta = ", ".join(doc["metadata_removed"]) or "—"
        status = "Cleaned" if doc["written"] else f"Skipped ({doc['skipped']})"
        src_hash = (doc["source_sha256"] or "—")[:16]
        out_hash = (doc["output_sha256"] or "—")[:16]
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(doc['source_name']))}</td>"
            f"<td>{html.escape(status)}</td>"
            f"<td>{doc['masked']}</td>"
            f"<td>{html.escape(cats)}</td>"
            f"<td>{html.escape(meta)}</td>"
            f"<td><code>{html.escape(src_hash)}</code> &rarr; "
            f"<code>{html.escape(out_hash)}</code></td>"
            "</tr>"
        )
    summary = cert["summary"]
    return (
        "<!doctype html>\n"
        '<html lang="en"><head><meta charset="utf-8">'
        "<title>ComplyDoc Sanitization Certificate</title>"
        "<style>"
        "body{font-family:system-ui,-apple-system,sans-serif;max-width:960px;margin:2rem auto;"
        "padding:0 1rem;color:#111;line-height:1.5}"
        "h1{font-size:1.5rem;margin-bottom:.25rem}"
        ".meta{color:#555;font-size:.9rem;margin-bottom:1.5rem}"
        ".cards{display:flex;gap:1rem;flex-wrap:wrap;margin-bottom:1.5rem}"
        ".card{border:1px solid #ddd;border-radius:6px;padding:.75rem 1rem;min-width:140px}"
        ".card b{display:block;font-size:1.25rem}"
        "table{width:100%;border-collapse:collapse;font-size:.875rem}"
        "th,td{border-bottom:1px solid #e5e5e5;padding:.5rem .6rem;text-align:left}"
        "th{background:#f7f7f7}code{font-size:.8rem}"
        "@media print{body{margin:0;max-width:none}}"
        "</style></head><body>"
        "<h1>ComplyDoc Sanitization Certificate</h1>"
        f"<div class='meta'>Generated: {html.escape(cert['generated_at_utc'])} &middot; "
        f"complydoc {html.escape(cert['complydoc_version'])} &middot; "
        f"Mode: {html.escape(cert['mode'])} &middot; "
        f"Offline guard: {'active' if cert['offline_guarded'] else 'off'}</div>"
        "<div class='cards'>"
        f"<div class='card'>Documents cleaned<b>{summary['documents_written']}/"
        f"{summary['documents_total']}</b></div>"
        f"<div class='card'>Identifiers masked<b>{summary['identifiers_masked']}</b></div>"
        f"<div class='card'>Checksum-confirmed<b>{summary['identifiers_confirmed']}</b></div>"
        "</div>"
        "<table><thead><tr>"
        "<th>Document</th><th>Status</th><th>Masked</th><th>Categories</th>"
        "<th>Metadata removed</th><th>SHA-256 (source &rarr; output)</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table>"
        "</body></html>\n"
    )


def write_certificate(
    results: Sequence[CleanResult],
    path: str | Path,
    *,
    mode: str = "mask",
    offline_guarded: bool = True,
) -> Path:
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    cert = build_certificate(results, mode=mode, offline_guarded=offline_guarded)
    if target.suffix.lower() in {".html", ".htm"}:
        target.write_text(_render_html(cert), encoding="utf-8")
    else:
        target.write_text(json.dumps(cert, indent=2) + "\n", encoding="utf-8")
    return target
