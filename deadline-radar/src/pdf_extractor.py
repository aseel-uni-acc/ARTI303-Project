"""LOAD + VALIDATE stage: read uploaded PDF and DOCX files safely (Member B).

The functions here never crash the app on a bad file. Every problem becomes a
DocumentError with a message a student can understand, for example
"This PDF is password protected".
"""

import logging
from pathlib import Path
from typing import Any

import pymupdf as fitz  # PyMuPDF

from src.document_types import DocumentError, ExtractedDocument, TextUnit
from src.docx_extractor import extract_docx
from src.ocr_processor import OCRUnavailableError, ocr_pdf_document
from src.utils import file_fingerprint

logger = logging.getLogger(__name__)

PDF_SIGNATURE = b"%PDF"
DOCX_SIGNATURE = b"PK"          # .docx files are ZIP archives
BYTES_PER_MEGABYTE = 1024 * 1024
TEXT_BLOCK_TYPE = 0              # PyMuPDF block type for text (1 = image)


def validate_upload(file_name: str, file_bytes: bytes, config: dict[str, Any]) -> str:
    """Check type, size and content of an uploaded file. Returns the file type ("pdf"/"docx")."""
    upload_settings = config["upload"]
    extension = Path(file_name).suffix.lower().lstrip(".")

    if extension not in upload_settings["allowed_extensions"]:
        allowed = ", ".join(ext.upper() for ext in upload_settings["allowed_extensions"])
        raise DocumentError(f"'{file_name}' is a .{extension or 'unknown'} file. Please upload {allowed} files only.")
    if not file_bytes:
        raise DocumentError(f"'{file_name}' is empty (0 bytes).")

    size_mb = len(file_bytes) / BYTES_PER_MEGABYTE
    if size_mb > upload_settings["max_file_size_mb"]:
        raise DocumentError(f"'{file_name}' is {size_mb:.1f} MB. The limit is "
                            f"{upload_settings['max_file_size_mb']} MB per file.")

    expected_signature = PDF_SIGNATURE if extension == "pdf" else DOCX_SIGNATURE
    if not file_bytes[:1024].lstrip().startswith(expected_signature):
        raise DocumentError(f"'{file_name}' does not look like a real .{extension} file "
                            "(the content does not match the extension). It may be renamed or damaged.")
    return extension


def load_document(file_name: str, file_bytes: bytes, config: dict[str, Any]) -> ExtractedDocument:
    """Validate a file and extract its text units. Raises DocumentError on any problem."""
    file_type = validate_upload(file_name, file_bytes, config)
    if file_type == "pdf":
        document = extract_pdf(file_name, file_bytes, config)
    else:
        document = extract_docx(file_name, file_bytes)

    min_characters = config["upload"]["min_text_characters"]
    if document.character_count < min_characters:
        raise DocumentError(f"'{file_name}' contains almost no text ({document.character_count} characters). "
                            "It may be empty or not a course outline.")
    logger.info("Loaded %s: %d pages, %d text units, method=%s",
                file_name, document.page_count, len(document.units), document.method)
    return document


def extract_pdf(file_name: str, file_bytes: bytes, config: dict[str, Any]) -> ExtractedDocument:
    """Extract paragraphs and table rows from a PDF, with an OCR fallback for scanned files."""
    corrupted_message = f"'{file_name}' could not be read. The PDF file seems to be damaged or incomplete."
    fitz.TOOLS.mupdf_display_errors(False)      # report problems through our own messages instead
    fitz.TOOLS.reset_mupdf_warnings()
    try:
        pdf = fitz.open(stream=file_bytes, filetype="pdf")
    except (fitz.FileDataError, RuntimeError, ValueError) as error:
        logger.warning("Corrupted PDF %s: %s", file_name, error)
        raise DocumentError(corrupted_message) from error

    try:
        if pdf.needs_pass:
            raise DocumentError(f"'{file_name}' is password protected. Please upload an unlocked copy.")
        repair_problems = fitz.TOOLS.mupdf_warnings()
        if pdf.page_count == 0:
            raise DocumentError(corrupted_message if repair_problems else f"'{file_name}' has no pages.")
        if "error" in repair_problems.lower() and not pdf[0].get_text().strip():
            logger.warning("Damaged PDF %s: %s", file_name, repair_problems[:200])
            raise DocumentError(corrupted_message)

        units: list[TextUnit] = []
        pages_with_images = 0
        for page_number, page in enumerate(pdf, start=1):
            units.extend(_read_page(page, page_number))
            if page.get_images():
                pages_with_images += 1

        document = ExtractedDocument(
            file_name=file_name,
            file_hash=file_fingerprint(file_bytes),
            file_type="pdf",
            page_count=pdf.page_count,
            method="text layer",
            units=units,
        )

        characters_per_page = document.character_count / pdf.page_count
        looks_scanned = characters_per_page < config["upload"]["scanned_chars_per_page"] and pages_with_images > 0
        if looks_scanned:
            document = _run_ocr_fallback(pdf, document, config)
        return document
    finally:
        pdf.close()


def _read_page(page: fitz.Page, page_number: int) -> list[TextUnit]:
    """Read one page: tables become table rows, all other text becomes paragraphs."""
    # Every unit is stored with its (top, left) position so the page can be read
    # in natural order: headings, then the table under them, then the next paragraph.
    positioned_units: list[tuple[float, float, TextUnit]] = []
    table_areas: list[fitz.Rect] = []

    try:
        tables = page.find_tables().tables
    except Exception as error:  # table detection is a best-effort helper
        logger.debug("Table detection failed on page %d: %s", page_number, error)
        tables = []

    for table in tables:
        rows = table.extract()
        if not rows:
            continue
        table_areas.append(fitz.Rect(table.bbox))
        header = _join_cells(rows[0])
        row_boxes = [row.bbox for row in table.rows]
        for row, row_box in zip(rows, row_boxes):
            row_text = _join_cells(row)
            if row_text:
                unit = TextUnit(text=row_text, page=page_number, kind="table_row", header=header)
                positioned_units.append((row_box[1], row_box[0], unit))

    for x0, y0, x1, y1, text, _block_no, block_type in page.get_text("blocks", sort=True):
        if block_type != TEXT_BLOCK_TYPE or not text.strip():
            continue
        block_centre = fitz.Point((x0 + x1) / 2, (y0 + y1) / 2)
        if any(block_centre in area for area in table_areas):
            continue  # already read as part of a table
        positioned_units.append((y0, x0, TextUnit(text=text, page=page_number, kind="paragraph")))

    positioned_units.sort(key=lambda item: (round(item[0], 1), item[1]))
    return [unit for _top, _left, unit in positioned_units]


def _join_cells(cells: list[str | None]) -> str:
    """Join table cells with ' | ' and drop empty cells."""
    clean_cells = [" ".join(str(cell).split()) for cell in cells if cell and str(cell).strip()]
    return " | ".join(clean_cells)


def _run_ocr_fallback(pdf: fitz.Document, document: ExtractedDocument,
                      config: dict[str, Any]) -> ExtractedDocument:
    """Use OCR for scanned PDFs, or explain clearly why the file cannot be read."""
    if not config["ocr"]["enabled"]:
        raise DocumentError(f"'{document.file_name}' looks like a scanned document (no selectable text) "
                            "and OCR is turned off in the settings.")
    try:
        ocr_units = ocr_pdf_document(pdf, dpi=config["ocr"]["dpi"], language=config["ocr"]["language"])
    except OCRUnavailableError as error:
        raise DocumentError(f"'{document.file_name}' looks like a scanned document (no selectable text). "
                            f"{error}") from error

    document.units = ocr_units
    document.method = "OCR"
    document.warnings.append("This file was scanned, so its text was read with OCR. "
                             "OCR can misread dates and numbers; please review the results carefully.")
    return document
