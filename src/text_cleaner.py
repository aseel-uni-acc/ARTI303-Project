"""CLEAN stage: turn messy PDF text into clean, consistent text units (Member B).

PDF text is messy: words are broken across lines ("assign-\\nment"), dates are split
("November\\n19, 2026"), the same footer is repeated on every page, ligatures such as
"ﬁ" appear instead of "fi", and dates are written in many styles ("Nov. 19th").
Each cleaning step below is a small function so it can be tested on its own.

The stage also:
  * identifies the outline section of every unit (grading, schedule, policies ...), and
  * splits long paragraphs into sentences so that one sentence = one candidate.
"""

import logging
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass

from src.document_types import TextUnit

logger = logging.getLogger(__name__)

MONTH_NAMES = (r"January|February|March|April|May|June|July|August|September|October|November|December|"
               r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec")

MAX_HEADER_FOOTER_LENGTH = 120     # repeated lines longer than this are real content
MIN_PAGES_FOR_REPEAT = 2           # a line must repeat on at least this many pages
REPEATED_LINE_PAGE_SHARE = 0.5     # ... and on at least half of all pages
MAX_HEADING_LENGTH = 60
MAX_HEADING_WORDS = 8

SECTION_KEYWORDS = {
    "grading": ["grading", "grade", "assessment", "evaluation", "marks", "weight", "breakdown",
                "requirements", "course work", "coursework", "assignments", "deliverables", "exams",
                "quizzes"],
    "schedule": ["schedule", "calendar", "timeline", "important dates", "key dates", "weekly",
                 "plan", "topics", "sessions", "readings and assignments"],
    "policies": ["policy", "policies", "late", "integrity", "attendance", "plagiarism",
                 "accommodation", "collaboration", "extension", "honesty", "conduct"],
    "materials": ["textbook", "readings", "materials", "resources", "software"],
    "information": ["course information", "description", "objectives", "outcomes", "instructor",
                    "contact", "office hours", "prerequisite", "meeting times", "goals", "overview"],
}

ABBREVIATIONS = ("e.g.", "i.e.", "etc.", "approx.", "no.", "dr.", "prof.", "vs.", "fig.", "p.", "pp.", "ch.")


@dataclass
class CleaningReport:
    """Counts of what the cleaner changed (shown in the app for transparency)."""

    units_before: int = 0
    units_after: int = 0
    characters_normalised: int = 0
    words_rejoined: int = 0
    line_breaks_joined: int = 0
    repeated_lines_removed: int = 0
    dates_standardised: int = 0
    weights_standardised: int = 0
    split_dates_repaired: int = 0
    sentences_created: int = 0
    follow_up_sentences_merged: int = 0

    def as_dict(self) -> dict[str, int]:
        return dict(self.__dict__)


# --------------------------------------------------------------------------- text level

def normalise_characters(text: str) -> str:
    """Fix ligatures, special dashes/quotes and invisible characters."""
    text = unicodedata.normalize("NFKC", text)
    replacements = {"–": "-", "—": "-", "−": "-", "‘": "'", "’": "'",
                    "“": '"', "”": '"', " ": " ", "​": "", "•": "-",
                    "": "-", "\t": " "}
    for old, new in replacements.items():
        text = text.replace(old, new)
    return "".join(char for char in text if char == "\n" or unicodedata.category(char)[0] != "C")


def rejoin_hyphenated_words(text: str) -> tuple[str, int]:
    """'assign-\\nment' -> 'assignment' (only when the next part starts in lower case)."""
    return re.subn(r"(\w)-\n([a-z])", r"\1\2", text)


def join_line_breaks(text: str) -> tuple[str, int]:
    """Inside one paragraph or table cell, a line break is only a layout break."""
    count = text.count("\n")
    return re.sub(r"\s*\n\s*", " ", text), count


def standardise_dates(text: str) -> tuple[str, int]:
    """Write dates in one consistent style: 'Nov. 19th' -> 'Nov 19', '7th of October' -> '7 October'."""
    total = 0
    text, n = re.subn(rf"\b(\d{{1,2}})(?:st|nd|rd|th)(\s+(?:of\s+)?(?:{MONTH_NAMES})\b)", r"\1\2", text,
                      flags=re.IGNORECASE)
    total += n
    text, n = re.subn(rf"\b({MONTH_NAMES})\.?(\s+\d{{1,2}})(?:st|nd|rd|th)\b", r"\1\2", text, flags=re.IGNORECASE)
    total += n
    text, n = re.subn(rf"\b(\d{{1,2}})\s+of\s+({MONTH_NAMES})\b", r"\1 \2", text, flags=re.IGNORECASE)
    total += n
    text, n = re.subn(r"\b(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.(?=\s*\d)", r"\1", text,
                      flags=re.IGNORECASE)
    total += n
    text, n = re.subn(r"\bSept\b", "Sep", text, flags=re.IGNORECASE)
    total += n
    return text, total


def standardise_weights(text: str) -> tuple[str, int]:
    """'15 percent' / '15 %' -> '15%'."""
    text, first = re.subn(r"(\d+(?:\.\d+)?)\s*(?:percent|per cent|pct)\b", r"\1%", text, flags=re.IGNORECASE)
    text, second = re.subn(r"(\d)\s+%", r"\1%", text)
    return text, first + second


def normalise_whitespace(text: str) -> str:
    text = re.sub(r"[ ]{2,}", " ", text)
    text = re.sub(r"\s+([,;:])", r"\1", text)
    # A lost space between a number and the next word: "Problem Set 9Due" -> "Problem Set 9 Due"
    text = re.sub(r"(?<=\d)(?=(?:Due|due|Out|out|Posted|posted)\b)", " ", text)
    return text.strip(" -|")


def clean_text(text: str, report: CleaningReport | None = None) -> str:
    """Apply all text-level cleaning steps to one piece of text."""
    report = report or CleaningReport()
    original = text
    text = normalise_characters(text)
    report.characters_normalised += sum(1 for a, b in zip(original, text) if a != b) + abs(len(original) - len(text))
    text, count = rejoin_hyphenated_words(text)
    report.words_rejoined += count
    text, count = join_line_breaks(text)
    report.line_breaks_joined += count
    text, count = standardise_dates(text)
    report.dates_standardised += count
    text, count = standardise_weights(text)
    report.weights_standardised += count
    return normalise_whitespace(text)


# --------------------------------------------------------------------------- document level

def _repeat_key(text: str) -> str:
    """Key used to spot repeated headers/footers: page numbers are ignored."""
    return re.sub(r"\d+", "#", text.lower()).strip()


PAGE_EDGE_UNITS = 2   # headers/footers are among the first or last units of a page


def _edge_positions(units: list[TextUnit]) -> set[int]:
    """Indexes of the units at the top or bottom of each page."""
    indexes_by_page: dict[int, list[int]] = defaultdict(list)
    for index, unit in enumerate(units):
        indexes_by_page[unit.page].append(index)
    edges: set[int] = set()
    for indexes in indexes_by_page.values():
        edges.update(indexes[:PAGE_EDGE_UNITS] + indexes[-PAGE_EDGE_UNITS:])
    return edges


def remove_repeated_lines(units: list[TextUnit], page_count: int) -> tuple[list[TextUnit], int]:
    """Remove page headers, footers and page numbers.

    A line is removed when it sits at the top or bottom of a page and the same line
    (ignoring page numbers) appears there on at least half of the pages. Table rows
    are never removed, because a schedule can legitimately repeat a row.
    """
    edge_indexes = _edge_positions(units)
    pages_by_key: dict[str, set[int]] = defaultdict(set)
    for index in edge_indexes:
        unit = units[index]
        if unit.kind != "table_row" and len(unit.text) <= MAX_HEADER_FOOTER_LENGTH:
            pages_by_key[_repeat_key(unit.text)].add(unit.page)

    min_pages = max(MIN_PAGES_FOR_REPEAT, int(page_count * REPEATED_LINE_PAGE_SHARE))
    repeated_keys = {key for key, pages in pages_by_key.items() if len(pages) >= min_pages}
    page_number_pattern = re.compile(r"^(page\s*)?#(\s*(of|/)\s*#)?$|\bpage # of #$")

    kept = []
    for index, unit in enumerate(units):
        key = _repeat_key(unit.text)
        is_page_furniture = index in edge_indexes and unit.kind != "table_row" and (
            key in repeated_keys or page_number_pattern.search(key))
        if not is_page_furniture:
            kept.append(unit)
    return kept, len(units) - len(kept)


def repair_split_dates(units: list[TextUnit]) -> tuple[list[TextUnit], int]:
    """Join a unit that ends with a month name to the next unit that starts with the day.

    Example: "Assignment 2 is due on November" + "19, 2026." -> one unit.
    """
    repaired: list[TextUnit] = []
    repairs = 0
    for unit in units:
        previous = repaired[-1] if repaired else None
        if (previous is not None and previous.kind == unit.kind != "table_row"
                and re.search(rf"\b({MONTH_NAMES}|on|due|by)$", previous.text, re.IGNORECASE)
                and re.match(r"^\d{1,2}\b", unit.text)):
            previous.text = f"{previous.text} {unit.text}"
            repairs += 1
            continue
        repaired.append(unit)
    return repaired, repairs


def detect_section(text: str) -> str | None:
    """Return the section name if this text looks like a section heading, otherwise None."""
    stripped = text.strip().rstrip(":")
    words = stripped.split()
    if (not stripped or len(stripped) > MAX_HEADING_LENGTH or len(words) > MAX_HEADING_WORDS
            or stripped.endswith(".") or stripped.startswith("-") or "|" in stripped
            or "%" in stripped or re.search(r":\s*\S", stripped)
            or not re.search(r"[A-Za-z]", stripped)):
        return None  # e.g. "Homework: 15%" is a list item, not a heading
    lowered = stripped.lower()
    for section, keywords in SECTION_KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            return section
    looks_like_heading = stripped.isupper() or all(word[0].isupper() for word in words if word[0].isalpha())
    return "general" if looks_like_heading and len(words) <= 5 else None


# "Week 7", "Week 7: Recursion", "Weeks 12 and 13: Presentations"
WEEK_HEADING_PATTERN = re.compile(r"^(?:week|wk)s?\.?\s*(\d{1,2})\b(?:\s*(?:[:\-(]|and\b|&).{0,100})?$",
                                  re.IGNORECASE)
MAX_WEEK_HEADING_LENGTH = 110


def assign_sections(units: list[TextUnit]) -> list[TextUnit]:
    """Give every unit its section name and, inside a schedule, the week heading above it."""
    current_section = "general"
    current_week: int | None = None
    for unit in units:
        if unit.kind != "table_row":
            week_heading = WEEK_HEADING_PATTERN.match(unit.text)
            if week_heading and len(unit.text) <= MAX_WEEK_HEADING_LENGTH:
                current_week = int(week_heading.group(1))
                current_section = "schedule"
            else:
                heading_section = detect_section(unit.text)
                if heading_section is not None:
                    current_section = heading_section
                    # A new non-schedule section (e.g. "Grading") ends the week context;
                    # a session heading such as "Session 26" inside a week does not.
                    if heading_section not in ("schedule", "general"):
                        current_week = None
                    elif heading_section == "general" and current_week is not None:
                        current_section = "schedule"
        unit.section = current_section
        unit.week_context = current_week
    return units


# A short follow-up sentence that only gives the weight of the previous sentence,
# e.g. "Assignment 1 is due on 20/09/2026. It is worth 5%."  (simple anaphora resolution:
# "It" refers to the assessment in the sentence before).
FOLLOW_UP_PATTERN = re.compile(r"^(it|this|these|they|each|that)\b.{0,60}?\b(worth|counts?|accounts?|weighted)\b.*%",
                               re.IGNORECASE)


def merge_follow_up_sentences(units: list[TextUnit]) -> tuple[list[TextUnit], int]:
    """Attach 'It is worth 5%.' style sentences to the sentence they talk about."""
    merged: list[TextUnit] = []
    merges = 0
    for unit in units:
        previous = merged[-1] if merged else None
        if (previous is not None and unit.kind in ("sentence", "paragraph") and previous.kind != "table_row"
                and FOLLOW_UP_PATTERN.match(unit.text) and "%" not in previous.text):
            previous.text = f"{previous.text} {unit.text}"
            merges += 1
            continue
        merged.append(unit)
    return merged, merges


def split_sentences(text: str) -> list[str]:
    """Split a paragraph into sentences without breaking abbreviations such as 'e.g.'."""
    # Split after . ! ? followed by a capital letter or digit, but not after an ellipsis ("...").
    pieces = re.split(r"(?<!\.\.)(?<=[.!?])\s+(?=[A-Z0-9(\"'])", text)
    sentences: list[str] = []
    for piece in pieces:
        if sentences and sentences[-1].lower().endswith(ABBREVIATIONS):
            sentences[-1] = f"{sentences[-1]} {piece}"
        else:
            sentences.append(piece)
    return [sentence.strip() for sentence in sentences if sentence.strip()]


def clean_document_units(units: list[TextUnit], page_count: int) -> tuple[list[TextUnit], CleaningReport]:
    """Run the full CLEAN stage on the units of one document."""
    report = CleaningReport(units_before=len(units))

    cleaned: list[TextUnit] = []
    for unit in units:
        text = clean_text(unit.text, report)
        if re.search(r"[A-Za-z0-9]", text):
            header = clean_text(unit.header) if unit.header else ""
            cleaned.append(TextUnit(text=text, page=unit.page, kind=unit.kind, header=header))

    cleaned, report.repeated_lines_removed = remove_repeated_lines(cleaned, page_count)
    cleaned, report.split_dates_repaired = repair_split_dates(cleaned)
    cleaned = assign_sections(cleaned)

    sentence_units: list[TextUnit] = []
    for unit in cleaned:
        if unit.kind == "table_row":
            sentence_units.append(unit)
            continue
        sentences = split_sentences(unit.text)
        if len(sentences) > 1:
            report.sentences_created += len(sentences)
        for sentence in sentences:
            sentence_units.append(TextUnit(text=sentence, page=unit.page,
                                           kind="sentence" if len(sentences) > 1 else unit.kind,
                                           header=unit.header, section=unit.section,
                                           week_context=unit.week_context))

    sentence_units, report.follow_up_sentences_merged = merge_follow_up_sentences(sentence_units)
    report.units_after = len(sentence_units)
    logger.info("Cleaning: %d units in, %d units out, %d repeated lines removed",
                report.units_before, report.units_after, report.repeated_lines_removed)
    return sentence_units, report
