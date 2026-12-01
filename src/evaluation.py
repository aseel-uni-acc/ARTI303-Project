"""Evaluation of the extraction system against the hand-labelled ground truth (Member A).

Two levels are measured:

1. Line level (the classifiers on their own)
   * Detector: precision / recall / F1 for "this line describes an assessment".
   * Type classifier: accuracy on the labelled assessment parts.
   Both are compared with the keyword-rule baseline.

2. Record level (the whole pipeline, exactly as the app runs it)
   A predicted record matches a labelled one when the course document is the same,
   the names match (same rule as duplicate detection, allowing the label's aliases)
   and, if both have a week, the weeks are equal. Then:
   * precision = matched predictions / all predictions
   * recall    = matched labels / all labels
   * F1        = harmonic mean of precision and recall
   * type / date / week / weight accuracy are computed on the matched pairs, only for
     labels where that value is stated in the outline.
"""

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

from src.ai_model import AssessmentModel, baseline_detect, baseline_type
from src.duplicate_detector import names_match
from src.pipeline import extract_from_units
from src.training import (build_training_data, label_document, load_documents_index, load_ground_truth,
                          read_clean_units)

logger = logging.getLogger(__name__)

NAME_MATCH_THRESHOLD = 0.8
WEIGHT_TOLERANCE = 0.01


@dataclass
class RecordMatch:
    doc_id: str
    ground_truth: dict[str, Any] | None
    prediction: dict[str, Any] | None


def _allowed_weights(value: Any) -> list[float]:
    if value is None or (isinstance(value, float) and np.isnan(value)) or str(value).strip() in ("", "nan", "<NA>"):
        return []
    return [float(part) for part in str(value).split(";") if part.strip()]


def _label_names(label: dict[str, Any]) -> list[str]:
    return [label["item"]] + [alias for alias in str(label.get("aliases", "")).split(";") if alias.strip()]


def _week_value(value: Any) -> int | None:
    if value is None or pd.isna(value):
        return None
    return int(value)


def match_document(doc_id: str, labels: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> list[RecordMatch]:
    """Greedy one-to-one matching between labelled and predicted records of one document."""
    matches: list[RecordMatch] = []
    unused = list(range(len(predictions)))
    for label in labels:
        label_week = _week_value(label.get("week"))
        chosen = None
        for index in unused:
            prediction = predictions[index]
            if not any(names_match(name, prediction["item"], NAME_MATCH_THRESHOLD) for name in _label_names(label)):
                continue
            if label_week is not None and prediction.get("week") is not None and prediction["week"] != label_week:
                continue
            chosen = index
            break
        if chosen is None:
            matches.append(RecordMatch(doc_id, label, None))
        else:
            unused.remove(chosen)
            matches.append(RecordMatch(doc_id, label, predictions[chosen]))
    matches.extend(RecordMatch(doc_id, None, predictions[index]) for index in unused)
    return matches


def predict_documents(doc_ids: list[str], model: AssessmentModel, config: dict[str, Any]) -> dict[str, list[dict]]:
    """Run the full pipeline (as in the app) on each labelled document."""
    index = load_documents_index().set_index("doc_id")
    predictions = {}
    for doc_id in doc_ids:
        units = list(read_clean_units(index.loc[doc_id, "file_path"]))
        records, _merges, _problems = extract_from_units(units, index.loc[doc_id, "course"], doc_id, model, config)
        predictions[doc_id] = records
    return predictions


def record_level_metrics(matches: list[RecordMatch]) -> dict[str, Any]:
    matched = [m for m in matches if m.ground_truth is not None and m.prediction is not None]
    predicted = [m for m in matches if m.prediction is not None]
    labelled = [m for m in matches if m.ground_truth is not None]
    precision = len(matched) / len(predicted) if predicted else 0.0
    recall = len(matched) / len(labelled) if labelled else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    type_correct = [m.prediction["type"] == m.ground_truth["type"] for m in matched]

    date_pairs = [m for m in matched if m.ground_truth.get("date")]
    date_correct = [str(m.prediction.get("date") or "") == m.ground_truth["date"] for m in date_pairs]
    week_pairs = [m for m in matched if _week_value(m.ground_truth.get("week")) is not None]
    week_correct = [m.prediction.get("week") == _week_value(m.ground_truth["week"]) for m in week_pairs]
    weight_pairs = [m for m in matched if _allowed_weights(m.ground_truth.get("weight"))]
    weight_correct = [m.prediction.get("weight") is not None and any(
        abs(m.prediction["weight"] - allowed) < WEIGHT_TOLERANCE for allowed in _allowed_weights(m.ground_truth["weight"]))
        for m in weight_pairs]
    # Values the system produced although the outline does not state them for that item.
    unsupported_dates = sum(1 for m in matched if not m.ground_truth.get("date") and m.prediction.get("date"))
    unsupported_weights = sum(1 for m in matched
                              if not _allowed_weights(m.ground_truth.get("weight")) and m.prediction.get("weight"))

    def rate(values: list[bool]) -> float | None:
        return round(float(np.mean(values)), 3) if values else None

    return {
        "labelled_records": len(labelled), "predicted_records": len(predicted), "matched_records": len(matched),
        "precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3),
        "type_accuracy": rate(type_correct), "date_accuracy": rate(date_correct), "date_cases": len(date_pairs),
        "week_accuracy": rate(week_correct), "week_cases": len(week_pairs),
        "weight_accuracy": rate(weight_correct), "weight_cases": len(weight_pairs),
        "unsupported_dates": unsupported_dates, "unsupported_weights": unsupported_weights,
    }


def line_level_metrics(doc_ids: list[str], model: AssessmentModel, threshold: float) -> dict[str, Any]:
    """Detector and type classifier on unseen lines, compared with the keyword baseline."""
    data = build_training_data(doc_ids)          # same labelling procedure, applied to test documents
    labels = np.array(data["detector_labels"])
    probabilities = model.detection_probabilities(data["detector_texts"])
    model_predictions = (probabilities >= threshold).astype(int)

    index = load_documents_index().set_index("doc_id")
    raw_texts = [unit.text for doc_id in doc_ids for unit in read_clean_units(index.loc[doc_id, "file_path"])]
    baseline_predictions = np.array([int(baseline_detect(text)) for text in raw_texts])

    def scores(predicted: np.ndarray) -> dict[str, float]:
        precision, recall, f1, _ = precision_recall_fscore_support(labels, predicted, average="binary",
                                                                   zero_division=0)
        return {"precision": round(float(precision), 3), "recall": round(float(recall), 3), "f1": round(float(f1), 3)}

    type_predictions = [predicted for predicted, _ in model.predict_types(data["type_texts"])]
    baseline_types = [baseline_type(text) for text in data["type_texts"]]
    class_names = sorted(set(data["type_labels"]) | set(type_predictions))
    return {
        "test_lines": int(len(labels)), "positive_lines": int(labels.sum()),
        "detector_model": scores(model_predictions), "detector_baseline": scores(baseline_predictions),
        "type_examples": len(data["type_labels"]),
        "type_accuracy_model": round(float(accuracy_score(data["type_labels"], type_predictions)), 3),
        "type_accuracy_baseline": round(float(accuracy_score(data["type_labels"], baseline_types)), 3),
        "type_classes": class_names,
        "type_confusion_matrix": confusion_matrix(data["type_labels"], type_predictions, labels=class_names).tolist(),
    }


def evaluate(model: AssessmentModel, config: dict[str, Any]) -> dict[str, Any]:
    """Full evaluation on the test split, reported per data source."""
    index = load_documents_index()
    ground_truth = load_ground_truth()
    test_index = index[index["split"] == "test"]
    results: dict[str, Any] = {"test_documents": test_index["doc_id"].tolist()}
    all_matches: list[RecordMatch] = []

    for source_type, group in test_index.groupby("source_type"):
        doc_ids = group["doc_id"].tolist()
        predictions = predict_documents(doc_ids, model, config)
        matches = []
        for doc_id in doc_ids:
            labels = ground_truth[ground_truth["doc_id"] == doc_id].to_dict("records")
            matches += match_document(doc_id, labels, predictions[doc_id])
        all_matches += matches
        results[source_type] = {
            "documents": len(doc_ids),
            "records": record_level_metrics(matches),
            "lines": line_level_metrics(doc_ids, model, config["extraction"]["detection_threshold"]),
        }
    results["all_test_documents"] = {"records": record_level_metrics(all_matches)}
    results["_matches"] = all_matches
    return results


def matches_to_frame(matches: list[RecordMatch]) -> pd.DataFrame:
    """One row per labelled or predicted record, with the outcome, for error analysis."""
    rows = []
    for match in matches:
        label, prediction = match.ground_truth or {}, match.prediction or {}
        if label and prediction:
            outcome = "matched"
        elif label:
            outcome = "missed (false negative)"
        else:
            outcome = "extra (false positive)"
        rows.append({
            "doc_id": match.doc_id, "outcome": outcome,
            "label_item": label.get("item", ""), "predicted_item": prediction.get("item", ""),
            "label_type": label.get("type", ""), "predicted_type": prediction.get("type", ""),
            "label_date": label.get("date", ""), "predicted_date": str(prediction.get("date") or ""),
            "label_week": "" if _week_value(label.get("week")) is None else _week_value(label.get("week")),
            "predicted_week": prediction.get("week") if prediction.get("week") is not None else "",
            "label_weight": label.get("weight", "") if label else "",
            "predicted_weight": prediction.get("weight") if prediction.get("weight") is not None else "",
            "flags": ", ".join(prediction.get("flags", [])),
            "evidence": (prediction.get("evidence") or label.get("evidence", ""))[:160],
            "label_notes": label.get("notes", ""),
        })
    return pd.DataFrame(rows)


def label_units_for_document(doc_id: str) -> tuple[list, list[int]]:
    """Helper for the report: the clean units of a document and their labels."""
    index = load_documents_index().set_index("doc_id")
    units = read_clean_units(index.loc[doc_id, "file_path"])
    ground_truth = load_ground_truth()
    labels, _examples, _missing = label_document(units, ground_truth[ground_truth["doc_id"] == doc_id])
    return list(units), labels
