"""Names from a token-classification model.

The model is an optional extra, so everything that needs it is skipped without
it. What does not need it is checked everywhere: a page is cut into windows
before it reaches a model that reads a few hundred tokens at a time, and a
window that lost track of its offset would report a name at the wrong place.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys

import pytest

from complydoc.sensitive.base import DetectorContext, model_windows
from complydoc.sensitive.detectors import token_classifier
from complydoc.sensitive.detectors.token_classifier import (
    TokenClassifierDetector,
    configured_models,
    model_available,
    use_server,
)
from complydoc.sensitive.registry import detector_by_id

MODEL = "Babelscape/wikineural-multilingual-ner"

requires_model = pytest.mark.skipif(
    importlib.util.find_spec("transformers") is None or not model_available(MODEL)[0],
    reason="the multilingual-names extra and a local copy of the model are not installed",
)


def test_the_detector_is_registered():
    """Pointing a category at it in YAML has to find it by name."""
    assert detector_by_id(TokenClassifierDetector.id) is not None


def test_a_short_page_is_one_window():
    text = "Signed by Jane Doe.\n"
    assert model_windows(text) == [(0, text)]


def test_a_long_page_is_cut_into_windows_that_still_know_where_they_are():
    page = "\n".join(f"Line {index}: some contract text." for index in range(400))
    pieces = model_windows(page)

    assert len(pieces) > 1, "a page this long has to be read in pieces"
    assert "".join(text for _, text in pieces) == page, "no text may be dropped"
    for offset, text in pieces:
        assert page[offset : offset + len(text)] == text, "an offset that slipped"


def test_windows_are_cut_at_line_boundaries():
    """An entity split across two windows is lost, so the cut goes where one ends."""
    page = "\n".join(f"Line {index}: some contract text." for index in range(400))
    for _, text in model_windows(page)[:-1]:
        assert text.endswith("\n")


def test_a_paragraph_without_line_breaks_is_read_twice_around_the_cut():
    """A name on the cut was half in each window, and part of it stayed on the page."""
    lead = "word " * 238
    page = lead + "Maria Santos" + " word" * 600
    assert lead.index("word") == 0 and len(lead) < 1200 < len(lead) + len("Maria Santos")

    pieces = model_windows(page)

    assert any("Maria Santos" in text for _, text in pieces), "whole in one window"
    covered = 0
    for offset, text in pieces:
        assert page[offset : offset + len(text)] == text, "an offset that slipped"
        assert offset <= covered, "text that no window reads"
        assert offset == 0 or page[offset - 1] == " ", "a window starting inside a word"
        covered = offset + len(text)
    assert covered == len(page)


def test_a_paragraph_without_spaces_is_still_read_to_its_end():
    page = "x" * 3000
    pieces = model_windows(page)
    assert pieces[-1][0] + len(pieces[-1][1]) == len(page)
    assert all(len(text) <= 1200 for _, text in pieces)


def test_what_two_windows_both_saw_is_one_entity(served):
    """The window that saw only the start of a name, and the one that saw it whole."""
    page = "word " * 238 + "Maria Santos" + " word" * 600
    at = page.index("Maria Santos")

    def read(model_name, windows):
        found = []
        for window in windows:
            seen = window.find("Maria")
            found.append([] if seen < 0 else [("PERSON", seen, min(seen + 12, len(window)), 0.95)])
        return found

    token_classifier.use_server(read)

    assert token_classifier.page_entities("any", page) == [("PERSON", at, at + 12, 0.95)]


def test_this_detector_is_what_the_shipped_configuration_prefers(config):
    """Veil Mini, Veil Nano, then spaCy, so a plain install still finds names."""
    assert configured_models(config.sensitive) == ["veil-mini", "veil-nano"]
    for category in ("person_name", "organisation_name"):
        chain = config.sensitive.categories[category].chain()
        assert [detector for detector, _ in chain] == [
            "token_classifier",
            "token_classifier",
            "ner",
        ]
        assert chain[-1][1].model is not None
        assert chain[-1][1].model.name == "en_core_web_sm"


@pytest.fixture
def served():
    """A stand-in for the audit's model, with Veil Mini's labels: Jane Doe, Acme."""
    requests: list[list[str]] = []

    def read(model_name, windows):
        requests.append(list(windows))
        found = []
        for window in windows:
            entities = []
            for word, label in (("Jane Doe", "PERSON"), ("Acme", "ORG")):
                start = window.find(word)
                if start >= 0:
                    entities.append((label, start, start + len(word), 0.99))
            found.append(entities)
        return found

    token_classifier._entities_by_page.clear()
    use_server(read)
    yield requests
    use_server(None)
    token_classifier._entities_by_page.clear()


def _context(config, category):
    return DetectorContext(category, config.sensitive.categories[category])


def test_a_page_is_read_once_for_people_and_organisations(config, served):
    """Both categories name the same model, which used to read every page twice."""
    text = "Signed by Jane Doe for Acme.\n"
    detector = TokenClassifierDetector()
    people = detector.find(text, _context(config, "person_name"))
    organisations = detector.find(text, _context(config, "organisation_name"))

    assert [text[f.start : f.end] for f in people] == ["Jane Doe"]
    assert [text[f.start : f.end] for f in organisations] == ["Acme"]
    assert len(served) == 1


def test_a_document_is_read_ahead_in_one_request(config, served):
    long_page = "\n".join(f"Line {index}: some contract text." for index in range(400))
    long_page += "\nSigned by Jane Doe.\n"
    pages = ["Acme invoice.\n", long_page]
    detector = TokenClassifierDetector()
    detector.prepare(pages, _context(config, "person_name"))

    assert len(served) == 1, "every window of every page in one batch"
    assert len(served[0]) == 1 + len(model_windows(long_page))
    found = detector.find(long_page, _context(config, "person_name"))
    assert [long_page[f.start : f.end] for f in found] == ["Jane Doe"], "an offset that slipped"
    assert len(served) == 1, "the page was already read"


def test_a_worker_reads_with_the_cpu(monkeypatch):
    """Metal cannot compile a kernel in a process forked without a fresh start."""
    assert token_classifier._device() is None, "the audit's own process uses the best device"
    monkeypatch.setattr(token_classifier, "parent_process", lambda: object())
    assert token_classifier._device() == "cpu"


@requires_model
def test_it_finds_names_in_a_language_the_shipped_model_does_not_read(config):
    from complydoc.sensitive.scanner import scan_text

    settings = config.override(
        {
            "sensitive.categories.person_name.detector": "token_classifier",
            "sensitive.categories.person_name.model.name": MODEL,
            "sensitive.categories.person_name.model.entity_labels": ["PER"],
        }
    )
    text = "O contrato foi assinado por Maria Ferreira em Lisboa.\n"
    matches, unavailable = scan_text(text, settings.sensitive)

    assert not unavailable
    found = [m for m in matches if m.category == "person_name"]
    assert found, "the Portuguese name should be found"
    assert found[0].confidence is not None, "a score the confidence floor can read"
    assert found[0].evidence == "model"


@requires_model
def test_a_name_past_the_token_ceiling_is_still_found(config):
    """What the windows are for: a model reads a few hundred tokens at a time."""
    from complydoc.sensitive.scanner import scan_text

    settings = config.override(
        {
            "sensitive.categories.person_name.detector": "token_classifier",
            "sensitive.categories.person_name.model.name": MODEL,
            "sensitive.categories.person_name.model.entity_labels": ["PER"],
        }
    )
    filler = "\n".join(
        f"Line {index}: routine text with nothing of interest." for index in range(60)
    )
    page = f"{filler}\nThe final signatory is Giulia Bianchi.\n"
    matches, _ = scan_text(page, settings.sensitive)

    assert [m for m in matches if m.category == "person_name"], (
        "a name after the first few hundred tokens was missed"
    )


def test_a_missing_model_is_reported_rather_than_downloaded():
    """A scan runs inside the network guard, so nothing is fetched to fix this.

    There are two ways to be unavailable and each has its own thing to say: the
    extra is not installed, or it is and the model is not on the machine. Which
    exception the library raises for a model it cannot find varies, so what is
    checked is that the reason tells the reader what to do about it.
    """
    ok, reason = model_available("complydoc/no-such-model-exists")

    assert not ok
    assert reason
    if importlib.util.find_spec("transformers") is None:
        assert "multilingual-names" in reason, "say which extra is missing"
    else:
        assert "complydoc/no-such-model-exists" in reason, "say which model to fetch"


@requires_model
def test_the_offline_switch_is_set_before_the_library_is_imported(tmp_path):
    """The bug this guards: a scan reached the hub and the guard stopped it.

    `huggingface_hub` reads its offline setting once, as it is imported, so a
    value set afterwards is never seen. The weights come from the cache either
    way; what went to the network was the tokenizer asking for its templates.

    It has to be a fresh process. By the time this suite reaches here another
    test may have imported the library already, and then the ordering under
    test no longer happens.
    """
    script = """
import sys
from complydoc import offline
from complydoc.sensitive.detectors.token_classifier import model_available

offline.arm()                      # armed first, exactly as an audit does
assert "transformers" not in sys.modules, "the library must not be imported yet"
ok, reason = model_available("Babelscape/wikineural-multilingual-ner")
print("OK" if ok else f"FAILED {reason}")
"""
    # The real HOME: the model cache lives under it, and a fresh HOME would
    # hide the weights and pass this test for the wrong reason.
    environment = dict(os.environ)
    environment["PYTHONPATH"] = ":".join(sys.path)
    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
        env=environment,
    )
    unavailable = ("not on this machine", "needs the optional extra")
    if "FAILED" in result.stdout and any(text in result.stdout for text in unavailable):
        pytest.skip("the extra or the model is not installed in the subprocess")
    assert "OK" in result.stdout, f"{result.stdout}\n{result.stderr[-2000:]}"


@requires_model
def test_the_model_loads_when_transformers_was_imported_first():
    """What happens under LangChain, which imports `transformers` before complydoc.

    The offline switches are read as the library is imported, so they came too
    late: the load reached for the network, the scan's guard stopped it, and the
    scan fell back to the small English model while reporting the multilingual
    one as missing. It found "John Smith" and lost "Jane Doe" and "Acme Holdings
    Ltd". A fresh process is the only way to import in that order.
    """
    script = """
import transformers
import complydoc as cd
text = "EMPLOYEE RECORD\\nName: Jane Doe\\nEmployer: Acme Holdings Ltd\\n"
found = cd.scan_text(text)
print(sorted(m.category for m in found.matches))
"""
    # As a user's shell has it. Loading the model in this process, which the skip
    # check above does, sets the offline switches, and a child would inherit them
    # and never import in the order that went wrong.
    env = {
        k: v for k, v in os.environ.items() if k not in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")
    }
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, timeout=300, env=env
    )
    assert result.returncode == 0, result.stderr[-2000:]
    found = result.stdout.strip().splitlines()[-1]
    assert "person_name" in found, "Jane Doe"
    assert "organisation_name" in found, "Acme Holdings Ltd"


def test_a_name_starting_a_line_loses_the_line_break_before_it(monkeypatch):
    # A SentencePiece tokenizer hands a word's token the line break before it.
    page = "Invoice to:\nMaria Santos\n"
    start = page.index("\nMaria")

    def classify(windows, batch_size):
        return [
            [{"entity_group": "PER", "start": start, "end": start + 13, "score": 0.99}]
            for _ in windows
        ]

    monkeypatch.setattr(token_classifier, "_load", lambda _name: classify)
    [[(label, begin, end, _score)]] = token_classifier.classify_windows("any", [page])
    assert (label, page[begin:end]) == ("PER", "Maria Santos")


# A BIOES model, as Veil's are: O, then B, I, E and S for each label.
BIOES = ["O"] + [f"{prefix}-{label}" for label in ("PERSON", "ADDRESS") for prefix in "BIES"]


def _rows(page, tokens, tag_of):
    """Log-probabilities that put almost all the weight on each token's tag."""
    import math

    rows, offsets = [], []
    position = 0
    for token in tokens:
        start = page.index(token, position)
        position = start + len(token)
        offsets.append((start, position))
        wanted = BIOES.index(tag_of.get(token, "O"))
        rows.append(
            [math.log(0.96 if k == wanted else 0.04 / (len(BIOES) - 1)) for k in range(len(BIOES))]
        )
    return rows, offsets


def test_a_model_that_marks_last_and_single_tokens_is_read_as_bioes():
    assert token_classifier._is_bioes(BIOES)
    assert not token_classifier._is_bioes(["O", "B-PER", "I-PER", "B-ORG", "I-ORG"])
    assert token_classifier._is_bioes(["O", "B-PER", "I-PER", "L-PER", "U-PER"]), "BILOU too"


def test_a_name_ending_on_its_last_token_comes_back_whole():
    """The leak this guards: E- was a group of its own, and "Gome|s" left the "s" on the page."""
    page = "Senhorio: Helena Carvalho Gomes, NIF 211813427."
    tokens = ["Senhorio", ":", "Helena", "Carvalho", "Go", "mes", ",", "NIF"]
    tags = {"Helena": "B-PERSON", "Carvalho": "I-PERSON", "Go": "I-PERSON", "mes": "E-PERSON"}
    rows, offsets = _rows(page, tokens, tags)

    found = token_classifier._bioes_entities(page, rows, offsets, BIOES)

    assert [(e["entity_group"], page[e["start"] : e["end"]]) for e in found] == [
        ("PERSON", "Helena Carvalho Gomes")
    ]
    assert 0.9 < found[0]["score"] <= 1.0


def test_a_one_token_name_is_found():
    """S- was dropped as a label no category asks for, and "SOFIA" stayed visible."""
    page = "SOFIA MARTINS PINTO\n"
    tags = {"SOFIA": "S-PERSON"}
    rows, offsets = _rows(page, ["SOFIA"], tags)

    found = token_classifier._bioes_entities(page, rows, offsets, BIOES)
    assert [page[e["start"] : e["end"]] for e in found] == ["SOFIA"]


def test_a_tag_sequence_that_cannot_happen_is_read_as_the_likeliest_one_that_can():
    """B, then O, then E is a name with a hole in it. The decoder takes the legal path instead."""
    page = "Titular: Nelson Valente\n"
    import math

    tokens = ["Nelson", "Valent", "e"]
    rows, offsets = _rows(page, tokens, {"Nelson": "B-PERSON", "e": "E-PERSON"})
    # "Valent" leans O, but I-PERSON is close behind.
    rows[1] = [math.log(0.04 / (len(BIOES) - 1))] * len(BIOES)
    rows[1][BIOES.index("O")] = math.log(0.55)
    rows[1][BIOES.index("I-PERSON")] = math.log(0.41)

    found = token_classifier._bioes_entities(page, rows, offsets, BIOES)
    assert [page[e["start"] : e["end"]] for e in found] == ["Nelson Valente"]


def test_pieces_of_one_address_are_one_span_and_a_lone_comma_is_dropped():
    page = "residente em Rua de Cedofeita, 360, 4100-130 Porto, email"
    tokens = ["Rua", "de", "Cedofeita", ",", "360", ",", "4100-130", "Porto", ",", "email"]
    tags = {
        "Rua": "B-ADDRESS",
        "de": "I-ADDRESS",
        "Cedofeita": "I-ADDRESS",
        "360": "E-ADDRESS",
        "4100-130": "B-ADDRESS",
        "Porto": "E-ADDRESS",
    }
    rows, offsets = _rows(page, tokens, tags)
    # The first comma sits inside the address: a model that has it as I- keeps it.
    rows[3] = rows[1]

    found = token_classifier._bioes_entities(page, rows, offsets, BIOES)
    assert [page[e["start"] : e["end"]] for e in found] == [
        "Rua de Cedofeita, 360",
        "4100-130 Porto",
    ]


def test_two_names_with_punctuation_between_them_stay_two():
    page = "Maria Santos, Pedro Costa"
    tokens = ["Maria", "Santos", ",", "Pedro", "Costa"]
    tags = {"Maria": "B-PERSON", "Santos": "E-PERSON", "Pedro": "B-PERSON", "Costa": "E-PERSON"}
    rows, offsets = _rows(page, tokens, tags)

    found = token_classifier._bioes_entities(page, rows, offsets, BIOES)
    assert [page[e["start"] : e["end"]] for e in found] == ["Maria Santos", "Pedro Costa"]


def test_a_span_that_stops_inside_a_word_takes_the_whole_word():
    """Whatever the model, a mask that ends mid-word leaves the rest of it readable."""
    page = "Contact: Chloe Adeyemi, telephone"
    start, end = page.index("Chloe"), page.index("mi,")
    assert page[slice(*token_classifier._trimmed(page, start, end))] == "Chloe Adeyemi"
    start = page.index("hloe")
    assert page[slice(*token_classifier._trimmed(page, start, end))] == "Chloe Adeyemi"


@pytest.mark.skipif(
    importlib.util.find_spec("transformers") is None or importlib.util.find_spec("torch") is None,
    reason="the multilingual-names extra is not installed",
)
def test_a_bioes_model_is_loaded_with_its_own_reader(tmp_path, monkeypatch):
    """A tiny BIOES model on disk: the reader batches, pads a short window and maps offsets back."""
    import torch
    from transformers import BertConfig, BertForTokenClassification, BertTokenizerFast

    words = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "maria", "santos", "lives", "in", "porto", "."]
    (tmp_path / "vocab.txt").write_text("\n".join(words) + "\n")
    BertTokenizerFast(vocab_file=str(tmp_path / "vocab.txt")).save_pretrained(tmp_path)
    config = BertConfig(
        vocab_size=len(words),
        hidden_size=16,
        num_hidden_layers=1,
        num_attention_heads=2,
        intermediate_size=16,
        id2label=dict(enumerate(BIOES)),
        label2id={tag: k for k, tag in enumerate(BIOES)},
    )
    torch.manual_seed(0)
    model = BertForTokenClassification(config)
    with torch.no_grad():  # whatever the input, every token reads as S-PERSON
        model.classifier.weight.zero_()
        model.classifier.bias.zero_()
        model.classifier.bias[BIOES.index("S-PERSON")] = 5.0
    model.save_pretrained(tmp_path)
    token_classifier._load_once.cache_clear()

    reader = token_classifier._load(str(tmp_path))
    assert isinstance(reader, token_classifier._BioesReader)
    pages = ["maria santos lives in porto.", "porto."]
    entities = token_classifier.classify_windows(str(tmp_path), pages)

    assert len(entities) == 2
    # Every token is S-PERSON, and one-token entities a space apart are one span.
    for page, found in zip(pages, entities, strict=True):
        assert [(label, page[start:end]) for label, start, end, _ in found] == [("PERSON", page)]
    token_classifier._load_once.cache_clear()


# ------------------------------------------------------- downloaded models


def test_a_downloaded_model_name_is_resolved_to_its_folder(tmp_path, monkeypatch):
    from complydoc.sensitive import downloads

    monkeypatch.setenv("COMPLYDOC_HOME", str(tmp_path))
    assert downloads.resolve("veil-mini") == "veil-mini"  # not downloaded: left as it is
    folder = tmp_path / "models" / "veil-mini"
    folder.mkdir(parents=True)
    (folder / "config.json").write_text("{}")
    assert downloads.resolve("veil-mini") == str(folder)
    assert downloads.resolve("Babelscape/wikineural-multilingual-ner") == (
        "Babelscape/wikineural-multilingual-ner"
    )


@pytest.mark.parametrize("name", ["veil-mini", "veil-nano"])
def test_a_missing_model_of_ours_says_how_to_download_it(name, tmp_path, monkeypatch):
    monkeypatch.setenv("COMPLYDOC_HOME", str(tmp_path))
    ok, reason = model_available(name)
    assert not ok
    assert f"complydoc download-model {name}" in reason


def test_nano_is_one_onnx_download_that_states_its_alphabet():
    from complydoc.sensitive import downloads

    spec = downloads.MODELS["veil-nano"]
    assert (spec.url, spec.sha256, spec.folder) == (
        spec.onnx_url,
        spec.onnx_sha256,
        spec.onnx_folder,
    )
    assert spec.url.endswith(f"/{spec.folder}.tar.gz")
    assert "Latin alphabet only" in spec.notice and "Latin alphabet only" in spec.after


def test_nano_reads_the_names_when_mini_is_not_installed(config, monkeypatch):
    """The document is read ahead with the model that answers, in one request."""
    from complydoc.sensitive.scanner import prepare, scan_text

    asked: list[str] = []

    def read(model_name, windows):
        asked.append(model_name)
        if model_name == "veil-mini":
            raise token_classifier.DetectorUnavailableError("not here")
        return [[("PERSON", 0, 8, 0.99)] for _ in windows]

    monkeypatch.setattr(token_classifier, "_server", read)
    pages = ["Jane Doe signed page one.", "Jane Doe signed page two."]
    prepare(pages, config.sensitive)
    assert asked.count("veil-nano") == 1
    assert all(token_classifier.is_cached(page, config.sensitive) for page in pages)
    matches, unavailable = scan_text(pages[0], config.sensitive)
    assert "person_name" in {match.category for match in matches}
    assert "person_name" not in unavailable


def test_the_download_is_refused_when_its_checksum_differs(tmp_path, monkeypatch):
    import io
    import tarfile

    from complydoc.sensitive import downloads

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        data = b"{}"
        info = tarfile.TarInfo("veil-1-mini-v0.8/config.json")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    payload = buffer.getvalue()

    class Reply(io.BytesIO):
        def __init__(self, data):
            super().__init__(data)
            self.headers = {"Content-Length": str(len(data))}

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setenv("COMPLYDOC_HOME", str(tmp_path))
    monkeypatch.setattr(downloads.urllib.request, "urlopen", lambda *a, **k: Reply(payload))
    with pytest.raises(ValueError, match="checksum"):
        downloads.install("veil-mini")
    assert downloads.installed_path("veil-mini") is None

    import hashlib
    from dataclasses import replace

    spec = replace(downloads.MODELS["veil-mini"], sha256=hashlib.sha256(payload).hexdigest())
    monkeypatch.setitem(downloads.MODELS, "veil-mini", spec)
    folder = downloads.install("veil-mini")
    assert (folder / "config.json").is_file()
    assert "Apache" in (folder / "NOTICE").read_text()


def test_the_onnx_build_installs_into_the_same_folder(tmp_path, monkeypatch):
    import hashlib
    import io
    import tarfile
    from dataclasses import replace

    from complydoc.sensitive import downloads

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name in ("config.json", "model.onnx"):
            data = b"{}"
            info = tarfile.TarInfo(f"veil-1-mini-v0.8-onnx/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    payload = buf.getvalue()

    class Reply(io.BytesIO):
        headers: dict = {}  # noqa: RUF012

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setenv("COMPLYDOC_HOME", str(tmp_path))
    monkeypatch.setattr(downloads.urllib.request, "urlopen", lambda *a, **k: Reply(payload))
    spec = replace(downloads.MODELS["veil-mini"], onnx_sha256=hashlib.sha256(payload).hexdigest())
    monkeypatch.setitem(downloads.MODELS, "veil-mini", spec)
    folder = downloads.install("veil-mini", onnx=True)
    assert (folder / "model.onnx").is_file()
    assert "Apache" in (folder / "NOTICE").read_text()
    assert downloads.install("veil-mini", onnx=True) == folder


def test_a_model_without_an_onnx_build_is_refused(monkeypatch):
    from dataclasses import replace

    from complydoc.sensitive import downloads

    spec = replace(downloads.MODELS["veil-mini"], onnx_url="")
    monkeypatch.setitem(downloads.MODELS, "veil-mini", spec)
    with pytest.raises(ValueError, match="no ONNX build"):
        downloads.install("veil-mini", onnx=True)


def test_download_model_onnx_prints_onnx_extra_hint(tmp_path, monkeypatch):
    from typer.testing import CliRunner

    from complydoc.cli import app
    from complydoc.sensitive import downloads

    monkeypatch.setattr(downloads, "install", lambda name, force=False, onnx=False: tmp_path / name)
    runner = CliRunner()
    onnx_out = runner.invoke(app, ["download-model", "veil-mini", "--onnx"])
    assert onnx_out.exit_code == 0
    assert "complydoc[onnx]" in onnx_out.output
    assert "multilingual-names" not in onnx_out.output

    pt_out = runner.invoke(app, ["download-model", "veil-mini"])
    assert pt_out.exit_code == 0
    assert "multilingual-names" in pt_out.output


def _serving(entity_text, page):
    """A stand-in model that finds `entity_text` on `page`, and nothing else."""
    start = page.index(entity_text)

    def read(model_name, windows):
        return [[("PERSON", start, start + len(entity_text), 0.99)] for _ in windows]

    token_classifier._entities_by_page.clear()
    use_server(read)


@pytest.fixture
def unserved():
    yield
    use_server(None)
    token_classifier._entities_by_page.clear()


def test_a_name_wrapped_across_two_lines_of_a_paragraph_is_found(config, unserved):
    """A paragraph breaks its lines where the width ends, in the middle of a name as
    readily as anywhere else, and the name is still a name."""
    page = (
        "Key management comprises the executive directors and the Group Executive Committee."
        " Mr Henrik\nLindqvist, our Chief Executive Officer, received the compensation shown\n"
        "below. There were no loans to directors outstanding at the year end.\n"
    )
    _serving("Henrik\nLindqvist", page)
    found = TokenClassifierDetector().find(page, _context(config, "person_name"))
    assert [page[f.start : f.end] for f in found] == ["Henrik\nLindqvist"]


def test_an_entity_that_runs_a_short_line_into_the_next_is_still_dropped(config, unserved):
    """A label or a table cell ending a line is not a wrapped paragraph: the model joining it
    to the next line is the artefact `drop_multiline` is for."""
    page = "Invoice to\nMaria Santos\nRua Augusta 12\n"
    _serving("to\nMaria Santos", page)
    found = TokenClassifierDetector().find(page, _context(config, "person_name"))
    assert found == []


def test_viterbi_uses_the_same_predecessors_for_inside_and_end():
    tags = ["I-X", "E-Y", "O", "B-X", "S-X", "I-Y", "B-Y", "E-X"]
    # The second X can continue or close with equal score. Only continuing
    # permits the final E-X. The next entity must use Y's own predecessors.
    rows = [
        [0.0 if i in allowed else -20.0 for i in range(len(tags))]
        for allowed in ((3,), (0, 7), (7,), (6,), (1,))
    ]
    assert token_classifier._viterbi(rows, tags) == [3, 0, 7, 6, 1]
