"""OCR fallback for scanned PDFs (pages that are only pictures of text).

PyMuPDF turns each page into an image, and Tesseract (through pytesseract) reads
the text in that image. Tesseract is a separate program; if it is not installed the
app explains this instead of crashing. On Windows its location can be given with
the TESSERACT_CMD variable in the .env file.
"""

import io
import logging
import os
import shutil

import pymupdf as fitz  # PyMuPDF
from PIL import Image

from src.document_types import TextUnit

logger = logging.getLogger(__name__)

try:
    import pytesseract
except ImportError:  # the app still works for normal PDFs without it
    pytesseract = None


class OCRUnavailableError(Exception):
    """Raised when OCR is needed but Tesseract cannot be used."""


def find_tesseract() -> str | None:
    """Return the path of the Tesseract program, or None when it is not installed."""
    configured_path = os.getenv("TESSERACT_CMD")
    if configured_path and os.path.exists(configured_path):
        return configured_path
    return shutil.which("tesseract")


def is_ocr_available() -> bool:
    return pytesseract is not None and find_tesseract() is not None


def ocr_pdf_document(pdf: fitz.Document, dpi: int, language: str) -> list[TextUnit]:
    """Read every page of a scanned PDF with OCR and return one unit per text line."""
    if pytesseract is None:
        raise OCRUnavailableError("OCR needs the 'pytesseract' package (pip install pytesseract).")
    tesseract_path = find_tesseract()
    if tesseract_path is None:
        raise OCRUnavailableError("OCR needs the free Tesseract program, which is not installed. "
                                  "Install it (see README, section 'OCR') or upload a PDF with selectable text.")
    pytesseract.pytesseract.tesseract_cmd = tesseract_path

    units: list[TextUnit] = []
    for page_number, page in enumerate(pdf, start=1):
        page_image = render_page_image(page, dpi)
        try:
            page_text = pytesseract.image_to_string(page_image, lang=language)
        except pytesseract.TesseractError as error:
            raise OCRUnavailableError(f"Tesseract could not read page {page_number}: {error}") from error
        for line in page_text.splitlines():
            if line.strip():
                units.append(TextUnit(text=line, page=page_number, kind="ocr_line"))
        logger.info("OCR page %d: %d characters", page_number, len(page_text))
    return units


def render_page_image(page: fitz.Page, dpi: int) -> Image.Image:
    """Convert one PDF page into a PIL image for OCR."""
    pixmap = page.get_pixmap(dpi=dpi)
    return Image.open(io.BytesIO(pixmap.tobytes("png")))
