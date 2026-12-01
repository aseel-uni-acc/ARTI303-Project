"""The complete processing workflow for one or many uploaded course outlines (Member E).

    LOAD -> VALIDATE -> CLEAN -> AI EXTRACTION -> TRANSFORM (dates/weeks) -> DEDUPLICATE -> VALIDATE RECORDS

The Streamlit pages and the evaluation script both call these functions, so the
application and the reported accuracy always use exactly the same code.
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Callable

import pandas as pd

from src.ai_extractor import extract_assessments, finalise_review_flags
from src.ai_model import AssessmentModel
from src.data_validator import records_to_dataframe, validate_records
from src.date_processor import SemesterCalendar
from src.document_types import DocumentError, ExtractedDocument, TextUnit
from src.duplicate_detector import remove_duplicates
from src.pdf_extractor import load_document
from src.text_cleaner import clean_document_units
from src.utils import file_fingerprint, resolve_path

logger = logging.getLogger(__name__)


@dataclass
class DocumentResult:
    """Outcome of processing one uploaded file."""

    file_name: str
    course: str
    ok: bool
    message: str = ""
    document: ExtractedDocument | None = None
    clean_units: list[TextUnit] = field(default_factory=list)
    cleaning_report: dict[str, int] = field(default_factory=dict)
    records: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    duplicates_merged: int = 0

    @property
    def clean_text(self) -> str:
        return "\n".join(unit.text for unit in self.clean_units)


def load_model(config: dict[str, Any]) -> tuple[AssessmentModel | None, str]:
    """Load the trained classifiers. If loading fails, re-train them from the labelled data."""
    model_path = resolve_path(config["extraction"]["model_path"])
    try:
        return AssessmentModel.load(model_path), ""
    except (FileNotFoundError, ValueError) as error:
        logger.warning("Model could not be loaded: %s", error)
    try:
        from src.training import train_and_save_model  # imported here to keep start-up fast
        model, _summary = train_and_save_model(config)
        return model, "The saved model could not be loaded, so it was re-trained from the labelled data."
    except Exception as error:  # the app must still start and show sample data
        logger.error("Model training failed: %s", error)
        return None, f"The AI model is not available ({error}). Previously processed sample data can still be loaded."


def extract_from_units(units: list[TextUnit], course: str, source_file: str, model: AssessmentModel,
                       config: dict[str, Any]) -> tuple[list[dict[str, Any]], int, list[str]]:
    """AI extraction + deduplication + validation for already cleaned units."""
    settings = config["extraction"]
    semester = SemesterCalendar.from_config(config)
    candidates = extract_assessments(units, model, course, source_file, semester,
                                     detection_threshold=settings["detection_threshold"])
    unique, merges = remove_duplicates(candidates, settings["duplicate_name_similarity"])
    unique = finalise_review_flags(unique, settings["review_confidence_threshold"])
    valid, problems = validate_records(unique)
    return valid, merges, problems


def process_document(file_name: str, file_bytes: bytes, course: str, config: dict[str, Any],
                     model: AssessmentModel) -> DocumentResult:
    """Run the whole workflow for one file. Never raises for a bad file."""
    course = course.strip() or file_name
    try:
        document = load_document(file_name, file_bytes, config)                     # LOAD + VALIDATE
    except DocumentError as error:
        return DocumentResult(file_name=file_name, course=course, ok=False, message=str(error))

    clean_units, report = clean_document_units(document.units, document.page_count)  # CLEAN
    records, merges, problems = extract_from_units(clean_units, course, file_name, model, config)

    warnings = list(document.warnings) + problems
    if not records:
        warnings.append("No assessments were found. The file may not be a course outline, "
                        "or its assessment section uses a layout the AI does not recognise.")
    logger.info("Processed %s (%s): %d assessments", file_name, course, len(records))
    return DocumentResult(file_name=file_name, course=course, ok=True, message="Processed successfully",
                          document=document, clean_units=clean_units, cleaning_report=report.as_dict(),
                          records=records, warnings=warnings, duplicates_merged=merges)


def process_documents(files: list[tuple[str, bytes, str]], config: dict[str, Any], model: AssessmentModel,
                      progress: Callable[[int, int, str], None] | None = None) -> list[DocumentResult]:
    """Process several files together. Identical files (same content) are processed only once."""
    results: list[DocumentResult] = []
    seen_hashes: dict[str, str] = {}
    for position, (file_name, file_bytes, course) in enumerate(files, start=1):
        if progress:
            progress(position, len(files), file_name)
        fingerprint = file_fingerprint(file_bytes) if file_bytes else ""
        if fingerprint and fingerprint in seen_hashes:
            results.append(DocumentResult(file_name=file_name, course=course, ok=False,
                                          message=f"'{file_name}' is identical to '{seen_hashes[fingerprint]}' "
                                                  "and was skipped (duplicate upload)."))
            continue
        seen_hashes[fingerprint] = file_name
        results.append(process_document(file_name, file_bytes, course, config, model))
    return results


def combine_records(results: list[DocumentResult]) -> pd.DataFrame:
    """One table with the records of all successfully processed documents."""
    records = [record for result in results if result.ok for record in result.records]
    return records_to_dataframe(records)
