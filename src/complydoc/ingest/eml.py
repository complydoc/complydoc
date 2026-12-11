"""Email loader for `.eml` files.

The page text is the From, To, Cc, Date and Subject headers, then the body: the
plain text part when there is one, otherwise the HTML part as text. Supported
attachments (PDF, Office, HTML, text, nested `.eml`) are unpacked into a
temporary directory and read recursively up to `_MAX_ATTACHMENT_DEPTH`, with
their pages appended to the document. Unsupported or oversized attachments are
reported in `load_warnings`. Outlook `.msg` files are not supported.
"""

from __future__ import annotations

import tempfile
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path
from typing import cast

from complydoc.ingest.base import (
    Document,
    DocumentFormat,
    IngestOptions,
    LoaderError,
    Page,
    sha256_of,
)
from complydoc.ingest.html import html_tables, html_text, parse_html
from complydoc.ingest.registry import loader_for, register
from complydoc.utils.text import count

__all__ = ["html_body", "message_text", "read_message"]

_HEADERS = ("From", "To", "Cc", "Date", "Subject")
_ENVELOPE = ("Message-ID", "Received", "MIME-Version")
_MAX_ATTACHMENT_BYTES = 50 * 1024 * 1024
_MAX_ATTACHMENT_DEPTH = 3


def read_message(path: Path) -> EmailMessage:
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise LoaderError(f"the file could not be read ({exc})") from exc
    message = BytesParser(policy=policy.default).parsebytes(data)
    if not any(message.get(name) for name in (*_HEADERS, *_ENVELOPE)):
        raise LoaderError("the file has no email headers")
    return message


def _content(part: EmailMessage) -> str:
    try:
        content = part.get_content()
    except (LookupError, ValueError, AssertionError):
        payload = part.get_payload(decode=True)
        return payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) else ""
    return content if isinstance(content, str) else ""


def html_body(message: EmailMessage) -> str | None:
    """The HTML part of the body, if there is one."""
    part = message.get_body(preferencelist=("html",))
    return _content(cast(EmailMessage, part)) if part is not None else None


def message_text(message: EmailMessage) -> tuple[str, bool]:
    """The headers and body as text, and whether the body came from HTML."""
    lines = [f"{name}: {message[name]}" for name in _HEADERS if message.get(name)]
    part = message.get_body(preferencelist=("plain", "html"))
    body, from_html = "", False
    if part is not None:
        body = _content(cast(EmailMessage, part))
        if part.get_content_type() == "text/html" and body.strip():
            body, from_html = html_text(parse_html(body)), True
    heading = "\n".join(lines)
    return (f"{heading}\n\n{body.strip()}" if body.strip() else heading), from_html


def _attachment_bytes(part: EmailMessage) -> bytes | None:
    if part.get_content_type() == "message/rfc822":
        raw_payload = part.get_payload()
        if isinstance(raw_payload, list) and raw_payload:
            first = raw_payload[0]
            if isinstance(first, EmailMessage):
                return first.as_bytes()
        if isinstance(raw_payload, EmailMessage):
            return raw_payload.as_bytes()
    payload = part.get_payload(decode=True)
    if isinstance(payload, bytes):
        return payload
    try:
        content = part.get_content()
    except Exception:
        return None
    if isinstance(content, bytes):
        return content
    if isinstance(content, str):
        return content.encode("utf-8")
    if isinstance(content, EmailMessage):
        return content.as_bytes()
    return None


def _safe_filename(part: EmailMessage, index: int) -> str:
    raw = part.get_filename()
    if raw:
        name = Path(raw).name.strip()
        if name and name not in {".", ".."}:
            return name
    subtype = part.get_content_subtype() or "bin"
    ext = {"plain": ".txt", "html": ".html", "rfc822": ".eml", "pdf": ".pdf"}.get(
        subtype.lower(), f".{subtype.lower()}"
    )
    return f"attachment_{index}{ext}"


class EmlLoader:
    extensions: tuple[str, ...] = (".eml",)
    format: DocumentFormat = DocumentFormat.EMAIL

    def load(self, path: Path, options: IngestOptions, *, _depth: int = 0) -> Document:
        message = read_message(path)
        document = Document(
            path=path, sha256=sha256_of(path), format=self.format, page_count_known=False
        )
        text, from_html = message_text(message)
        page = Page(number=1, width_pt=0.0, height_pt=0.0, text=text)
        page.text_source = "native" if text.strip() else "none"
        if from_html:
            markup = html_body(message)
            page.tables = html_tables(parse_html(markup)) if markup else []
        page.notes.append("An email has no pagination, so it is one logical page.")
        document.pages.append(page)

        attachments = list(message.iter_attachments())
        unread_types: set[str] = set()
        unread_count = 0

        if attachments:
            with tempfile.TemporaryDirectory(prefix="complydoc-eml-") as tmp:
                tmp_dir = Path(tmp)
                for idx, part in enumerate(attachments, start=1):
                    att_name = _safe_filename(part, idx)
                    att_path = tmp_dir / f"{idx}_{att_name}"
                    loader = loader_for(att_path)
                    if loader is None or (
                        isinstance(loader, EmlLoader) and _depth >= _MAX_ATTACHMENT_DEPTH
                    ):
                        unread_count += 1
                        unread_types.add(part.get_content_type())
                        continue
                    raw = _attachment_bytes(part)
                    if raw is None or len(raw) > _MAX_ATTACHMENT_BYTES:
                        unread_count += 1
                        unread_types.add(part.get_content_type())
                        continue
                    att_path.write_bytes(raw)
                    try:
                        if isinstance(loader, EmlLoader):
                            sub_doc = loader.load(att_path, options, _depth=_depth + 1)
                        else:
                            sub_doc = loader.load(att_path, options)
                    except Exception as exc:
                        unread_count += 1
                        unread_types.add(part.get_content_type())
                        document.load_warnings.append(
                            f"Attachment {att_name!r} could not be read ({exc})."
                        )
                        continue
                    for sub_page in sub_doc.pages:
                        orig_num = sub_page.number
                        sub_page.number = len(document.pages) + 1
                        sub_page.notes.insert(
                            0, f"Attachment: {att_name} (original page {orig_num})"
                        )
                        document.pages.append(sub_page)
                    for warning in sub_doc.load_warnings:
                        document.load_warnings.append(f"Attachment {att_name!r}: {warning}")

        if unread_count:
            types = ", ".join(sorted(unread_types))
            verb = "was" if unread_count == 1 else "were"
            document.load_warnings.append(
                f"{count(unread_count, 'attachment')} ({types}) {verb} not read. Save "
                f"attachments and audit them separately."
            )
        if message.defects:
            document.load_warnings.append(
                f"The message has {count(len(message.defects), 'formatting defect')}, so "
                f"parts of it may be read incorrectly."
            )
        return document


register(EmlLoader())
