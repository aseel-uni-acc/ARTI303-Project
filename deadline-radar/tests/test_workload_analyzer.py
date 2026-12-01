"""EXPLORE + SUMMARY: weekly workload, warnings, KPIs and heatmap data."""

from datetime import date

import pandas as pd

from src.visualization import course_week_heatmap, workload_heatmap
from src.workload_analyzer import (busiest_week, course_week_matrix, dashboard_kpis, day_matrix, prepare_schedule,
                                   weekly_workload, workload_level, workload_warnings)


def build(records, semester, config):
    schedule = prepare_schedule(pd.DataFrame(records), semester)
    return schedule, weekly_workload(schedule, semester, config)


def test_week_only_item_keeps_its_week_and_gets_no_day(record_factory, semester, config):
    schedule, _ = build([record_factory(item="Quiz 2", week=8)], semester, config)
    row = schedule.iloc[0]
    assert row["week"] == 8 and pd.isna(row["date"])
    assert row["week_start"] == pd.Timestamp(2026, 10, 11)


def test_exact_date_gets_week_from_calendar(record_factory, semester, config):
    schedule, _ = build([record_factory(day="2026-11-26")], semester, config)
    assert schedule.iloc[0]["week"] == 14


def test_score_levels_exams_and_same_day(record_factory, semester, config):
    records = [record_factory(course="A", item="Quiz 1", day="2026-11-24"),
               record_factory(course="B", item="Report", type_="Assignment", day="2026-11-26"),
               record_factory(course="C", item="Essay", type_="Assignment", day="2026-11-26"),
               record_factory(course="D", item="Final Exam", type_="Final Exam", week=14)]
    _, weekly = build(records, semester, config)
    week14 = weekly[weekly["week"] == 14].iloc[0]
    # 4 assessments + 1 exam point + 0.5 for the second assessment on 26 Nov
    assert week14["assessments"] == 4 and week14["exams"] == 1 and week14["same_day_extra"] == 1
    assert week14["score"] == 5.5 and week14["level"] == "High"
    assert week14["Assignments"] == 2 and week14["Quizzes"] == 1 and week14["Exams"] == 1
    assert busiest_week(weekly)["week"] == 14


def test_thresholds_are_configurable(config):
    levels = config["workload"]["levels"]
    assert [workload_level(score, levels) for score in (1, 2, 4, 6)] == ["Low", "Moderate", "High", "Critical"]
    levels["high"] = 3
    assert workload_level(3, levels) == "High"


def test_warning_messages(record_factory, semester, config):
    records = [record_factory(course=c, item=f"Assignment {i}", type_="Assignment", day="2026-11-26")
               for i, c in enumerate(["A", "B", "C", "D"], start=1)]
    schedule, weekly = build(records, semester, config)
    messages = [w["message"] for w in workload_warnings(weekly, schedule)]
    assert any(m.startswith("Week 14 (22 Nov - 28 Nov): Four assignments across 4 courses") for m in messages)
    assert any("Four assessments are scheduled on the same day" in m for m in messages)


def test_multiple_courses_matrix_and_kpis(record_factory, semester, config):
    records = [record_factory(course="CS", item="Quiz 1", day="2026-09-16"),
               record_factory(course="MATH", item="Quiz 1", week=3),
               record_factory(course="MATH", item="Midterm", type_="Midterm Exam", week=8),
               record_factory(course="PHYS", item="Final", type_="Final Exam")]
    schedule, weekly = build(records, semester, config)
    matrix = course_week_matrix(schedule, semester)
    assert list(matrix.index) == ["CS", "MATH"] and matrix.loc["MATH", 3] == 1
    assert day_matrix(schedule, semester).loc["Wed", 4] == 1
    kpis = dashboard_kpis(schedule, weekly, semester, date(2026, 9, 14), config)
    assert kpis["courses"] == 3 and kpis["assessments"] == 4 and kpis["exams"] == 2
    assert kpis["unscheduled"] == 1 and kpis["upcoming"] == 1 and kpis["current_week"] == 4


def test_heatmap_figures_are_built(record_factory, semester, config):
    schedule, weekly = build([record_factory(day="2026-10-14", type_="Midterm Exam")], semester, config)
    figure = workload_heatmap(weekly)
    assert len(figure.data) == 2 and figure.data[1].z.shape == (7, semester.total_weeks)
    assert len(course_week_heatmap(course_week_matrix(schedule, semester)).data) == 1


def test_empty_data_is_handled(semester, config):
    schedule, weekly = build([], semester, config)
    assert schedule.empty and weekly["assessments"].sum() == 0
    assert busiest_week(weekly) is None
