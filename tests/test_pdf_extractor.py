"""LOAD + VALIDATE: reading PDF/DOCX files and rejecting bad files with clear messages."""

import pymupdf as fitz
import pytest

from src import ocr_processor
from src.document_types import DocumentError, TextUnit
from src.pdf_extractor import load_document, validate_upload


def test_successful_pdf_extraction_reads_table_rows(sample_dir, config):
    path = sample_dir / "CS210_Data_Structures.pdf"
    document = load_document(path.name, path.read_bytes(), config)
    texts = [unit.text for unit in document.units]
    assert document.method == "text layer"
    assert document.page_count == 1
    assert any(unit.kind == "table_row" and unit.text.startswith("Quiz 1 | 5%") for unit in document.units)
    assert any("Late submissions" in text for text in texts)


def test_docx_extraction_keeps_table_header(sample_dir, config):
    path = sample_dir / "PHYS102_General_Physics_II.docx"
    document = load_document(path.name, path.read_bytes(), config)
    rows = [unit for unit in document.units if unit.kind == "table_row"]
    assert document.method == "Word document"
    assert rows[0].text == "Assessment | Week | Date | Weight"
    assert rows[1].header == "Assessment | Week | Date | Weight"


@pytest.mark.parametrize("file_name, content, message", [
    ("notes.txt", b"hello", "Please upload"),
    ("outline.pdf", b"", "empty"),
    ("outline.pdf", b"This is plain text, not a PDF", "does not look like a real .pdf"),
    ("outline.docx", b"%PDF-1.7 not a word file", "does not look like a real .docx"),
])
def test_invalid_uploads_are_rejected_with_clear_messages(config, file_name, content, message):
    with pytest.raises(DocumentError, match=message):
        validate_upload(file_name, content, config)


def test_file_size_limit(config):
    config["upload"]["max_file_size_mb"] = 0.001
    with pytest.raises(DocumentError, match="MB"):
        validate_upload("big.pdf", b"%PDF" + b"0" * 5000, config)


def test_empty_pdf_is_rejected(sample_dir, config):
    path = sample_dir / "invalid" / "empty_outline.pdf"
    with pytest.raises(DocumentError, match="almost no text"):
        load_document(path.name, path.read_bytes(), config)


def test_corrupted_pdf_is_rejected(sample_dir, config):
    path = sample_dir / "invalid" / "corrupted_outline.pdf"
    with pytest.raises(DocumentError, match="damaged|corrupted"):
        load_document(path.name, path.read_bytes(), config)


def test_password_protected_pdf_is_rejected(pdf_factory, config):
    document = fitz.open("pdf", pdf_factory(["Quiz 1 is worth 10% and is held in Week 3."] * 10))
    locked = document.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="secret")
    with pytest.raises(DocumentError, match="password"):
        load_document("locked.pdf", locked, config)


def test_scanned_pdf_without_tesseract_gives_clear_message(sample_dir, config, monkeypatch):
    monkeypatch.setattr(ocr_processor, "find_tesseract", lambda: None)
    path = sample_dir / "invalid" / "scanned_outline.pdf"
    with pytest.raises(DocumentError, match="scanned"):
        load_document(path.name, path.read_bytes(), config)


def test_scanned_pdf_uses_ocr_fallback(sample_dir, config, monkeypatch):
    """OCR is mocked: the test checks that the fallback is called and its text is used."""
    fake_lines = [TextUnit(text="Midterm Exam | 25% | October 14, 2026", page=1, kind="ocr_line"),
                  TextUnit(text="Final Exam | 25% | To be announced " + "x" * 200, page=1, kind="ocr_line")]
    monkeypatch.setattr("src.pdf_extractor.ocr_pdf_document", lambda pdf, dpi, language: fake_lines)
    path = sample_dir / "invalid" / "scanned_outline.pdf"
    document = load_document(path.name, path.read_bytes(), config)
    assert document.method == "OCR"
    assert document.units == fake_lines
    assert any("OCR" in warning for warning in document.warnings)


def test_scanned_pdf_with_ocr_disabled(sample_dir, config):
    config["ocr"]["enabled"] = False
    path = sample_dir / "invalid" / "scanned_outline.pdf"
    with pytest.raises(DocumentError, match="OCR is turned off"):
        load_document(path.name, path.read_bytes(), config)
