"""Evaluate the trained extraction system on the held-out test documents (Member A).

Run from the project root (after scripts/train_model.py):
    python scripts/evaluate.py

Outputs
    reports/metrics.json           all numbers
    reports/evaluation_report.md   readable report with tables, examples and limitations
    reports/error_examples.csv     every matched / missed / extra record for error analysis
    reports/figures/*.png          confusion matrix and comparison chart
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.ai_model import AssessmentModel  # noqa: E402
from src.evaluation import evaluate, matches_to_frame  # noqa: E402
from src.training import load_documents_index, load_ground_truth  # noqa: E402
from src.utils import load_config, resolve_path, setup_logging  # noqa: E402

REPORT_DIR = PROJECT_ROOT / "reports"
FIGURE_DIR = REPORT_DIR / "figures"
REAL = "real (MIT OpenCourseWare)"
DEMO = "synthetic (hand-written demo)"
EXAMPLES_PER_GROUP = 6


def save_confusion_matrix(lines: dict, title: str, path: Path) -> None:
    classes, matrix = lines["type_classes"], lines["type_confusion_matrix"]
    figure, axis = plt.subplots(figsize=(6.4, 5.2))
    image = axis.imshow(matrix, cmap="Blues")
    axis.set_xticks(range(len(classes)), classes, rotation=45, ha="right", fontsize=8)
    axis.set_yticks(range(len(classes)), classes, fontsize=8)
    for row_index, row in enumerate(matrix):
        for column_index, value in enumerate(row):
            if value:
                colour = "white" if value > max(map(max, matrix)) / 2 else "#0f172a"
                axis.text(column_index, row_index, value, ha="center", va="center", fontsize=8, color=colour)
    axis.set_xlabel("Predicted type")
    axis.set_ylabel("Labelled type")
    axis.set_title(title, fontsize=10)
    figure.colorbar(image, ax=axis, fraction=0.046)
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)


def save_comparison_chart(results: dict, path: Path) -> None:
    """Detector F1 and type accuracy: trained model vs keyword baseline, per test source."""
    labels, model_values, baseline_values = [], [], []
    for source, short in ((REAL, "Real outlines"), (DEMO, "Demo outlines")):
        lines = results[source]["lines"]
        labels += [f"{short}\ndetector F1", f"{short}\ntype accuracy"]
        model_values += [lines["detector_model"]["f1"], lines["type_accuracy_model"]]
        baseline_values += [lines["detector_baseline"]["f1"], lines["type_accuracy_baseline"]]
    positions = range(len(labels))
    figure, axis = plt.subplots(figsize=(7.6, 3.6))
    width = 0.36
    axis.bar([p - width / 2 for p in positions], model_values, width, label="Trained model (TF-IDF + LR)",
             color="#2a78d6")
    axis.bar([p + width / 2 for p in positions], baseline_values, width, label="Keyword baseline", color="#eb6834")
    for position, value in zip(positions, model_values):
        axis.text(position - width / 2, value + 0.01, f"{value:.2f}", ha="center", fontsize=8)
    for position, value in zip(positions, baseline_values):
        axis.text(position + width / 2, value + 0.01, f"{value:.2f}", ha="center", fontsize=8)
    axis.set_xticks(list(positions), labels, fontsize=8)
    axis.set_ylim(0, 1.1)
    axis.spines[["top", "right"]].set_visible(False)
    axis.legend(fontsize=8, frameon=False, loc="lower right")
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)


def _table(rows: list[list], header: list[str]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join("" if value is None else str(value) for value in row) + " |" for row in rows]
    return "\n".join(lines)


def _percent(value) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _examples(frame: pd.DataFrame, mask, columns: list[str]) -> str:
    sample = frame[mask].head(EXAMPLES_PER_GROUP)
    if sample.empty:
        return "_None in the test set._"
    return _table(sample[columns].fillna("").values.tolist(), columns)


def write_report(results: dict, frame: pd.DataFrame, model: AssessmentModel, path: Path) -> None:
    index = load_documents_index()
    ground_truth = load_ground_truth()
    real, demo = results[REAL], results[DEMO]
    record_rows = []
    for name, block in (("Real outlines (MIT OCW, test split)", real), ("Synthetic demo outlines", demo),
                        ("All test documents", results["all_test_documents"])):
        r = block["records"]
        record_rows.append([name, block.get("documents", len(results["test_documents"])), r["labelled_records"],
                            r["predicted_records"], r["matched_records"], _percent(r["precision"]),
                            _percent(r["recall"]), _percent(r["f1"])])
    value_rows = []
    for name, block in (("Real outlines", real), ("Synthetic demo outlines", demo)):
        r = block["records"]
        value_rows.append([name, _percent(r["type_accuracy"]),
                           f"{_percent(r['date_accuracy'])} (n={r['date_cases']})",
                           f"{_percent(r['week_accuracy'])} (n={r['week_cases']})",
                           f"{_percent(r['weight_accuracy'])} (n={r['weight_cases']})",
                           r["unsupported_dates"], r["unsupported_weights"]])
    line_rows = []
    for name, block in (("Real outlines", real), ("Synthetic demo outlines", demo)):
        lines = block["lines"]
        for system, key in (("Trained model", "detector_model"), ("Keyword baseline", "detector_baseline")):
            line_rows.append([name, system, lines["test_lines"], lines["positive_lines"],
                              _percent(lines[key]["precision"]), _percent(lines[key]["recall"]),
                              _percent(lines[key]["f1"])])
    type_rows = [[name, block["lines"]["type_examples"], _percent(block["lines"]["type_accuracy_model"]),
                  _percent(block["lines"]["type_accuracy_baseline"])]
                 for name, block in (("Real outlines", real), ("Synthetic demo outlines", demo))]

    split_counts = index.groupby(["source_type", "split"]).size().reset_index(name="documents")
    labelled_counts = ground_truth.merge(index[["doc_id", "source_type", "split"]], on="doc_id") \
        .groupby(["source_type", "split"]).size().reset_index(name="labelled assessments")
    data_table = split_counts.merge(labelled_counts, on=["source_type", "split"], how="left").fillna(0)
    data_table["labelled assessments"] = data_table["labelled assessments"].astype(int)

    meta = model.metadata
    example_columns = ["doc_id", "label_item", "predicted_item", "label_type", "predicted_type", "label_date",
                       "predicted_date", "label_week", "predicted_week", "label_weight", "predicted_weight"]
    matched = frame["outcome"] == "matched"
    correct = matched & (frame["label_type"] == frame["predicted_type"])
    wrong_value = matched & ((frame["label_type"] != frame["predicted_type"]) |
                             (frame["label_date"].astype(str) != frame["predicted_date"].astype(str)))
    ambiguous = frame["flags"].str.contains("ambiguous|multiple_dates|date_tba|year_inferred", na=False)

    report = f"""# Deadline Radar - AI Evaluation Report

This report is generated by `python scripts/evaluate.py`. Every number below was
calculated by running the same pipeline the application uses on documents that were
**not** used for training.

## 1. Data used

{_table(data_table.values.tolist(), list(data_table.columns))}

* **Real outlines**: public syllabus and calendar pages from MIT OpenCourseWare
  (license CC BY-NC-SA 4.0, URLs in `data/sources/sources.csv`). 23 of the 40 collected
  outlines were labelled by hand; they were split into training and test documents with
  `train_test_split(test_size=0.3, random_state=42)`, so no test document was seen in training.
* **Synthetic demo outlines**: five invented Fall 2026 outlines (`data/sample/`) with exact
  dates in many formats, written for the demo; test only.
* **Generated outlines**: template-generated synthetic outlines used only for training.

## 2. Model

* Algorithm: {meta.get('algorithm')}
* Trained at: {meta.get('trained_at')} on {meta.get('detector_training_lines')} lines
  ({meta.get('detector_positive_lines')} positive) and {meta.get('type_training_examples')} type examples.
* Detection threshold: probability >= 0.5 (config `extraction.detection_threshold`).

Words with the strongest positive weight in the detector (they push a line towards
"this is an assessment"): {", ".join(word for word, _ in model.top_words(12))}.

## 3. Record-level results (whole pipeline)

A predicted record counts as correct when it matches a labelled assessment of the same
document by name (aliases allowed) and, when both have one, by week.

{_table(record_rows, ["Test set", "Documents", "Labelled", "Predicted", "Matched", "Precision", "Recall", "F1"])}

Accuracy of the extracted values on the matched records (only where the outline states the value):

{_table(value_rows, ["Test set", "Type accuracy", "Date accuracy", "Week accuracy", "Weight accuracy",
                     "Dates not in label", "Weights not in label"])}

"Dates/Weights not in label" counts values the system filled in although the label for that
item has none (for example a weight taken from a neighbouring sentence). Most real MIT outlines
give session numbers instead of dates, which is why there are few date cases for them.

## 4. Line-level results: trained classifier vs keyword baseline

Detector ("does this line describe an assessment?"):

{_table(line_rows, ["Test set", "System", "Lines", "Positive lines", "Precision", "Recall", "F1"])}

Type classifier on the labelled assessment parts:

{_table(type_rows, ["Test set", "Examples", "Trained model accuracy", "Keyword baseline accuracy"])}

The keyword baseline marks a line as an assessment when it contains an assessment word
(quiz, exam, project ...) together with a percentage, a date, a week number or "due".
Its type is the first keyword found.

![Model vs baseline](figures/model_vs_baseline.png)

![Type confusion matrix, real outlines](figures/confusion_matrix_real.png)

## 5. Examples

### Correctly extracted
{_examples(frame, correct, example_columns)}

### Incorrect type or date
{_examples(frame, wrong_value, example_columns)}

### Missed assessments (false negatives)
{_examples(frame, frame["outcome"] == "missed (false negative)", ["doc_id", "label_item", "label_type", "evidence"])}

### Extra records (false positives)
{_examples(frame, frame["outcome"] == "extra (false positive)", ["doc_id", "predicted_item", "predicted_type", "evidence"])}

### Ambiguous dates and other flagged records
{_examples(frame, ambiguous, ["doc_id", "predicted_item", "predicted_date", "flags", "evidence"])}

The complete list is in `reports/error_examples.csv`.

## 6. Limitations

* **Small labelled set.** 23 real outlines (7 in the test split) and 5 demo outlines; the
  percentages can move by several points with a different split. Results on outlines from
  other universities, languages or layouts may be lower.
* **Real outlines rarely contain dates.** MIT calendars use session numbers, so date
  accuracy is measured mainly on the synthetic demo outlines, which were written by the team
  and are therefore easier than real documents.
* **Names are matched approximately.** Two names for the same item ("Midterm Quiz" and
  "Quiz 1") cannot be merged without understanding the course; such cases remain separate
  records and appear as errors.
* **Tables are read by PyMuPDF.** Tables without borders or with cells that wrap across
  lines can be split into several rows, which can separate an assessment from its date.
* **Layout-dependent rules.** Dates, weeks and weights are read with regular expressions;
  unusual formats (e.g. "the Monday after reading week") are not understood.
* **Labelling by one annotator.** The ground truth was labelled once by a team member and
  checked against the documents; there is no second annotator to measure agreement.
* **OCR** was tested with a mocked OCR engine in the unit tests; quality on real scans depends
  on Tesseract and the scan quality.
"""
    path.write_text(report, encoding="utf-8")


def main() -> None:
    config = load_config()
    setup_logging(config)
    model = AssessmentModel.load(resolve_path(config["extraction"]["model_path"]))
    results = evaluate(model, config)
    matches = results.pop("_matches")
    frame = matches_to_frame(matches)

    REPORT_DIR.mkdir(exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "metrics.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    frame.to_csv(REPORT_DIR / "error_examples.csv", index=False)
    save_confusion_matrix(results[REAL]["lines"], "Type classifier - real test outlines",
                          FIGURE_DIR / "confusion_matrix_real.png")
    save_confusion_matrix(results[DEMO]["lines"], "Type classifier - demo outlines",
                          FIGURE_DIR / "confusion_matrix_demo.png")
    save_comparison_chart(results, FIGURE_DIR / "model_vs_baseline.png")
    write_report(results, frame, model, REPORT_DIR / "evaluation_report.md")

    for source in (REAL, DEMO, "all_test_documents"):
        print(source, json.dumps(results[source]["records"]))
    for source in (REAL, DEMO):
        lines = results[source]["lines"]
        print(source, "detector", lines["detector_model"], "baseline", lines["detector_baseline"],
              "type", lines["type_accuracy_model"], "baseline type", lines["type_accuracy_baseline"])
    print("Report written to", REPORT_DIR / "evaluation_report.md")


if __name__ == "__main__":
    main()
