"""AI EXTRACTION: classifier behaviour and record extraction (including the examples from the brief)."""

from datetime import date

import pytest

from src.ai_extractor import extract_assessments, extract_name, is_release_only, split_into_parts
from src.ai_model import baseline_detect, baseline_type, preprocess_text
from src.document_types import TextUnit


def extract(text, model, semester, kind="sentence", section="grading", header=""):
    unit = TextUnit(text=text, page=1, kind=kind, section=section, header=header)
    return extract_assessments([unit], model, "TEST101", "test.pdf", semester, detection_threshold=0.5)


def test_brief_example_week_only_quiz(model, semester):
    records = extract("Quiz 2 will take place during Week 8 and accounts for 10% of the final grade.", model, semester)
    assert len(records) == 1
    quiz = records[0]
    assert (quiz["item"], quiz["type"], quiz["week"], quiz["weight"], quiz["date"]) == ("Quiz 2", "Quiz", 8, 10.0, None)


def test_brief_example_exact_date_assignment(model, semester):
    records = extract("Assignment 3 must be submitted on November 19, 2026, and accounts for 15%.", model, semester)
    assert len(records) == 1
    assert records[0]["item"] == "Assignment 3"
    assert records[0]["type"] == "Assignment"
    assert records[0]["date"] == date(2026, 11, 19)
    assert records[0]["weight"] == 15.0
    assert records[0]["week"] == 13          # derived from the date, not invented


def test_two_assessments_in_one_sentence_share_each_weight(model, semester):
    records = extract("Quiz 1 will be held in Week 4 and Quiz 2 in Week 9; each quiz is worth 5% of the final grade.",
                      model, semester)
    assert [(r["item"], r["week"], r["weight"]) for r in records] == [("Quiz 1", 4, 5.0), ("Quiz 2", 9, 5.0)]


def test_missing_date_and_weight_stay_empty(model, semester):
    records = extract("Final Exam | TBA", model, semester, kind="table_row", header="Assessment | Date")
    assert records and records[0]["date"] is None and records[0]["weight"] is None
    assert "date_tba" in records[0]["flags"]


def test_policy_sentence_is_not_an_assessment(model):
    policy = preprocess_text("Late submissions lose 10% of the mark per day.", "policies", "sentence")
    assessment = preprocess_text("Midterm Exam | 25% | October 14, 2026", "grading", "table_row")
    probabilities = model.detection_probabilities([policy, assessment])
    assert probabilities[0] < 0.5 < probabilities[1]


def test_release_only_mentions_are_skipped():
    assert is_release_only("Pset 4 released")
    assert is_release_only("Assignment 2 out")
    assert not is_release_only("Pset 3 due")
    assert split_into_parts("Pset 3 due; Pset 4 released") == ["Pset 3 due;", "Pset 4 released"]


@pytest.mark.parametrize("text, kind, expected", [
    ("There will be a midterm exam worth 25% of the grade.", "sentence", "Midterm exam"),
    ("Assignment due: Short Writing Assignment 1", "paragraph", "Short Writing Assignment 1"),
    ("4 | Pitch Perception and Scene Analysis | Midterm 1", "table_row", "Midterm 1"),
    ("Instructions manual: draft due on the 7 October", "paragraph", "Instructions manual"),
    ("Final Exam 40%", "paragraph", "Final Exam"),
])
def test_name_extraction(text, kind, expected):
    assert extract_name(text, TextUnit(text=text, page=1, kind=kind)) == expected


def test_type_classifier_predicts_common_types(model):
    examples = {"Final Exam | 40%": "Final Exam", "Lab Report 3 | 3%": "Lab Assessment",
                "Quiz 4 | 5%": "Quiz", "Group project proposal (10%) due November 4": "Project"}
    texts = [preprocess_text(text, "grading", "table_row") for text in examples]
    predictions = [predicted for predicted, _ in model.predict_types(texts)]
    assert predictions == list(examples.values())


def test_keyword_baseline():
    assert baseline_detect("Quiz 1 | 5%") and not baseline_detect("Exams are closed book.")
    assert baseline_type("Final exam (40%)") == "Final Exam"


def test_preprocessing_replaces_values_with_placeholders():
    text = preprocess_text("Quiz 2 due 19/11/2026 (10%) in Week 8", "grading", "sentence")
    assert "datetoken" in text and "percenttoken" in text and "weektoken" in text
    assert "19" not in text
