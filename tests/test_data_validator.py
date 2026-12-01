"""VALIDATE records and detect duplicates."""

from datetime import date

import pandas as pd

from src.data_validator import check_course_weights, records_to_dataframe, validate_records
from src.duplicate_detector import names_match, normalise_name, remove_duplicates


def make(item="Quiz 1", **fields):
    base = {"record_id": item.replace(" ", "_"), "course": "CS101", "item": item, "type": "Quiz",
            "confidence": 0.9, "flags": []}
    base.update(fields)
    return base


def test_valid_record_passes_and_precision_is_set():
    valid, problems = validate_records([make(date=date(2026, 9, 1), weight=10)])
    assert not problems
    assert valid[0]["date_precision"].value == "Exact date"


def test_invalid_percentage_is_rejected():
    valid, problems = validate_records([make(weight=140)])
    assert not valid and "weight" in problems[0]


def test_invalid_week_and_date_order_are_rejected():
    _, problems = validate_records([make(week=99), make("Quiz 2", date=date(2026, 9, 5), end_date=date(2026, 9, 1))])
    assert len(problems) == 2


def test_week_only_precision():
    valid, _ = validate_records([make(week=7)])
    assert valid[0]["date_precision"].value == "Week only"


def test_course_weight_check_messages():
    frame = records_to_dataframe(validate_records([make(weight=60), make("Quiz 2", weight=60)])[0])
    assert "add up to 120" in check_course_weights(frame)[0]


def test_name_normalisation():
    assert normalise_name("Pset #2 due") == "problem set 2"
    assert normalise_name("Mid-term Examination") == "midterm exam"
    assert normalise_name("3-hour final exam") == "final exam"


def test_duplicates_are_merged_and_values_combined():
    records = [make("Midterm Exam", type="Midterm Exam", weight=25.0, evidence="grading"),
               make("Midterm Examination", type="Midterm Exam", week=8, evidence="schedule")]
    unique, merges = remove_duplicates(records, threshold=0.88)
    assert merges == 1 and len(unique) == 1
    assert unique[0]["weight"] == 25.0 and unique[0]["week"] == 8
    assert unique[0]["item"] == "Midterm Examination"


def test_numbered_items_and_repeated_weekly_items_are_not_merged():
    assert not names_match("Quiz 1", "Quiz 2", 0.88)
    records = [make("Response paper", week=3), make("Response paper", week=4)]
    assert len(remove_duplicates(records, 0.88)[0]) == 2


def test_conflicting_values_are_flagged():
    records = [make("Assignment 1", date=date(2026, 9, 20)), make("Assignment 1", date=date(2026, 9, 21))]
    unique, _ = remove_duplicates(records, 0.88)
    assert len(unique) == 1 and "conflicting_values" in unique[0]["flags"]


def test_records_to_dataframe_types():
    frame = records_to_dataframe(validate_records([make(date=date(2026, 9, 1), week=2)])[0])
    assert pd.api.types.is_datetime64_any_dtype(frame["date"])
    assert frame.loc[0, "type"] == "Quiz"
