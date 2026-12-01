"""HTML month and week views for the unified academic calendar (Member D).

* Items with an exact date are shown on that day (date ranges on every day of the range).
* Items with only a week number are shown in the "week" column of that week with a dashed
  outline. They are never placed on a particular day, because the outline does not say which.
* A day with two or more assessments gets a red outline and a count badge.
* Items due in the next N days ("upcoming") get a dark outline.
"""

import calendar
import html
from datetime import date, timedelta

import pandas as pd

from src.theme import INK_MUTED, TYPE_COLORS, TYPE_TEXT

DAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
MAX_EVENTS_PER_DAY = 4


MAX_CODE_LENGTH = 10


def short_course(course: str) -> str:
    """'CS210 Data Structures' -> 'CS210' (the course code), used to keep calendar chips short."""
    first_word = course.split()[0] if course.split() else course
    has_code = any(char.isdigit() for char in first_word) and len(first_word) <= MAX_CODE_LENGTH
    return first_word if has_code else course[:MAX_CODE_LENGTH]


def _event_days(row) -> list[date]:
    start = row["date"].date()
    end = row["end_date"].date() if pd.notna(row["end_date"]) else start
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def _chip(row, upcoming: bool, css_class: str = "dr-ev") -> str:
    color = TYPE_COLORS.get(row["type"], INK_MUTED)
    text_color = TYPE_TEXT.get(row["type"], "#FFFFFF")
    weight = f" ({row['weight']:g}%)" if pd.notna(row.get("weight")) else ""
    title = html.escape(f"{row['course']} - {row['item']}{weight} - {row['type']}")
    label = html.escape(f"{short_course(str(row['course']))} {row['item']}")
    upcoming_class = " dr-upcoming" if upcoming else ""
    if css_class == "dr-weekonly":
        return (f'<span class="dr-weekonly" style="border-color:{color};color:#0F172A" title="{title} '
                f'(week only, exact day not stated)">{label}</span>')
    return (f'<span class="{css_class}{upcoming_class}" style="background:{color};color:{text_color}" '
            f'title="{title}">{label}</span>')


def _is_upcoming(day: date, today: date, upcoming_days: int) -> bool:
    return today <= day <= today + timedelta(days=upcoming_days)


def month_view(schedule: pd.DataFrame, year: int, month: int, today: date, semester, upcoming_days: int) -> str:
    """Month grid that starts on Sunday, with a week-number column for week-only items."""
    by_day: dict[date, list] = {}
    dated = schedule.dropna(subset=["date"]) if not schedule.empty else schedule
    for _, row in dated.iterrows():
        for day in _event_days(row):
            by_day.setdefault(day, []).append(row)
    week_only = schedule[schedule["date"].isna() & schedule["week"].notna()] if not schedule.empty else schedule

    month_calendar = calendar.Calendar(firstweekday=6)          # 6 = Sunday
    weeks = month_calendar.monthdatescalendar(year, month)
    header = '<th class="dr-weekcol">Week</th>' + "".join(f"<th>{name}</th>" for name in DAY_NAMES)
    rows_html = []
    for week_days in weeks:
        semester_week = semester.week_of(week_days[0])
        week_cell_items = ""
        if semester_week and 1 <= semester_week <= semester.total_weeks:
            for _, row in week_only[week_only["week"] == semester_week].iterrows():
                start, end = semester.week_range(semester_week)
                week_cell_items += _chip(row, _is_upcoming(end, today, upcoming_days) and end >= today, "dr-weekonly")
            week_label = f"Week {semester_week}"
        else:
            week_label = ""
        cells = [f'<td class="dr-weekcol"><div class="dr-weeklabel">{week_label}</div>{week_cell_items}</td>']
        for day in week_days:
            classes = []
            if day.month != month:
                classes.append("dr-out")
            if day == today:
                classes.append("dr-today")
            events = by_day.get(day, [])
            if len(events) >= 2:
                classes.append("dr-busy")
            count_badge = f'<span class="dr-count" title="{len(events)} assessments">{len(events)}</span>' \
                if len(events) >= 2 else ""
            chips = "".join(_chip(row, _is_upcoming(day, today, upcoming_days)) for row in events[:MAX_EVENTS_PER_DAY])
            if len(events) > MAX_EVENTS_PER_DAY:
                chips += f'<span class="dr-muted">+{len(events) - MAX_EVENTS_PER_DAY} more</span>'
            cells.append(f'<td class="{" ".join(classes)}"><div class="dr-daynum"><b>{day.day}</b>{count_badge}'
                         f'</div>{chips}</td>')
        rows_html.append("<tr>" + "".join(cells) + "</tr>")
    return f'<table class="dr-cal"><thead><tr>{header}</tr></thead><tbody>{"".join(rows_html)}</tbody></table>'


def week_view(schedule: pd.DataFrame, semester_week: int, today: date, semester) -> str:
    """Seven day columns for one semester week, plus the week-only items of that week."""
    start, _end = semester.week_range(semester_week)
    days = [start + timedelta(days=offset) for offset in range(7)]
    dated = schedule.dropna(subset=["date"]) if not schedule.empty else schedule
    columns = []
    for day in days:
        cards = ""
        for _, row in dated.iterrows():
            if day in _event_days(row):
                color = TYPE_COLORS.get(row["type"], INK_MUTED)
                weight = f" | {row['weight']:g}%" if pd.notna(row.get("weight")) else ""
                cards += (f'<div class="dr-weekcard" style="border-left-color:{color}"><b>'
                          f'{html.escape(str(row["item"]))}</b><small>{html.escape(str(row["course"]))} | '
                          f'{html.escape(str(row["type"]))}{weight}</small></div>')
        today_class = " dr-today" if day == today else ""
        empty = '<span class="dr-muted">No deadlines</span>' if not cards else ""
        columns.append(f'<div class="dr-weekday{today_class}"><h5>{day:%a %d %b}</h5>{cards}{empty}</div>')

    week_only = schedule[schedule["date"].isna() & (schedule["week"] == semester_week)] if not schedule.empty \
        else schedule
    band = ""
    if not week_only.empty:
        chips = "".join(_chip(row, False, "dr-weekonly") for _, row in week_only.iterrows())
        band = (f'<div class="dr-card" style="margin-top:10px;padding:12px 16px"><b style="font-size:0.85rem">'
                f'Sometime during Week {semester_week}</b> <span class="dr-muted">(the outline gives the week but '
                f'not the day)</span><div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:6px">{chips}</div>'
                f'</div>')
    return f'<div class="dr-weekview">{"".join(columns)}</div>{band}'
