"""LOAD stage for Word documents (.docx): paragraphs and table rows in reading order."""

import io
import logging
import zipfile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph

from src.document_types import DocumentError, ExtractedDocument, TextUnit
from src.utils import file_fingerprint

logger = logging.getLogger(__name__)

WORD_PAGE_NUMBER = 1  # Word files have no fixed pages, so every unit is reported on page 1


def extract_docx(file_name: str, file_bytes: bytes) -> ExtractedDocument:
    """Read a .docx file. Paragraphs and table rows keep the order they have in the document."""
    try:
        word_document = Document(io.BytesIO(file_bytes))
    except (PackageNotFoundError, zipfile.BadZipFile, KeyError, ValueError) as error:
        logger.warning("Corrupted DOCX %s: %s", file_name, error)
        raise DocumentError(f"'{file_name}' could not be opened. The Word file seems to be corrupted.") from error

    units: list[TextUnit] = []
    for element in word_document.element.body.iterchildren():
        tag = element.tag.split("}")[-1]          # "p" = paragraph, "tbl" = table
        if tag == "p":
            text = Paragraph(element, word_document).text
            if text.strip():
                units.append(TextUnit(text=text, page=WORD_PAGE_NUMBER, kind="paragraph"))
        elif tag == "tbl":
            units.extend(_read_table(Table(element, word_document)))

    return ExtractedDocument(
        file_name=file_name,
        file_hash=file_fingerprint(file_bytes),
        file_type="docx",
        page_count=1,
        method="Word document",
        units=units,
    )


def _read_table(table: Table) -> list[TextUnit]:
    rows_text = []
    for row in table.rows:
        cells = []
        for cell in row.cells:
            cell_text = " ".join(cell.text.split())
            # Merged cells repeat the same text, so skip exact repeats next to each other.
            if cell_text and (not cells or cells[-1] != cell_text):
                cells.append(cell_text)
        if cells:
            rows_text.append(" | ".join(cells))
    if not rows_text:
        return []
    header = rows_text[0]
    return [TextUnit(text=row_text, page=WORD_PAGE_NUMBER, kind="table_row", header=header)
            for row_text in rows_text]
