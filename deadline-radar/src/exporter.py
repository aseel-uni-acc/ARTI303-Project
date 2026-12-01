"""EXPORT stage: CSV files and an .ics calendar file (Member D).

* Schedule CSV        - one row per assessment, the columns a student needs.
* Weekly summary CSV  - one row per semester week with counts, score and level.
* Processed records   - every field, including evidence, confidence, flags and the
                        original AI values next to any value the student corrected.
* Calendar (.ics)     - opens in Google Calendar, Outlook and Apple Calendar.
                        Week-only items become multi-day events covering that week,
                        clearly marked "exact day not stated" (no day is invented).
"""

from datetime import date, datetime, timedelta, timezone

import pandas as pd

SCHEDULE_COLUMNS = ["course", "item", "type", "date", "end_date", "week", "week_start", "week_end", "weight",
                    "date_precision", "origin", "confirmed", "needs_review"]
WEEKLY_COLUMNS = ["week", "date_range", "assessments", "Quizzes", "Assignments", "Projects", "Exams", "Labs",
                  "Presentations", "Other", "exams", "same_day_extra", "known_weight", "courses", "score",
                  "level", "items"]
ICS_LINE_LIMIT = 74


def _format_dates(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    for column in ("date", "end_date", "week_start", "week_end"):
        if column in frame.columns:
            frame[column] = pd.to_datetime(frame[column], errors="coerce").dt.strftime("%Y-%m-%d")
    if "flags" in frame.columns:
        frame["flags"] = frame["flags"].map(lambda flags: "; ".join(flags) if isinstance(flags, list) else flags)
    return frame


def schedule_csv(schedule: pd.DataFrame) -> bytes:
    columns = [column for column in SCHEDULE_COLUMNS if column in schedule.columns]
    frame = _format_dates(schedule[columns]).sort_values(["date", "week", "course"], na_position="last")
    return frame.to_csv(index=False).encode("utf-8")


def weekly_csv(weekly: pd.DataFrame) -> bytes:
    columns = [column for column in WEEKLY_COLUMNS if column in weekly.columns]
    return weekly[columns].to_csv(index=False).encode("utf-8")


def records_csv(records: pd.DataFrame) -> bytes:
    """All fields, so the export preserves both the extracted values and the corrections."""
    return _format_dates(records).to_csv(index=False).encode("utf-8")


def _escape(text: str) -> str:
    return (str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n"))


def _fold(line: str) -> str:
    """iCalendar lines longer than 75 characters are folded (RFC 5545)."""
    if len(line) <= ICS_LINE_LIMIT:
        return line
    pieces = [line[index:index + ICS_LINE_LIMIT] for index in range(0, len(line), ICS_LINE_LIMIT)]
    return "\r\n ".join(pieces)


def calendar_ics(schedule: pd.DataFrame, calendar_name: str = "Deadline Radar") -> bytes:
    """All-day events for every assessment that has a date or a week."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Deadline Radar//Course Outline Calendar//EN",
             "CALSCALE:GREGORIAN", f"X-WR-CALNAME:{_escape(calendar_name)}"]
    for row in schedule.itertuples():
        start = row.date if pd.notna(row.date) else row.week_start
        if pd.isna(start):
            continue                       # no date and no week: nothing to put on a calendar
        start = pd.Timestamp(start).date()
        if pd.notna(row.date):
            last_day = pd.Timestamp(row.end_date).date() if pd.notna(row.end_date) else start
            note = ""
        else:
            last_day = pd.Timestamp(row.week_end).date()
            note = f"Week {row.week} - exact day not stated in the course outline."
        weight = f"Weight: {row.weight:g}%. " if pd.notna(row.weight) else ""
        description = f"{row.type}. {weight}{note}".strip()
        lines += [
            "BEGIN:VEVENT",
            f"UID:{row.record_id}@deadline-radar",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
            f"DTEND;VALUE=DATE:{last_day + timedelta(days=1):%Y%m%d}",
            _fold(f"SUMMARY:{_escape(row.course)} - {_escape(row.item)}"),
            _fold(f"DESCRIPTION:{_escape(description)}"),
            f"CATEGORIES:{_escape(row.type)}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def export_file_name(kind: str, extension: str, today: date | None = None) -> str:
    today = today or date.today()
    return f"deadline_radar_{kind}_{today:%Y%m%d}.{extension}"
