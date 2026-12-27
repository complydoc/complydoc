"""Safe copies of Office files: masked text, and the metadata taken out.

An Office file is a zip of XML parts. The text lives in runs, cells and shape
text, and each of those is masked on its own. The metadata is a separate part
that no reader of the document sees, which is why a copy that masks the body and
keeps `docProps` has not done the job: the author, the company and the title
travel with the file.
"""

from __future__ import annotations

import posixpath
import zipfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from complydoc.cleaning import CleanResult
from complydoc.cleaning.formats import _mask
from complydoc.config.schema import Config

__all__ = ["clean_office_file"]

_SPLIT_NOTE = (
    "Each run, cell and shape was masked on its own, so an identifier split "
    "across two of them was not seen as one value."
)
_CORE_PROPERTIES = (
    "creator",
    "description",
    "contentStatus",
    "author",
    "category",
    "comments",
    "content_status",
    "identifier",
    "keywords",
    "language",
    "last_modified_by",
    "subject",
    "title",
    "version",
)


def clean_office_file(
    source: Path, target: Path, format_name: str, settings: Config
) -> CleanResult:
    result = CleanResult(source=source, format=format_name)
    result.notes.append(_SPLIT_NOTE)
    try:
        if format_name == "docx":
            _clean_docx(source, target, settings, result)
        elif format_name == "xlsx":
            _clean_xlsx(source, target, settings, result)
        else:
            _clean_pptx(source, target, settings, result)
    except Exception as exc:
        result.output = None
        result.skipped = f"the file could not be rewritten ({type(exc).__name__}: {exc})"
        target.unlink(missing_ok=True)
    return result


def _clear_core_properties(properties: object, removed: list[str]) -> None:
    """Blank every core property that carries a value."""
    for name in _CORE_PROPERTIES:
        try:
            value = getattr(properties, name)
        except (AttributeError, ValueError):
            continue
        if value in (None, ""):
            continue
        try:
            setattr(properties, name, "")
        except (AttributeError, ValueError, TypeError):
            continue
        removed.append(f"docProps {name}")


def _clean_docx(source: Path, target: Path, settings: Config, result: CleanResult) -> None:
    import docx
    from docx.oxml.ns import qn
    from docx.text.run import Run

    document = docx.Document(str(source))

    def mask_paragraphs(paragraphs: Iterable[Any], area: str = "paragraph") -> None:
        for index, paragraph in enumerate(paragraphs, start=1):
            # Hyperlink runs are not in paragraph.runs.
            for element in paragraph._p.iter(qn("w:r")):
                run = Run(element, paragraph)
                place = f"{area} {index}"
                masked, count = _mask(run.text, settings, result, place, lines=False)
                if count:
                    run.text = masked

    mask_paragraphs(document.paragraphs)
    for number, table in enumerate(document.tables, start=1):
        for row in table.rows:
            for cell in row.cells:
                mask_paragraphs(cell.paragraphs, f"table {number}")
    for section in document.sections:
        for name, area in (("header", section.header), ("footer", section.footer)):
            mask_paragraphs(area.paragraphs, name)

    _clear_core_properties(document.core_properties, result.metadata_removed)

    _strip_word_metadata(document.part.package, result)
    document.save(str(target))
    result.output = target


def _strip_word_metadata(package: Any, result: CleanResult) -> None:
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml.ns import qn

    for rid, rel in list(package.rels.items()):
        if rel.reltype in (RT.THUMBNAIL, RT.EXTENDED_PROPERTIES):
            del package.rels[rid]
            result.metadata_removed.append(f"docProps {posixpath.basename(rel.target_ref)}")

    links = 0
    key = qn("r:id")
    for part in package.parts:
        external = {
            rid for rid, rel in part.rels.items() if rel.reltype == RT.HYPERLINK and rel.is_external
        }
        if not external:
            continue
        if hasattr(part, "element"):
            for element in part.element.iter():
                if element.get(key) in external:
                    element.attrib.pop(key)
        for rid in external:
            del part.rels[rid]
        links += len(external)
    if links:
        result.notes.append(f"Removed {links} external hyperlink target(s).")


def _clean_xlsx(source: Path, target: Path, settings: Config, result: CleanResult) -> None:
    import openpyxl

    workbook = openpyxl.load_workbook(str(source))
    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if not isinstance(cell.value, str):
                    continue
                place = f"{sheet.title}!{cell.coordinate}"
                masked, count = _mask(cell.value, settings, result, place, lines=False)
                if count:
                    cell.value = masked

    _clear_core_properties(workbook.properties, result.metadata_removed)
    workbook.save(str(target))
    result.output = target


_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_CORE_PART = "docProps/core.xml"
_APP_PART = "docProps/app.xml"


def _clean_pptx(source: Path, target: Path, settings: Config, result: CleanResult) -> None:
    """Rewrite the text nodes of every slide part, and drop the metadata parts.

    The presentation loader reads the XML directly rather than through
    python-pptx, which complydoc does not depend on at runtime, so the copy is
    written the same way.
    """
    from lxml import etree

    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    dropped: list[str] = []

    with zipfile.ZipFile(source) as archive:
        items = archive.infolist()
        contents: dict[str, bytes] = {item.filename: archive.read(item.filename) for item in items}

    for name, data in contents.items():
        folder = posixpath.dirname(name)
        if not (folder.startswith("ppt/slides") or folder.startswith("ppt/notesSlides")):
            continue
        if not name.endswith(".xml"):
            continue
        root = etree.fromstring(data, parser)
        changed = False
        for node in root.iter(f"{_A}t"):
            if not node.text:
                continue
            place = posixpath.basename(name).removesuffix(".xml")
            masked, count = _mask(node.text, settings, result, place, lines=False)
            if count:
                node.text = masked
                changed = True
        if changed:
            contents[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8")

    for name in list(contents):
        if name in (_CORE_PART, _APP_PART) or "thumbnail" in posixpath.basename(name).lower():
            del contents[name]
            dropped.append(f"docProps {posixpath.basename(name)}")

    rels_part = "_rels/.rels"
    if dropped and rels_part in contents:
        root = etree.fromstring(contents[rels_part], parser)
        for relationship in list(root):
            target_ref = relationship.get("Target", "").lstrip("/")
            if target_ref and target_ref not in contents:
                root.remove(relationship)
        contents[rels_part] = etree.tostring(root, xml_declaration=True, encoding="UTF-8")

    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as out:
        for item in items:
            if item.filename in contents:
                out.writestr(item, contents[item.filename])
    result.metadata_removed.extend(dropped)
    result.output = target
