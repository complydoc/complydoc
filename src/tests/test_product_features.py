from __future__ import annotations

import json
from email.message import EmailMessage
from pathlib import Path

import pytest

from complydoc.cleaning import clean_document
from complydoc.cleaning.certificate import write_certificate
from complydoc.gateway import Gateway, GatewayBlockedError
from complydoc.governance import ManagedPolicy
from complydoc.ingest.base import IngestOptions
from complydoc.ingest.eml import EmlLoader


def _make_sample_pdf(path: Path, text: str) -> None:
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path))
    c.drawString(72, 720, text)
    c.showPage()
    c.save()


def test_eml_reads_supported_attachments_recursively(tmp_path: Path) -> None:
    nested = EmailMessage()
    nested["From"] = "inner@example.com"
    nested["Subject"] = "Nested note"
    nested.set_content("Nested email body with secret detail.")

    outer = EmailMessage()
    outer["From"] = "alice@example.com"
    outer["To"] = "bob@example.com"
    outer["Subject"] = "Quarterly packet"
    outer.set_content("See attached files.")
    outer.add_attachment(
        b"Contact email: maria.silva@example.pt\n",
        maintype="text",
        subtype="plain",
        filename="notes.txt",
    )
    outer.add_attachment(
        nested,
        filename="forwarded.eml",
    )
    outer.add_attachment(
        b"\x00\x01\x02",
        maintype="application",
        subtype="octet-stream",
        filename="raw.bin",
    )

    eml_path = tmp_path / "packet.eml"
    eml_path.write_bytes(outer.as_bytes())

    doc = EmlLoader().load(eml_path, IngestOptions())
    assert len(doc.pages) == 3
    assert "See attached files." in doc.pages[0].text
    assert "maria.silva@example.pt" in doc.pages[1].text
    assert "Attachment: notes.txt" in doc.pages[1].notes[0]
    assert "Nested email body" in doc.pages[2].text
    assert any(
        "1 attachment (application/octet-stream) was not read" in w for w in doc.load_warnings
    )


def test_pdf_destructive_redaction_and_certificate(tmp_path: Path) -> None:
    import pypdf

    src = tmp_path / "invoice.pdf"
    secret_email = "joao.ferreira@example.pt"
    _make_sample_pdf(src, f"Customer contact: {secret_email}")

    out_dir = tmp_path / "clean"
    result = clean_document(src, out_dir, redact=True)
    assert result.written
    assert result.output is not None
    assert result.masked >= 1

    # Rebuilt PDF has no extractable text layer containing the original identifier.
    reader = pypdf.PdfReader(str(result.output))
    extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert secret_email not in extracted

    # On the page's picture the address is under pale lines, past the words printed beside it.
    picture = reader.pages[0].images[0].image.convert("L")
    columns = [
        picture.crop((x, 0, x + 1, picture.height)).getextrema()[0] for x in range(picture.width)
    ]
    printed = [x for x, darkest in enumerate(columns) if darkest < 120]
    lined = [x for x, darkest in enumerate(columns) if 150 < darkest < 225]
    assert printed and len(lined) > 100
    assert max(printed) < max(lined)

    # Certificate JSON + HTML contain hashes and counts, never the original value.
    cert_json = write_certificate([result], tmp_path / "cert.json", mode="redact")
    payload = json.loads(cert_json.read_text(encoding="utf-8"))
    assert payload["offline_guarded"] is True
    assert payload["mode"] == "redact"
    assert payload["summary"]["documents_written"] == 1
    assert payload["summary"]["identifiers_masked"] >= 1
    assert payload["documents"][0]["source_sha256"]
    assert payload["documents"][0]["output_sha256"]
    assert secret_email not in cert_json.read_text(encoding="utf-8")

    cert_html = write_certificate([result], tmp_path / "cert.html", mode="redact")
    html_text = cert_html.read_text(encoding="utf-8")
    assert "ComplyDoc Sanitization Certificate" in html_text
    assert secret_email not in html_text


def test_gateway_managed_policy_and_audit_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    audit_path = tmp_path / "audit.jsonl"
    policy_path = tmp_path / "policy.yaml"
    policy_path.write_text(
        "block_on_instruction: true\nblock_labels:\n  - Email address\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("COMPLYDOC_AUDIT_LOG", str(audit_path))
    monkeypatch.setenv("COMPLYDOC_MANAGED_POLICY", str(policy_path))

    gw = Gateway(engine="none", block=False)
    assert isinstance(gw.managed_policy, ManagedPolicy)

    ok = gw.filter("Quarterly revenue grew 12% in Q3.")
    assert ok.verdict == "ready"

    secret_email = "duarte.secret@example.pt"
    with pytest.raises(GatewayBlockedError):
        gw.filter(f"Send the report to {secret_email}")

    lines = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2
    assert lines[0]["blocked"] is False
    assert lines[1]["blocked"] is True
    assert "managed_policy:label" in lines[1]["block_reason"]
    assert secret_email not in audit_path.read_text(encoding="utf-8")
