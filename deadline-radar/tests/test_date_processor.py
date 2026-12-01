"""TRANSFORM: dates, weeks and weights."""

from datetime import date

import pytest

from src.date_processor import (SemesterCalendar, choose_deadline, find_dates, find_weeks, find_weights, is_tba,
                                week_from_table_row)


@pytest.mark.parametrize("text, expected", [
    ("due November 19, 2026", date(2026, 11, 19)),
    ("due Nov 19 2026", date(2026, 11, 19)),
    ("due 19 November 2026", date(2026, 11, 19)),
    ("due 19/11/2026", date(2026, 11, 19)),
    ("due 2026-11-19", date(2026, 11, 19)),
    ("due Thursday, November 19, 2026", date(2026, 11, 19)),
    ("due 19.11.2026", date(2026, 11, 19)),
])
def test_different_date_formats(text, expected, semester):
    assert find_dates(text, semester)[0].start_date == expected


def test_missing_year_is_taken_from_the_semester_and_flagged(semester):
    match = find_dates("Memo due Sep 18.", semester)[0]
    assert match.start_date == date(2026, 9, 18)
    assert "year_inferred" in match.flags


def test_ambiguous_numeric_date_is_flagged_and_read_with_configured_order(semester):
    match = find_dates("due on 05/10/2026", semester)[0]
    assert match.start_date == date(2026, 10, 5)          # DMY default
    assert "ambiguous_day_month" in match.flags
    us_semester = SemesterCalendar(semester.start_date, semester.total_weeks, "MDY")
    assert find_dates("due on 05/10/2026", us_semester)[0].start_date == date(2026, 5, 10)


def test_date_range(semester):
    match = find_dates("Practical Exam | 13-17 Dec 2026", semester)[0]
    assert (match.start_date, match.end_date) == (date(2026, 12, 13), date(2026, 12, 17))
    match = find_dates("Exam week Dec 14 - 18, 2026", semester)[0]
    assert (match.start_date, match.end_date) == (date(2026, 12, 14), date(2026, 12, 18))


def test_invalid_dates_and_fractions_are_ignored(semester):
    assert find_dates("February 30, 2026", semester) == []
    assert find_dates("answer 3/4 of the questions", semester) == []


def test_release_and_publication_dates_are_not_deadlines(semester):
    dates = find_dates("Assignment 1 will be released on September 6, 2026 and is due on September 20, 2026.",
                       semester)
    assert [d.role for d in dates] == ["announcement", "deadline"]
    deadline, _flags = choose_deadline(dates)
    assert deadline.start_date == date(2026, 9, 20)
    assert find_dates("Last updated: August 15, 2026", semester)[0].role == "publication"


def test_weeks_in_text_and_tables():
    assert find_weeks("Quiz 2 will take place during Week 8")[0][0] == 8
    assert find_weeks("take home exam (in the ninth week of class)")[0][0] == 9
    assert find_weeks("Weeks 12 and 13: presentations")[0][0] == 12
    assert week_from_table_row("Lab Report 2 | 5 | 24 Sep 2026 | 3%", "Assessment | Week | Date | Weight") == 5
    assert week_from_table_row("16-17 | Final exam period", "Week | Topic | Assessment") is None


def test_weeks_are_converted_to_date_ranges(semester):
    assert semester.week_range(1) == (date(2026, 8, 23), date(2026, 8, 29))
    assert semester.week_range(14) == (date(2026, 11, 22), date(2026, 11, 28))
    assert semester.week_of(date(2026, 11, 26)) == 14
    assert semester.week_of(date(2026, 8, 1)) is None


def test_weights_and_tba():
    assert find_weights("Quiz 1 (5%) and Quiz 2 (7.5 %)") == [(5.0, 8), (7.5, 24)]
    assert is_tba("Final Exam | TBA") and is_tba("date to be announced")
    assert not is_tba("Database basics")
