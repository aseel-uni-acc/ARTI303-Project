"""The machine-learning part of Deadline Radar (Member C).

Two small text classifiers are trained with scikit-learn (Lectures 7 and 10):

  1. Assessment detector  -- reads one line / sentence / table row and predicts
                             "assessment" or "not assessment" (binary classification).
  2. Type classifier       -- for detected lines, predicts the assessment type
                             (Quiz, Assignment, Project, Midterm Exam, ...).

Both use the same simple recipe:
  text preprocessing  ->  TF-IDF bag of words (unigrams + bigrams)  ->  Logistic Regression

Text preprocessing follows the NLP lecture: lower-casing, removing punctuation, and
replacing concrete values with placeholder tokens (every date becomes "datetoken",
every percentage "percenttoken" ...). The model therefore learns *patterns* such as
"<name> due datetoken" instead of memorising particular dates. Stop words are kept on
purpose, because small words like "due", "by" and "on" are important here.

A keyword-rule baseline is included so the evaluation can show what the trained model
adds compared with a simple keyword search.
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from models.assessment import AssessmentType

logger = logging.getLogger(__name__)

MODEL_FORMAT_VERSION = 1
LOGISTIC_MAX_ITERATIONS = 2000
DETECTOR_REGULARISATION_C = 4.0   # larger C = less regularisation (chosen on the training split)
TYPE_REGULARISATION_C = 6.0
MIN_DOCUMENT_FREQUENCY = 2        # ignore words that appear in only one training line

_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
_PLACEHOLDERS = [
    (re.compile(r"\b\d{4}-\d{1,2}-\d{1,2}\b"), " datetoken "),
    (re.compile(r"\b\d{1,2}[/.\-]\d{1,2}(?:[/.\-]\d{2,4})?\b"), " datetoken "),
    (re.compile(rf"\b{_MONTHS}\.?\s+\d{{1,2}}(?:\s*-\s*\d{{1,2}})?(?:,?\s+\d{{4}})?\b"), " datetoken "),
    (re.compile(rf"\b\d{{1,2}}(?:\s*-\s*\d{{1,2}})?\s+{_MONTHS}(?:,?\s+\d{{4}})?\b"), " datetoken "),
    (re.compile(r"\d+(?:\.\d+)?\s*%"), " percenttoken "),
    (re.compile(r"\b(?:week|wk)s?\s*\d{1,2}\b"), " weektoken "),
    (re.compile(r"\d+"), " numtoken "),
]


def preprocess_text(text: str, section: str = "general", kind: str = "paragraph") -> str:
    """Prepare one text unit for the classifiers (see module docstring)."""
    lowered = text.lower()
    for pattern, placeholder in _PLACEHOLDERS:
        lowered = pattern.sub(placeholder, lowered)
    lowered = lowered.replace("|", " cellbreak ")
    lowered = re.sub(r"[^a-z\s]", " ", lowered)          # remove punctuation
    lowered = re.sub(r"\s+", " ", lowered).strip()
    # Context words: which outline section the text is in, and whether it is a table row.
    return f"section{section} kind{kind.replace('_', '')} {lowered}"


def _build_pipeline(regularisation: float, random_seed: int) -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=MIN_DOCUMENT_FREQUENCY, sublinear_tf=True)),
        ("classifier", LogisticRegression(C=regularisation, class_weight="balanced",
                                          max_iter=LOGISTIC_MAX_ITERATIONS, random_state=random_seed)),
    ])


@dataclass
class AssessmentModel:
    """The two trained pipelines plus information about how they were trained."""

    detector: Pipeline
    type_classifier: Pipeline
    metadata: dict = field(default_factory=dict)

    # ---------------------------------------------------------------- training
    @classmethod
    def train(cls, detector_texts: list[str], detector_labels: list[int],
              type_texts: list[str], type_labels: list[str], random_seed: int = 42,
              extra_metadata: dict | None = None) -> "AssessmentModel":
        """Train both classifiers. Texts must already be preprocessed with preprocess_text."""
        detector = _build_pipeline(DETECTOR_REGULARISATION_C, random_seed)
        detector.fit(detector_texts, detector_labels)
        type_classifier = _build_pipeline(TYPE_REGULARISATION_C, random_seed)
        type_classifier.fit(type_texts, type_labels)

        metadata = {
            "format_version": MODEL_FORMAT_VERSION,
            "trained_at": datetime.now().isoformat(timespec="seconds"),
            "detector_training_lines": len(detector_texts),
            "detector_positive_lines": int(sum(detector_labels)),
            "type_training_examples": len(type_texts),
            "type_classes": sorted(set(type_labels)),
            "algorithm": "TF-IDF (1-2 grams) + Logistic Regression (class_weight=balanced)",
        }
        metadata.update(extra_metadata or {})
        logger.info("Trained assessment model on %d lines (%d positive)",
                    len(detector_texts), sum(detector_labels))
        return cls(detector=detector, type_classifier=type_classifier, metadata=metadata)

    # ---------------------------------------------------------------- prediction
    def detection_probabilities(self, preprocessed_texts: list[str]) -> np.ndarray:
        """Probability that each text describes an assessment (0..1)."""
        if not preprocessed_texts:
            return np.array([])
        positive_column = list(self.detector.classes_).index(1)
        return self.detector.predict_proba(preprocessed_texts)[:, positive_column]

    def predict_types(self, preprocessed_texts: list[str]) -> list[tuple[str, float]]:
        """(assessment type, probability) for each text."""
        if not preprocessed_texts:
            return []
        probabilities = self.type_classifier.predict_proba(preprocessed_texts)
        classes = self.type_classifier.classes_
        best = probabilities.argmax(axis=1)
        return [(str(classes[index]), float(probabilities[row, index])) for row, index in enumerate(best)]

    def top_words(self, count: int = 12) -> list[tuple[str, float]]:
        """Words that push the detector most strongly towards 'assessment' (for explanation)."""
        vectorizer = self.detector.named_steps["tfidf"]
        classifier = self.detector.named_steps["classifier"]
        words = vectorizer.get_feature_names_out()
        coefficients = classifier.coef_[0]
        order = np.argsort(coefficients)[::-1][:count]
        return [(str(words[index]), float(coefficients[index])) for index in order]

    # ---------------------------------------------------------------- saving / loading
    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"detector": self.detector, "type_classifier": self.type_classifier,
                     "metadata": self.metadata}, path)
        logger.info("Saved model to %s", path)

    @classmethod
    def load(cls, path: Path) -> "AssessmentModel":
        """Load a saved model. Raises FileNotFoundError or ValueError with a clear message."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Trained model not found at {path}. Run: python scripts/train_model.py")
        try:
            stored = joblib.load(path)
            model = cls(detector=stored["detector"], type_classifier=stored["type_classifier"],
                        metadata=stored.get("metadata", {}))
        except Exception as error:  # e.g. created with an incompatible scikit-learn version
            raise ValueError(f"The saved model could not be loaded ({error}). "
                             "Re-train it with: python scripts/train_model.py") from error
        return model


# ---------------------------------------------------------------------------- baseline

BASELINE_KEYWORDS = [
    ("final exam", AssessmentType.FINAL), ("final examination", AssessmentType.FINAL),
    ("midterm", AssessmentType.MIDTERM), ("mid-term", AssessmentType.MIDTERM),
    ("practical", AssessmentType.PRACTICAL), ("quiz", AssessmentType.QUIZ),
    ("assignment", AssessmentType.ASSIGNMENT), ("homework", AssessmentType.ASSIGNMENT),
    ("problem set", AssessmentType.ASSIGNMENT), ("project", AssessmentType.PROJECT),
    ("lab", AssessmentType.LAB), ("presentation", AssessmentType.PRESENTATION),
    ("participation", AssessmentType.COURSEWORK), ("exam", AssessmentType.MIDTERM),
]
BASELINE_SIGNALS = re.compile(r"%|\bdue\b|\bweek\s*\d|\d{1,2}/\d{1,2}|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|"
                              r"nov|dec)[a-z]*\.?\s+\d", re.IGNORECASE)


def baseline_detect(text: str) -> bool:
    """Keyword rule: an assessment word plus a percentage, date, week or 'due'."""
    lowered = text.lower()
    has_keyword = any(keyword in lowered for keyword, _ in BASELINE_KEYWORDS)
    return has_keyword and bool(BASELINE_SIGNALS.search(text))


def baseline_type(text: str) -> str:
    """Type of the first keyword found (keyword order gives priority)."""
    lowered = text.lower()
    for keyword, assessment_type in BASELINE_KEYWORDS:
        if keyword in lowered:
            return assessment_type.value
    return AssessmentType.OTHER.value
