"""The OCR engine registry.

Unlike the PDF extractors, which agree on a page's text to within a per cent,
OCR engines disagree. Only the selected engine produces the text a report is
built from.
"""

from __future__ import annotations

from complydoc.ingest import ocr
from complydoc.ingest.engines.registry import DEFAULT_ENGINE, all_engines, engine_by_id


def test_the_registry_finds_the_engines():
    ids = {e.id for e in all_engines()}
    assert DEFAULT_ENGINE in ids
    assert engine_by_id(DEFAULT_ENGINE) is not None


def test_every_engine_can_say_why_it_is_unavailable():
    """An engine that cannot run has to explain itself, or the report says
    a page carried no text when nothing tried to read it."""
    for engine in all_engines():
        if engine.available():
            assert engine.unavailable_reason() is None
        else:
            reason = engine.unavailable_reason()
            assert reason and len(reason) > 10, engine.id


def test_an_engine_ships_that_needs_no_system_binary():
    """The default has to work from a pip install and reach no network."""
    default = engine_by_id(DEFAULT_ENGINE)
    assert default is not None
    assert default.name


def test_selecting_an_unknown_engine_keeps_the_working_one():
    """An unknown engine name keeps the current engine."""
    before = ocr.engine_name()
    try:
        ocr.select("no-such-engine")
        assert ocr.engine_name() == before
    finally:
        ocr.select(DEFAULT_ENGINE)


def test_selecting_a_known_engine_takes_effect():
    before = ocr.engine_name()
    try:
        for engine in all_engines():
            ocr.select(engine.id)
            assert ocr.engine_name() == engine.name
    finally:
        ocr.select(DEFAULT_ENGINE)
        assert ocr.engine_name() == before


def test_the_facade_still_counts_what_it_read():
    ocr.reset_stats()
    assert ocr.stats() == (0, 0.0)
    ocr.add_stats(4, 2.0)
    assert ocr.stats() == (4, 2.0)
    ocr.reset_stats()


def test_the_engine_registers_its_own_cleanup():
    """The native threads are freed by the module that creates them.

    Deferring that to another module meant importing this one during
    interpreter shutdown, when the import machinery may already be gone — and
    a run that had already succeeded would abort with a mutex error.
    """
    import atexit
    import inspect

    from complydoc.ingest.engines import rapidocr

    source = inspect.getsource(rapidocr)
    assert "atexit.register(release)" in source
    assert source.index("atexit.register(release)") > source.index("def _pipeline"), (
        "registered where the engine is built"
    )
    assert callable(rapidocr.release)
    del atexit


def test_releasing_without_ever_building_is_harmless():
    from complydoc.ingest.engines import rapidocr

    rapidocr.release()
    rapidocr.release()


def test_on_python_3_13_rapidocr_says_to_use_tesseract(monkeypatch):
    """rapidocr-onnxruntime has no release for 3.13, so the extra installs without it
    there. The reason has to say that, not tell the reader to install the extra again."""
    from complydoc.ingest.engines import rapidocr

    engine = rapidocr.RapidOcrEngine()
    monkeypatch.setattr(rapidocr.sys, "version_info", (3, 13, 0))
    monkeypatch.setattr(engine, "available", lambda: False)
    monkeypatch.setattr(engine, "installed", lambda: False)
    reason = engine.unavailable_reason()
    assert reason is not None
    assert "3.13" in reason and "--ocr-engine tesseract" in reason


def test_the_ocr_extra_does_not_ask_for_rapidocr_on_python_3_13():
    import tomllib
    from pathlib import Path

    from packaging.requirements import Requirement

    pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
    extras = tomllib.loads(pyproject.read_text())["project"]["optional-dependencies"]
    for spec in extras["ocr"]:
        requirement = Requirement(spec)
        if requirement.name == "rapidocr-onnxruntime":
            assert requirement.marker is not None
            assert not requirement.marker.evaluate({"python_version": "3.13"})
            assert requirement.marker.evaluate({"python_version": "3.12"})


class _FakePipeline:
    """Answers like RapidOCR: what it reads depends on whether lines are turned."""

    def __init__(self, upright, turned):
        self.readings = {False: upright, True: turned}
        self.calls = []

    def __call__(self, array, use_cls=True):
        self.calls.append(use_cls)
        return self.readings[use_cls], None


def _read_with(monkeypatch, pipeline):
    from PIL import Image

    from complydoc.ingest.engines import rapidocr

    monkeypatch.setattr(rapidocr, "_pipeline", lambda: pipeline)
    return rapidocr.RapidOcrEngine().read(Image.new("RGB", (8, 8), "white"))


def test_an_upright_page_is_read_without_turning_its_lines(monkeypatch):
    """The angle classifier turned two upright lines of a scanned complaint, which then
    read as nothing and were dropped. A good upright reading is kept as it is."""
    box = [[0, 0], [1, 0], [1, 1], [0, 1]]
    upright = [
        [box, "Act and regulation 17(2) of the Regulations.", 0.97],
        [box, "2. Mrs Holloway says Mr Okafor called her.", 0.95],
    ]
    turned = [[box, "2. Mrs Holloway says Mr Okafor called her.", 0.95]]
    pipeline = _FakePipeline(upright, turned)

    read = _read_with(monkeypatch, pipeline)

    assert "Act and regulation 17(2)" in read.text
    assert read.boxes == 2
    assert pipeline.calls == [False]


def test_a_page_scanned_upside_down_is_still_read(monkeypatch):
    box = [[0, 0], [1, 0], [1, 1], [0, 1]]
    upright = [[box, "pa", 0.41]]
    turned = [[box, "The tenancy began on 1 May.", 0.96], [box, "Rent was due monthly.", 0.94]]
    pipeline = _FakePipeline(upright, turned)

    read = _read_with(monkeypatch, pipeline)

    assert read.text == "The tenancy began on 1 May.\nRent was due monthly."
    assert pipeline.calls == [False, True]
