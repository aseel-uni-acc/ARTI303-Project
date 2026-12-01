"""EXPLORE + SUMMARY stage: weekly workload, warnings and dashboard numbers (Member D).

Workload score of a semester week (transparent and configurable in config.yaml):

    score = number of assessments
          + exam_extra_points      x number of exams (midterm, final, practical)
          + same_day_extra_points  x number of extra assessments on an already busy day

Levels: Low < moderate threshold <= Moderate < high <= High < critical <= Critical.

These are WORKLOAD INDICATORS based on the extracted assessment information. They are
not predictions of a student's performance.
"""

import logging
from datetime import date, timedelta
from typing import Any

import pandas as pd

from models.assessment import EXAM_TYPES
from src.date_processor import SemesterCalendar

logger = logging.getLogger(__name__)

LEVELS = ["Low", "Moderate", "High", "Critical"]
TYPE_GROUPS = {
    "Quiz": "Quizzes", "Assignment": "Assignments", "Coursework": "Assignments", "Project": "Projects",
    "Midterm Exam": "Exams", "Final Exam": "Exams", "Practical Exam": "Exams",
    "Lab Assessment": "Labs", "Presentation": "Presentations", "Other": "Other",
}
GROUP_ORDER = ["Quizzes", "Assignments", "Projects", "Exams", "Labs", "Presentations", "Other"]
WEEKDAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
DISCLAIMER = ("Workload levels are indicators based on the extracted assessment information; "
              "they are not predictions of academic performance.")


def prepare_schedule(records: pd.DataFrame, semester: SemesterCalendar) -> pd.DataFrame:
    """TRANSFORM: make sure every record has a week, and add the date range of that week.

    A record with an exact date gets its week from the semester calendar. A record with only
    a week keeps its week and gets that week's date range - no day is invented.
    """
    frame = records.copy()
    if frame.empty:
        for column in ("week", "week_start", "week_end", "group", "is_exam"):
            frame[column] = pd.Series(dtype="object")
        return frame
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["end_date"] = pd.to_datetime(frame["end_date"], errors="coerce")
    weeks = []
    for _, row in frame.iterrows():
        if pd.notna(row["date"]):
            weeks.append(semester.week_of(row["date"].date()))
        elif pd.notna(row["week"]):
            weeks.append(int(row["week"]))
        else:
            weeks.append(None)
    frame["week"] = pd.array(weeks, dtype="Int64")
    frame["week_start"] = [pd.Timestamp(semester.week_range(int(week))[0]) if pd.notna(week) else pd.NaT
                           for week in frame["week"]]
    frame["week_end"] = [pd.Timestamp(semester.week_range(int(week))[1]) if pd.notna(week) else pd.NaT
                         for week in frame["week"]]
    frame["group"] = frame["type"].map(TYPE_GROUPS).fillna("Other")
    frame["is_exam"] = frame["type"].isin(EXAM_TYPES)
    return frame


def workload_level(score: float, thresholds: dict[str, float]) -> str:
    if score >= thresholds["critical"]:
        return "Critical"
    if score >= thresholds["high"]:
        return "High"
    if score >= thresholds["moderate"]:
        return "Moderate"
    return "Low"


def _same_day_extras(week_rows: pd.DataFrame) -> int:
    """Extra assessments on days that already have one (2 on a day -> 1 extra)."""
    dated = week_rows.dropna(subset=["date"])
    if dated.empty:
        return 0
    per_day = dated.groupby(dated["date"].dt.date).size()
    return int((per_day - 1).clip(lower=0).sum())


def weekly_workload(schedule: pd.DataFrame, semester: SemesterCalendar, config: dict[str, Any]) -> pd.DataFrame:
    """One row per semester week with counts, known weight, score and level."""
    settings = config["workload"]
    rows = []
    for week in range(1, semester.total_weeks + 1):
        start, end = semester.week_range(week)
        week_rows = schedule[schedule["week"] == week] if not schedule.empty else schedule
        counts = week_rows["group"].value_counts() if not week_rows.empty else pd.Series(dtype=int)
        exams = int(week_rows["is_exam"].sum()) if not week_rows.empty else 0
        same_day = _same_day_extras(week_rows) if not week_rows.empty else 0
        total = len(week_rows)
        score = total + settings["exam_extra_points"] * exams + settings["same_day_extra_points"] * same_day
        row = {
            "week": week, "week_start": pd.Timestamp(start), "week_end": pd.Timestamp(end),
            "label": f"Week {week}", "date_range": f"{start:%d %b} - {end:%d %b}",
            "assessments": total, "exams": exams, "same_day_extra": same_day,
            "known_weight": float(week_rows["weight"].sum()) if total else 0.0,
            "courses": int(week_rows["course"].nunique()) if total else 0,
            "score": round(score, 2), "level": workload_level(score, settings["levels"]),
            "items": "; ".join(f"{r.course}: {r.item}" for r in week_rows.itertuples()) if total else "",
        }
        for group in GROUP_ORDER:
            row[group] = int(counts.get(group, 0))
        rows.append(row)
    return pd.DataFrame(rows)


def busiest_week(weekly: pd.DataFrame) -> pd.Series | None:
    """The week with the highest workload score (earliest week on a tie)."""
    if weekly.empty or weekly["score"].max() == 0:
        return None
    return weekly.sort_values(["score", "week"], ascending=[False, True]).iloc[0]


TYPE_PHRASES = {  # singular, plural
    "Quiz": ("quiz", "quizzes"), "Assignment": ("assignment", "assignments"), "Project": ("project", "projects"),
    "Midterm Exam": ("midterm exam", "midterm exams"), "Final Exam": ("final exam", "final exams"),
    "Practical Exam": ("practical exam", "practical exams"), "Lab Assessment": ("lab assessment", "lab assessments"),
    "Presentation": ("presentation", "presentations"), "Coursework": ("coursework item", "coursework items"),
    "Other": ("other assessment", "other assessments"),
}


def _type_phrase(assessment_type: str, count: int) -> str:
    singular, plural = TYPE_PHRASES.get(assessment_type, (assessment_type.lower(), assessment_type.lower() + "s"))
    return singular if count == 1 else plural


def _describe_counts(row: pd.Series, schedule_week: pd.DataFrame) -> str:
    parts = []
    type_counts = schedule_week["type"].value_counts()
    for assessment_type, count in type_counts.items():
        word = NUMBER_WORDS.get(int(count), str(count))
        parts.append(f"{word} {_type_phrase(assessment_type, int(count))}")
    if len(parts) > 1:
        return ", ".join(parts[:-1]) + " and " + parts[-1]
    return parts[0] if parts else "no assessments"


def workload_warnings(weekly: pd.DataFrame, schedule: pd.DataFrame) -> list[dict[str, Any]]:
    """Messages such as 'Week 14: three assignments and one final exam. High workload detected.'"""
    warnings: list[dict[str, Any]] = []
    for _, row in weekly.iterrows():
        if row["level"] in ("High", "Critical"):
            week_rows = schedule[schedule["week"] == row["week"]]
            description = _describe_counts(row, week_rows)
            warnings.append({
                "week": int(row["week"]), "level": row["level"], "kind": "workload",
                "message": f"Week {row['week']} ({row['date_range']}): {description[:1].upper()}{description[1:]} "
                           f"across {row['courses']} course{'s' if row['courses'] != 1 else ''}. "
                           f"{row['level']} workload detected.",
            })
    if not schedule.empty:
        dated = schedule.dropna(subset=["date"])
        for day, day_rows in dated.groupby(dated["date"].dt.date):
            if len(day_rows) >= 2:
                week = int(day_rows["week"].iloc[0]) if pd.notna(day_rows["week"].iloc[0]) else None
                count_word = NUMBER_WORDS.get(len(day_rows), str(len(day_rows))).capitalize()
                names = ", ".join(f"{r.course} {r.item}" for r in day_rows.itertuples())
                warnings.append({
                    "week": week, "level": "Conflict", "kind": "same_day",
                    "message": f"Week {week}: {count_word} assessments are scheduled on the same day "
                               f"({day:%a %d %b}): {names}.",
                })
    return sorted(warnings, key=lambda item: (item["week"] or 0, item["kind"]))


def course_week_matrix(schedule: pd.DataFrame, semester: SemesterCalendar) -> pd.DataFrame:
    """Rows = courses, columns = weeks, values = number of assessments (for the heatmap)."""
    weeks = list(range(1, semester.total_weeks + 1))
    if schedule.empty or schedule["week"].dropna().empty:
        return pd.DataFrame(columns=weeks)
    scheduled = schedule.dropna(subset=["week"])
    matrix = pd.crosstab(scheduled["course"], scheduled["week"].astype(int))
    return matrix.reindex(columns=weeks, fill_value=0)


def day_matrix(schedule: pd.DataFrame, semester: SemesterCalendar) -> pd.DataFrame:
    """Rows = weekday, columns = week, values = number of exact-date assessments."""
    weeks = list(range(1, semester.total_weeks + 1))
    matrix = pd.DataFrame(0, index=WEEKDAY_NAMES, columns=weeks)
    if schedule.empty:
        return matrix
    for _, row in schedule.dropna(subset=["date"]).iterrows():
        week = row["week"]
        if pd.notna(week) and int(week) in weeks:
            weekday = WEEKDAY_NAMES[(row["date"].weekday() + 1) % 7]   # Python: Monday = 0
            matrix.loc[weekday, int(week)] += 1
    return matrix


def upcoming_assessments(schedule: pd.DataFrame, today: date, days_ahead: int) -> pd.DataFrame:
    """Assessments due from today up to `days_ahead` days ahead (week-only items whose week overlaps)."""
    if schedule.empty:
        return schedule
    window_end = pd.Timestamp(today + timedelta(days=days_ahead))
    today_ts = pd.Timestamp(today)
    exact = schedule["date"].notna() & (schedule["date"] >= today_ts) & (schedule["date"] <= window_end)
    week_only = schedule["date"].isna() & schedule["week_start"].notna() & \
        (schedule["week_end"] >= today_ts) & (schedule["week_start"] <= window_end)
    upcoming = schedule[exact | week_only].copy()
    upcoming["sort_key"] = upcoming["date"].fillna(upcoming["week_start"])
    return upcoming.sort_values("sort_key")


def dashboard_kpis(schedule: pd.DataFrame, weekly: pd.DataFrame, semester: SemesterCalendar, today: date,
                   config: dict[str, Any]) -> dict[str, Any]:
    """All dashboard numbers, calculated from the processed records."""
    current_week = semester.week_of(today)
    busiest = busiest_week(weekly)
    upcoming = upcoming_assessments(schedule, today, config["dashboard"]["upcoming_days"])
    return {
        "courses": int(schedule["course"].nunique()) if not schedule.empty else 0,
        "assessments": int(len(schedule)),
        "upcoming": int(len(upcoming)),
        "this_week": int((schedule["week"] == current_week).sum()) if current_week and not schedule.empty else 0,
        "current_week": current_week,
        "exams": int(schedule["is_exam"].sum()) if not schedule.empty else 0,
        "busiest_week": None if busiest is None else int(busiest["week"]),
        "busiest_week_label": "-" if busiest is None else f"Week {int(busiest['week'])}",
        "busiest_week_detail": "" if busiest is None else
        f"{busiest['date_range']}, {int(busiest['assessments'])} assessments",
        "high_weeks": int(weekly["level"].isin(["High", "Critical"]).sum()) if not weekly.empty else 0,
        "unscheduled": int(schedule["week"].isna().sum()) if not schedule.empty else 0,
        "needs_review": int(schedule["needs_review"].sum()) if not schedule.empty else 0,
    }


def semester_summary(kpis: dict[str, Any], warnings: list[dict[str, Any]]) -> str:
    """SUMMARY stage: a short plain-language summary of the semester."""
    if kpis["assessments"] == 0:
        return "No assessments have been processed yet."
    sentences = [f"{kpis['assessments']} assessments were found across {kpis['courses']} courses, "
                 f"including {kpis['exams']} examinations."]
    if kpis["busiest_week"]:
        sentences.append(f"The busiest week is {kpis['busiest_week_label']} ({kpis['busiest_week_detail']}).")
    sentences.append(f"{kpis['high_weeks']} week(s) reach a high or critical workload level.")
    conflicts = sum(1 for warning in warnings if warning["kind"] == "same_day")
    if conflicts:
        sentences.append(f"{conflicts} day(s) have more than one assessment.")
    if kpis["unscheduled"]:
        sentences.append(f"{kpis['unscheduled']} assessment(s) have no date or week in the outline.")
    if kpis["needs_review"]:
        sentences.append(f"{kpis['needs_review']} record(s) are flagged for review.")
    return " ".join(sentences)
