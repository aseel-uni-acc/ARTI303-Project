"""TRANSFORM stage for time information: find, normalise and convert dates and weeks.

Main ideas (Members C and D):
  * Dates are found with regular expressions for the common styles
    ("November 19, 2026", "19 Nov 2026", "19/11/2026", "2026-11-19", "Dec 14-18").
  * Every date is converted to a real Python date (ISO format YYYY-MM-DD).
  * The words just before a date tell us its role: "due on" (deadline),
    "released on" (announcement) or "last updated" (publication date).
    Only deadline dates are used for assessments.
  * Week numbers ("Week 7") are converted to the real date range of that week
    using the semester start date from the configuration.
  * Nothing is invented: a missing year is only filled in from the semester and the
    record is flagged; "TBA" stays unknown; an ambiguous 05/10 date is flagged.
"""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9, "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
MONTH_PATTERN = r"(?:january|february|march|april|may|june|july|august|september|october|november|december|" \
                r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
WEEKDAY_PATTERN = r"(?:(?:mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?\.?,?\s+)?"
DAYS_IN_WEEK = 7
SEMESTER_MARGIN_DAYS = 45          # dates this far outside the semester are still accepted
CONTEXT_CHARACTERS = 45            # how far before a date we look for words like "due"
WORD_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
                "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18}

PUBLICATION_CUES = ("updated", "revised", "published", "issued", "version", "prepared", "printed",
                    "effective", "approved", "dated", "document date")
ANNOUNCEMENT_CUES = ("released", "release", "posted", "announced", "assigned", "handed out",
                     "available", "distributed", "out on", "opens", "given out", "published on")
# Words such as "on" or "by" are not listed: a date without any cue is treated as a
# deadline anyway, and "released on" must still count as an announcement.
DEADLINE_CUES = ("due", "deadline", "submit", "submission", "held", "takes place", "take place",
                 "exam", "quiz", "presentation", "test", "scheduled")

TBA_PATTERN = re.compile(r"\b(tba|tbd|to be (?:announced|determined|confirmed|scheduled))\b", re.IGNORECASE)


@dataclass
class DateMatch:
    """A date found in a piece of text."""

    start_date: date
    end_date: date | None
    raw_text: str
    position: int
    role: str = "deadline"                  # deadline, announcement or publication
    flags: list[str] = field(default_factory=list)


@dataclass
class SemesterCalendar:
    """Semester information needed to turn weeks into dates and to guess missing years."""

    start_date: date
    total_weeks: int
    date_order: str = "DMY"

    @property
    def end_date(self) -> date:
        return self.start_date + timedelta(days=self.total_weeks * DAYS_IN_WEEK - 1)

    @classmethod
    def from_config(cls, config: dict) -> "SemesterCalendar":
        semester = config["semester"]
        start = semester["start_date"]
        start = start if isinstance(start, date) else date.fromisoformat(str(start))
        return cls(start_date=start, total_weeks=int(semester["total_weeks"]),
                   date_order=str(semester.get("date_order", "DMY")).upper())

    def week_of(self, day: date) -> int | None:
        """Semester week number of a date (1 = first week). None if before the semester."""
        offset_days = (day - self.start_date).days
        if offset_days < 0:
            return None
        return offset_days // DAYS_IN_WEEK + 1

    def week_range(self, week: int) -> tuple[date, date]:
        """First and last day of a semester week (used for 'Week 7' items, no day is invented)."""
        first_day = self.start_date + timedelta(days=(week - 1) * DAYS_IN_WEEK)
        return first_day, first_day + timedelta(days=DAYS_IN_WEEK - 1)

    def infer_year(self, month: int, day: int) -> int:
        """Choose the year that puts a day/month inside (or closest to) the semester."""
        candidates = []
        for year in (self.start_date.year - 1, self.start_date.year, self.start_date.year + 1):
            try:
                candidate = date(year, month, day)
            except ValueError:
                continue
            distance = 0
            if candidate < self.start_date:
                distance = (self.start_date - candidate).days
            elif candidate > self.end_date:
                distance = (candidate - self.end_date).days
            candidates.append((distance, candidate.year))
        if not candidates:
            raise ValueError("invalid day/month")
        return min(candidates)[1]


# ------------------------------------------------------------------------------- patterns

_YEAR = r"(?P<year>\d{4})"
_PATTERNS = [
    # 2026-11-19 (ISO)
    ("iso", re.compile(r"\b(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})\b")),
    # Dec 14-18, 2026  /  December 14 - December 18 2026  /  Dec 14 to 18
    ("month_day_range", re.compile(
        rf"\b{WEEKDAY_PATTERN}(?P<month>{MONTH_PATTERN})\s+(?P<day>\d{{1,2}})\s*(?:-|to|until)\s*"
        rf"(?:(?P<month2>{MONTH_PATTERN})\s+)?(?P<day2>\d{{1,2}})(?:,?\s+{_YEAR})?\b", re.IGNORECASE)),
    # 14-18 December 2026
    ("day_month_range", re.compile(
        rf"\b(?P<day>\d{{1,2}})\s*(?:-|to)\s*(?P<day2>\d{{1,2}})\s+(?P<month>{MONTH_PATTERN})(?:,?\s+{_YEAR})?\b",
        re.IGNORECASE)),
    # Thursday, November 19, 2026  /  Nov 19  /  November 19th 2026
    ("month_day", re.compile(
        rf"\b{WEEKDAY_PATTERN}(?P<month>{MONTH_PATTERN})\s+(?P<day>\d{{1,2}})(?!\s*%|\d|:\d)(?:,?\s+{_YEAR})?\b",
        re.IGNORECASE)),
    # 19 November 2026  /  Sunday 19 Nov
    ("day_month", re.compile(
        rf"\b{WEEKDAY_PATTERN}(?P<day>\d{{1,2}})\s+(?P<month>{MONTH_PATTERN})\b(?:,?\s+{_YEAR})?", re.IGNORECASE)),
    # 19/11/2026, 19-11-2026, 19.11.26, 19/11
    ("numeric", re.compile(
        r"(?<![\d/.\-])(?P<first>\d{1,2})[/.\-](?P<second>\d{1,2})(?:[/.\-](?P<year>\d{4}|\d{2}))?(?![\d/\-%]|\.\d)")),
]


def find_dates(text: str, semester: SemesterCalendar) -> list[DateMatch]:
    """Find every date in a text and convert it to a real date. Overlapping matches are skipped."""
    matches: list[DateMatch] = []
    used_spans: list[tuple[int, int]] = []

    for pattern_name, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            span = match.span()
            if any(span[0] < used_end and used_start < span[1] for used_start, used_end in used_spans):
                continue
            try:
                found = _convert_match(pattern_name, match, semester)
            except ValueError:
                continue  # e.g. 31 February, or a fraction like 3/4 that is not a date
            if found is None:
                continue
            found.role = classify_date_role(text, span[0])
            matches.append(found)
            used_spans.append(span)

    return sorted(matches, key=lambda item: item.position)


def _convert_match(pattern_name: str, match: re.Match, semester: SemesterCalendar) -> DateMatch | None:
    parts = match.groupdict()
    flags: list[str] = []
    end: date | None = None

    if pattern_name == "numeric":
        first, second = int(parts["first"]), int(parts["second"])
        if parts["year"] is None and not _looks_like_short_date(first, second):
            return None
        if semester.date_order == "MDY":
            month, day = first, second
        else:
            day, month = first, second
        if first <= 12 and second <= 12 and first != second:
            flags.append("ambiguous_day_month")
        year = parts["year"]
        if year is None:
            year_value = semester.infer_year(month, day)
            flags.append("year_inferred")
        else:
            year_value = int(year) + 2000 if len(year) == 2 else int(year)
        start = date(year_value, month, day)
    else:
        month = MONTHS[parts["month"].lower()] if parts.get("month") and not parts["month"].isdigit() \
            else int(parts["month"])
        day = int(parts["day"])
        if parts.get("year"):
            year_value = int(parts["year"])
        else:
            year_value = semester.infer_year(month, day)
            flags.append("year_inferred")
        start = date(year_value, month, day)
        if parts.get("day2"):
            month2 = MONTHS[parts["month2"].lower()] if parts.get("month2") else month
            end_year = year_value + 1 if month2 < month else year_value
            end = date(end_year, month2, int(parts["day2"]))
            if end <= start:
                end = None

    if not _within_semester_window(start, semester):
        flags.append("date_outside_semester")
    return DateMatch(start_date=start, end_date=end, raw_text=match.group(0).strip(),
                     position=match.start(), flags=flags)


def _looks_like_short_date(first: int, second: int) -> bool:
    """'19/11' is a date, but '3/4' or '1/2' (fractions) usually are not."""
    return first > 12 or second > 12 or (first >= 1 and second >= 1 and first + second > 8)


def _within_semester_window(day: date, semester: SemesterCalendar) -> bool:
    margin = timedelta(days=SEMESTER_MARGIN_DAYS)
    return semester.start_date - margin <= day <= semester.end_date + margin


def classify_date_role(text: str, date_position: int) -> str:
    """Decide whether a date is a deadline, an announcement date or a publication date.

    Only the nearest words before the date are used, e.g.
      "Released on Oct 1, due on Oct 8" -> Oct 1 = announcement, Oct 8 = deadline.
    """
    context = text[max(0, date_position - CONTEXT_CHARACTERS):date_position].lower()
    # Only look at the words after the previous date / separator.
    context = re.split(r"[;|,]|\band\b", context)[-1]
    last_positions = {
        "publication": max((context.rfind(cue) for cue in PUBLICATION_CUES), default=-1),
        "announcement": max((context.rfind(cue) for cue in ANNOUNCEMENT_CUES), default=-1),
        "deadline": max((_find_word(context, cue) for cue in DEADLINE_CUES), default=-1),
    }
    best_role, best_position = max(last_positions.items(), key=lambda item: item[1])
    return best_role if best_position >= 0 else "deadline"


def _find_word(text: str, word: str) -> int:
    match = None
    for match in re.finditer(rf"\b{re.escape(word)}\b", text):
        pass
    return match.start() if match else -1


def choose_deadline(dates: list[DateMatch]) -> tuple[DateMatch | None, list[str]]:
    """Pick the date that is the deadline. Announcement/publication dates are ignored."""
    deadline_dates = [item for item in dates if item.role == "deadline"]
    flags: list[str] = []
    if not deadline_dates:
        return None, flags
    if len({(item.start_date, item.end_date) for item in deadline_dates}) > 1:
        flags.append("multiple_dates")
    # When several deadline dates exist, the last one is usually the final due date
    # ("Draft on Oct 2, final version due on Oct 16").
    chosen = deadline_dates[-1]
    return chosen, flags + chosen.flags


# ---------------------------------------------------------------------------- weeks

_WEEK_PATTERN = re.compile(
    r"\b(?:week|wk)s?\.?\s*#?\s*(?P<week>\d{1,2}|" + "|".join(WORD_NUMBERS) + r")"
    r"(?:\s*(?:-|to|and|&)\s*(?P<week2>\d{1,2}))?\b", re.IGNORECASE)


ORDINAL_WORDS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
                 "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13,
                 "fourteenth": 14, "fifteenth": 15, "sixteenth": 16}
# "the ninth week", "in the 9th week of class"
_ORDINAL_WEEK_PATTERN = re.compile(
    r"\b(?P<ordinal>" + "|".join(ORDINAL_WORDS) + r"|\d{1,2}(?:st|nd|rd|th))\s+week\b", re.IGNORECASE)


def find_weeks(text: str) -> list[tuple[int, int]]:
    """Return (week number, position) for every week reference ('Week 7', 'ninth week')."""
    weeks = []
    for match in _WEEK_PATTERN.finditer(text):
        value = match.group("week").lower()
        number = WORD_NUMBERS.get(value) or int(value)
        weeks.append((number, match.start()))
    for match in _ORDINAL_WEEK_PATTERN.finditer(text):
        ordinal = match.group("ordinal").lower()
        number = ORDINAL_WORDS.get(ordinal) or int(re.sub(r"\D", "", ordinal))
        weeks.append((number, match.start()))
    return sorted(weeks, key=lambda item: item[1])


def week_from_table_row(row_text: str, header: str) -> int | None:
    """In a table with a 'Week' column, read the week number from that column of the row."""
    if not header:
        return None
    header_cells = [cell.strip() for cell in header.split("|")]
    week_columns = [index for index, cell in enumerate(header_cells)
                    if re.match(r"^(week|wk)\b", cell, re.IGNORECASE)]
    if not week_columns:
        return None
    row_cells = [cell.strip() for cell in row_text.split("|")]
    column = week_columns[0]
    if column >= len(row_cells):
        return None
    match = re.match(r"^(?:week\s*)?(\d{1,2})$", row_cells[column], re.IGNORECASE)
    return int(match.group(1)) if match else None


def is_tba(text: str) -> bool:
    return bool(TBA_PATTERN.search(text))


# ---------------------------------------------------------------------------- weights

_WEIGHT_PATTERN = re.compile(r"(?<![\d.])(?P<value>\d{1,3}(?:\.\d+)?)\s*%")


def find_weights(text: str) -> list[tuple[float, int]]:
    """Return (percentage, position) for every percentage in the text."""
    return [(float(match.group("value")), match.start()) for match in _WEIGHT_PATTERN.finditer(text)]
