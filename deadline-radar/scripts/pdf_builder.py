"""Small helper that turns simple HTML into a PDF file with PyMuPDF.

It is used by the dataset scripts to create realistic course-outline PDFs
(real tables, headings and paragraphs) that the application can then read
back exactly like a document uploaded by a student.
"""

import io
from pathlib import Path

import pymupdf as fitz  # PyMuPDF

PAGE_MARGIN = 50  # points (1 point = 1/72 inch)
FOOTER_FONT_SIZE = 7

DEFAULT_CSS = """
body { font-family: sans-serif; font-size: 10pt; line-height: 1.35; color: #111111; }
h1 { font-size: 17pt; margin-bottom: 4pt; }
h2 { font-size: 13pt; margin-top: 12pt; margin-bottom: 4pt; }
h3 { font-size: 11pt; margin-top: 10pt; margin-bottom: 3pt; }
p { margin-top: 3pt; margin-bottom: 3pt; }
li { margin-bottom: 2pt; }
table { border-collapse: collapse; margin-top: 4pt; margin-bottom: 6pt; }
td, th { border: 1px solid #555555; padding: 3pt; vertical-align: top; }
th { background-color: #e6e6e6; font-weight: bold; }
.note { font-size: 8pt; color: #444444; }
"""


def html_to_pdf(html: str, output_path: Path, footer: str = "", css: str = DEFAULT_CSS) -> Path:
    """Render an HTML string to an A4 PDF and optionally stamp a footer on every page."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    page_rect = fitz.paper_rect("a4")
    content_rect = page_rect + (PAGE_MARGIN, PAGE_MARGIN, -PAGE_MARGIN, -PAGE_MARGIN)

    # The PDF is first written to memory, then the footer is added and saved once.
    story = fitz.Story(html=html, user_css=css)
    buffer = io.BytesIO()
    writer = fitz.DocumentWriter(buffer)
    more_content = True
    while more_content:
        device = writer.begin_page(page_rect)
        more_content, _ = story.place(content_rect)
        story.draw(device)
        writer.end_page()
    writer.close()

    document = fitz.open("pdf", buffer.getvalue())
    if footer:
        _stamp_footer(document, footer)
    document.save(str(output_path))
    document.close()
    return output_path


def _stamp_footer(document: fitz.Document, footer: str) -> None:
    """Write a small footer line at the bottom of each page."""
    for page_number, page in enumerate(document, start=1):
        text = f"{footer}    Page {page_number} of {document.page_count}"
        position = fitz.Point(PAGE_MARGIN, page.rect.height - 25)
        page.insert_text(position, text, fontsize=FOOTER_FONT_SIZE, color=(0.35, 0.35, 0.35))
