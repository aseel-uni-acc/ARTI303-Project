"""Build the training data from the labelled outlines and train the classifiers (Members A + C).

How line labels are created from the hand labels:
  * Every labelled assessment has one or more "evidence" snippets copied from the outline.
  * A text unit (sentence / table row) that contains an evidence snippet is a positive
    example for the detector ("describes an assessment"); every other unit is negative.
  * For the type classifier, the part of that unit that names the assessment is one
    example, labelled with the assessment type.

Only documents in the "train" split are used, so the test documents stay unseen.
"""

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from src.ai_extractor import split_into_parts
from src.ai_model import AssessmentModel, preprocess_text
from src.document_types import TextUnit
from src.pdf_extractor import load_document
from src.text_cleaner import clean_document_units
from src.utils import PROJECT_ROOT, load_config, resolve_path

logger = logging.getLogger(__name__)

DOCUMENTS_FILE = PROJECT_ROOT / "data" / "evaluation" / "documents.csv"
GROUND_TRUTH_FILES = [
    PROJECT_ROOT / "data" / "evaluation" / "ground_truth_ocw.csv",
    PROJECT_ROOT / "data" / "evaluation" / "ground_truth_synthetic.csv",
    PROJECT_ROOT / "data" / "training" / "ground_truth_generated.csv",
]
EVIDENCE_SEPARATOR = " || "


def load_documents_index() -> pd.DataFrame:
    return pd.read_csv(DOCUMENTS_FILE)


def load_ground_truth() -> pd.DataFrame:
    frames = [pd.read_csv(path, dtype={"weight": str, "week": "Int64"}, keep_default_na=True)
              for path in GROUND_TRUTH_FILES if path.exists()]
    ground_truth = pd.concat(frames, ignore_index=True)
    for column in ("aliases", "evidence", "date", "end_date", "notes"):
        ground_truth[column] = ground_truth[column].fillna("")
    return ground_truth


@lru_cache(maxsize=256)
def read_clean_units(file_path: str) -> tuple[TextUnit, ...]:
    """Load and clean one labelled document (cached, because training and evaluation both need it)."""
    config = load_config()
    path = resolve_path(file_path)
    document = load_document(path.name, path.read_bytes(), config)
    units, _report = clean_document_units(document.units, document.page_count)
    return tuple(units)


def normalise_for_matching(text: str) -> str:
    text = text.lower()
    text = re.sub(r"\s*\|\s*", " | ", text)
    text = re.sub(r"\s+([;,:])", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def _names_for(row: pd.Series) -> list[str]:
    names = [row["item"]] + [alias for alias in str(row["aliases"]).split(";") if alias.strip()]
    return [normalise_for_matching(name) for name in names]


def label_document(units: tuple[TextUnit, ...], labels: pd.DataFrame) -> tuple[list[int], list[tuple[str, str]], int]:
    """Return detector labels for each unit, type examples, and the number of evidence snippets not found."""
    unit_texts = [normalise_for_matching(unit.text) for unit in units]
    unit_labels = [0] * len(units)
    type_examples: list[tuple[str, str]] = []
    missing = 0

    for _, row in labels.iterrows():
        evidences = [normalise_for_matching(e) for e in str(row["evidence"]).split(EVIDENCE_SEPARATOR) if e.strip()]
        names = _names_for(row)
        for evidence in evidences:
            matches = [index for index, text in enumerate(unit_texts) if evidence in text]
            if not matches:
                missing += 1
                continue
            for index in matches[:1]:           # the first occurrence is the labelled one
                unit_labels[index] = 1
                unit = units[index]
                parts = split_into_parts(unit.text)
                part = next((p for p in parts if any(name in normalise_for_matching(p) for name in names)),
                            unit.text)
                type_examples.append((preprocess_text(part, unit.section, unit.kind), row["type"]))
    return unit_labels, type_examples, missing


def build_training_data(doc_ids: list[str]) -> dict[str, Any]:
    """Detector texts/labels and type texts/labels for the given documents."""
    index = load_documents_index().set_index("doc_id")
    ground_truth = load_ground_truth()
    detector_texts, detector_labels, type_texts, type_labels = [], [], [], []
    missing_total = 0
    for doc_id in doc_ids:
        units = read_clean_units(index.loc[doc_id, "file_path"])
        unit_labels, type_examples, missing = label_document(units, ground_truth[ground_truth["doc_id"] == doc_id])
        missing_total += missing
        detector_texts += [preprocess_text(unit.text, unit.section, unit.kind) for unit in units]
        detector_labels += unit_labels
        type_texts += [text for text, _ in type_examples]
        type_labels += [label for _, label in type_examples]
    return {"detector_texts": detector_texts, "detector_labels": detector_labels,
            "type_texts": type_texts, "type_labels": type_labels, "missing_evidence": missing_total}


def training_document_ids() -> list[str]:
    index = load_documents_index()
    return index.loc[index["split"] == "train", "doc_id"].tolist()


def train_and_save_model(config: dict[str, Any]) -> tuple[AssessmentModel, dict[str, Any]]:
    """Train on the training split and save the model to the path in the config."""
    doc_ids = training_document_ids()
    data = build_training_data(doc_ids)
    model = AssessmentModel.train(
        data["detector_texts"], data["detector_labels"], data["type_texts"], data["type_labels"],
        random_seed=config["extraction"]["random_seed"],
        extra_metadata={"training_documents": len(doc_ids),
                        "evidence_snippets_not_found": data["missing_evidence"]},
    )
    model.save(resolve_path(config["extraction"]["model_path"]))
    summary = {"documents": len(doc_ids), "lines": len(data["detector_texts"]),
               "positive_lines": sum(data["detector_labels"]), "type_examples": len(data["type_texts"]),
               "missing_evidence": data["missing_evidence"]}
    return model, summary


def model_file(config: dict[str, Any]) -> Path:
    return resolve_path(config["extraction"]["model_path"])
