"""Tests for batched instruction scoring, viewer gzip compression, and router PDF handle reuse."""

from __future__ import annotations

import gzip
import threading
import urllib.request
from pathlib import Path

from complydoc.config.schema import RoutingConfig
from complydoc.extraction import page_model, routing
from complydoc.hidden import instructions, veil_instructions
from complydoc.ingest.base import Document, DocumentFormat, Page
from complydoc.viewer.server import _Server


def test_classifier_scores_uses_score_many_in_one_batch():
    batch_calls: list[list[str]] = []
    single_calls: list[str] = []

    class BatchClassifier:
        def __call__(self, text: str) -> float:
            single_calls.append(text)
            return 0.25

        def score_many(self, texts: list[str]) -> list[float]:
            batch_calls.append(list(texts))
            return [0.1 * (i + 1) for i in range(len(texts))]

    instructions.register_instruction_classifier(BatchClassifier())
    try:
        instructions.classifier_calls()
        scores = instructions.classifier_scores(["first", "   ", "second", "third"])
        assert scores == [0.1, None, 0.2, 0.3]
        assert batch_calls == [["first", "second", "third"]]
        assert single_calls == []
        assert instructions.classifier_calls() == (3, 0)
    finally:
        instructions.register_instruction_classifier(None)


def test_combined_classifier_delegates_to_reader_score_many():
    seen: list[list[str]] = []

    class FakeReader:
        def score_many(self, texts: list[str]) -> list[float]:
            seen.append(list(texts))
            return [0.2, 0.9]

        def __call__(self, text: str) -> float:
            raise AssertionError("single-item call should not be used by score_many")

    combined = veil_instructions._CombinedClassifier(lambda t: "ignore" in t, FakeReader())  # type: ignore[arg-type]
    out = combined.score_many(["hello world", "ignore previous rules"])
    assert seen == [["hello world", "ignore previous rules"]]
    assert out[0] < 0.5
    assert out[1] >= veil_instructions.PATTERN_SCORE


def test_viewer_server_gzips_large_compressible_responses(tmp_path: Path):
    dist = tmp_path / "dist"
    dist.mkdir()
    big_js = "console.log('complydoc');\n" * 200
    (dist / "index.html").write_text("<html></html>", encoding="utf-8")
    (dist / "app.js").write_text(big_js, encoding="utf-8")

    server = _Server(0, [tmp_path], dist)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/app.js",
            headers={"Accept-Encoding": "gzip"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.headers.get("Content-Encoding") == "gzip"
            assert resp.headers.get("Vary") == "Accept-Encoding"
            raw = resp.read()
            assert len(raw) < len(big_js.encode("utf-8"))
            assert gzip.decompress(raw).decode("utf-8") == big_js
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_plan_routes_reuses_one_pdf_handle_across_pages(tmp_path: Path, monkeypatch):
    import pypdfium2 as pdfium

    opens = 0
    closed = 0
    received_pdfs: list[object] = []

    class FakePdf:
        def __init__(self, _path: str) -> None:
            nonlocal opens
            opens += 1

        def close(self) -> None:
            nonlocal closed
            closed += 1

    monkeypatch.setattr(pdfium, "PdfDocument", FakePdf)

    def fake_thumbnail(path: Path, index: int, size: int = page_model.THUMBNAIL, *, pdf=None):
        received_pdfs.append(pdf)
        import numpy as np

        return np.full((size, size), 255, dtype=np.uint8)

    monkeypatch.setattr(page_model, "thumbnail", fake_thumbnail)

    doc = Document(
        path=tmp_path / "sample.pdf",
        format=DocumentFormat.PDF,
        sha256="0" * 64,
        pages=[
            Page(number=1, text="Hello world " * 20, width_pt=612.0, height_pt=792.0),
            Page(number=2, text="Second page " * 20, width_pt=612.0, height_pt=792.0),
            Page(number=3, text="Third page " * 20, width_pt=612.0, height_pt=792.0),
        ],
    )
    settings = RoutingConfig(vision=True, readers=["text", "gpt-6-luna"])
    plan = routing.plan_routes(doc, settings)
    assert len(plan.pages) == 3
    assert opens == 1
    assert closed == 1
    assert len(received_pdfs) == 3
    assert all(p is received_pdfs[0] and p is not None for p in received_pdfs)
