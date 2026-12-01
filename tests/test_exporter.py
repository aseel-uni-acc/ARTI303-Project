"""EXPORT: CSV files and the .ics calendar."""

import io

import pandas as pd

from src.exporter import calendar_ics, records_csv, schedule_csv, weekly_csv
from src.workload_analyzer import prepare_schedule, weekly_workload


def test_csv_exports(record_factory, semester, config):
    records = pd.DataFrame([record_factory(item="Quiz 1", day="2026-09-16", weight=5.0, flags=["year_inferred"]),
                            record_factory(item="Quiz 2", week=8, origin="AI, corrected by user")])
    schedule = prepare_schedule(records, semester)
    schedule_frame = pd.read_csv(io.BytesIO(schedule_csv(schedule)))
    assert list(schedule_frame["item"]) == ["Quiz 1", "Quiz 2"]
    assert schedule_frame.loc[0, "date"] == "2026-09-16" and schedule_frame.loc[1, "week_start"] == "2026-10-11"
    assert "AI, corrected by user" in schedule_frame["origin"].values

    full = pd.read_csv(io.BytesIO(records_csv(records)))
    assert {"evidence", "confidence", "flags"} <= set(full.columns)
    assert full.loc[0, "flags"] == "year_inferred"

    weekly = pd.read_csv(io.BytesIO(weekly_csv(weekly_workload(schedule, semester, config))))
    assert len(weekly) == semester.total_weeks and {"score", "level"} <= set(weekly.columns)


def test_ics_calendar(record_factory, semester):
    records = pd.DataFrame([record_factory(course="CS, 101", item="Quiz 1", day="2026-09-16", weight=5.0),
                            record_factory(item="Presentation", type_="Presentation", week=15),
                            record_factory(item="Final exam", type_="Final Exam")])
    text = calendar_ics(prepare_schedule(records, semester)).decode("utf-8")
    assert text.startswith("BEGIN:VCALENDAR") and text.strip().endswith("END:VCALENDAR")
    assert text.count("BEGIN:VEVENT") == 2                       # the undated final exam is not exported
    assert "DTSTART;VALUE=DATE:20260916" in text and "DTEND;VALUE=DATE:20260917" in text
    assert "DTSTART;VALUE=DATE:20261129" in text and "DTEND;VALUE=DATE:20261206" in text
    assert "exact day not stated" in text
    assert "CS\\, 101" in text
