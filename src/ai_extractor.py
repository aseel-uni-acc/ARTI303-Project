"""AI EXTRACTION stage: turn clean text units into structured assessment records (Member C).

For every text unit (sentence or table row) of a course outline:

  1. The trained detector gives the probability that the unit describes an assessment.
  2. Units above the threshold are split when they mention several assessments
     ("Quiz 1 is in Week 4 and Quiz 2 in Week 9").
  3. For every part:
       - the type classifier predicts the assessment type,
       - the name is read from the text ("Quiz 2", "Final project report"),
       - dates, weeks and weights are found with the date_processor functions,
       - release-only mentions ("Pset 4 released") are skipped: they are not deadlines.
  4. Each record gets a confidence score and flags that explain any doubt.

Nothing is invented: a value that is not written in the outline stays empty.
"""

import logging
import re
import uuid
from typing import Any

from models.assessment import RecordOrigin
from src.ai_model import AssessmentModel, preprocess_text
from src.date_processor import (SemesterCalendar, choose_deadline, find_dates, find_weeks, find_weights,
                                is_tba, week_from_table_row)
from src.document_types import TextUnit

logger = logging.getLogger(__name__)

MAX_NAME_WORDS = 8
MAX_WEIGHT = 100.0

# Words that name an assessment. Longer phrases come first so that
# "final project report" is preferred over "project".
_ASSESSMENT_WORDS = [
    r"final\s+(?:project\s+)?report", r"project\s+proposal", r"final\s+project", r"final\s+portfolio",
    r"final\s+(?:exam(?:ination)?|quiz|test|paper|essay|presentation)s?",
    r"mid-?\s?term\s+(?:exam(?:ination)?|quiz|test)s?", r"mid-?\s?semester\s+(?:exam(?:ination)?|test)s?",
    r"mid-?\s?terms?", r"practical\s+(?:exam(?:ination)?|test)s?", r"practicals?",
    r"lab(?:oratory)?\s+(?:report|test|exam|quiz|assignment)", r"problem\s+sets?", r"p-?sets?",
    r"home\s?works?", r"hw", r"assignments?", r"quiz(?:zes)?", r"exam(?:ination)?s?", r"tests?",
    r"projects?", r"presentations?", r"essays?", r"papers?", r"reports?", r"labs?", r"proposal",
    r"portfolio", r"critiques?", r"hands-?\s?ons?", r"responses?", r"posts?", r"journals?", r"drafts?",
    r"participation", r"attendance", r"milestones?", r"demos?", r"seminars?", r"workshops?",
    r"peer\s+reviews?", r"analysis", r"exercises?", r"annotations?", r"worksheets?", r"case\s+stud(?:y|ies)",
    r"check-?\s?ins?", r"reflections?", r"discussions?", r"evaluations?", r"logs?",
]
# Words that also appear in lecture topics ("Scene Analysis", "Exercises in class"), so they
# count less when choosing which table cell holds the assessment name.
WEAK_WORDS = ("analysis", "exercise", "response", "post", "draft", "workshop", "seminar", "demo", "paper",
              "report", "journal", "milestone", "critique", "annotation", "discussion", "reflection", "evaluation",
              "log", "case stud", "worksheet", "check")
# Optional number after the name: "Quiz 2", "Exam #1", "Problem Set IV", "Project P1".
# A number followed by "%" is a weight, not part of the name ("Final Exam 40%").
_NUMBER_PART = r"(?:\s*(?:#|no\.?|number)?\s*(?:\d{1,2}(?![\d%])|[ivx]{1,4}\b|p\d\b))?"
MENTION_PATTERN = re.compile(r"\b(?:" + "|".join(_ASSESSMENT_WORDS) + r")\b" + _NUMBER_PART, re.IGNORECASE)
# Generic labels in front of a colon: "Assignment due: Final Essay", "Session 13: Midterm", "Exams: ..."
GENERIC_PREFIX = re.compile(r"^(?:(?:assignments?|assessments?|deliverables?|exams?|quizzes|tests?|homework)"
                            r"(?:\s+due)?|(?:session|lecture|lec|class|week|day|ses|recitation|tutorial)\s*#?\s*"
                            r"\d{1,2}|due)$", re.IGNORECASE)
MAX_SHORT_NAME_WORDS = 4
MENTION_SEARCH_WORDS = 6

RELEASE_WORDS = re.compile(r"\b(released?|posted|assigned|out|handed out|available|distributed|returned|"
                           r"opens?|feedback)\b", re.IGNORECASE)
DEADLINE_WORDS = re.compile(r"\b(due|deadline|submit(?:ted)?|submission|held|takes? place|exam|quiz|test|"
                            r"presentations?|worth|counts?|accounts?)\b|%", re.IGNORECASE)
LEADING_FILLER = re.compile(r"^(?:there\s+(?:will\s+be|is|are)\s+|(?:the|a|an|one|two|three|four|five|six|seven|"
                            r"eight|nine|ten|each|all|our|your)\s+|\d{1,2}\s+(?=[a-z]))+", re.IGNORECASE)
NAME_STOP = re.compile(r"\s(?:is|are|will|must|should|may|takes?\s+place|held|due|worth|accounts?|counts?|on|by|"
                       r"during|in\s+week|submitted|scheduled|has|have)\b|[:(\[;,]|\s-\s|\s@|\d+(?:\.\d+)?%",
                       re.IGNORECASE)
EACH_PATTERN = re.compile(r"\beach\b|\bper\s+(?:quiz|assignment)\b", re.IGNORECASE)

REVIEW_FLAGS = {"ambiguous_day_month", "multiple_dates", "date_tba", "weight_out_of_range",
                "week_date_mismatch", "date_outside_semester", "conflicting_values"}
FLAG_DESCRIPTIONS = {
    "ambiguous_day_month": "Date like 05/10 could be read two ways; read using the configured day/month order",
    "year_inferred": "Year not written; taken from the semester",
    "multiple_dates": "Several possible deadline dates; the last one was used",
    "date_tba": "Date is TBA / to be announced",
    "weight_out_of_range": "A percentage above 100% was ignored",
    "week_date_mismatch": "Week number and date do not match the semester calendar",
    "date_outside_semester": "Date falls outside the configured semester",
    "conflicting_values": "Different values were found for the same assessment",
    "no_date_or_week": "No date or week found in the outline",
    "low_confidence": "The AI is not confident about this record",
}


# ---------------------------------------------------------------------------- splitting

def find_mentions(text: str) -> list[re.Match]:
    """All assessment-name mentions in a text, without overlaps."""
    return list(MENTION_PATTERN.finditer(text))


def _has_number(mention_text: str) -> bool:
    return bool(re.search(r"(\d|#|\b[ivx]{1,4}$|\bp\d)", mention_text, re.IGNORECASE))


def split_into_parts(text: str) -> list[str]:
    """Split a unit that mentions several assessments into one part per assessment.

    The text is only split when it clearly talks about different items: numbered names
    ("Quiz 1 ... Quiz 2") or several mentions that each carry their own date/week/weight.
    """
    # "each quiz is worth 5%" refers back to the quizzes already named, so it is not a new item.
    mentions = [mention for mention in find_mentions(text)
                if not re.search(r"\b(?:each|every|per|all|both|these|those|the other)\s+$",
                                 text[:mention.start()], re.IGNORECASE)]
    if len(mentions) < 2:
        return [text]

    boundaries = [mention.start() for mention in mentions]
    parts = [text[start:end].strip() for start, end in zip(boundaries, boundaries[1:] + [len(text)])]
    parts[0] = text[:boundaries[1]].strip()        # keep words before the first mention

    numbered_names = {re.sub(r"\s+", " ", m.group(0).lower()) for m in mentions if _has_number(m.group(0))}
    has_details = [bool(find_weights(part) or _has_time_reference(part)) for part in parts]
    if len(numbered_names) < 2 and sum(has_details) < 2:
        return [text]
    # Drop context parts such as "The course project has two parts: the" - no number, no details,
    # no deadline word - when the other parts carry the information.
    kept = [part for part, details, mention in zip(parts, has_details, mentions)
            if part and (details or _has_number(mention.group(0)) or re.search(r"\bdue\b", part, re.IGNORECASE))]
    return kept or [text]


def _has_time_reference(text: str) -> bool:
    return bool(find_weeks(text)) or bool(re.search(r"\d{1,2}[/.\-]\d{1,2}|\b(?:jan|feb|mar|apr|may|jun|jul|aug|"
                                                    r"sep|oct|nov|dec)[a-z]*\.?\s+\d", text, re.IGNORECASE))


def is_release_only(part: str) -> bool:
    """'Pset 4 released' or 'Assignment 2 out' announce work; they are not deadlines."""
    without_release = RELEASE_WORDS.sub(" ", part)
    mentions_deadline = bool(DEADLINE_WORDS.search(without_release.replace(_first_mention(part), "")))
    return bool(RELEASE_WORDS.search(part)) and not mentions_deadline


def _first_mention(text: str) -> str:
    match = MENTION_PATTERN.search(text)
    return match.group(0) if match else ""


# ---------------------------------------------------------------------------- names

def extract_name(part: str, unit: TextUnit) -> str:
    """Read the assessment name from a text part.

    Rules, in order:
      1. In a table row, use the cell that names the assessment (not the topic or week cell).
      2. Skip a generic label before a colon ("Assignment due: Final Essay" -> "Final Essay").
      3. Take the words before the first verb / bracket / percentage ("Quiz 1 will be held ..." -> "Quiz 1"),
         without filler words ("There will be a midterm exam" -> "midterm exam").
      4. If that is still long, keep only the assessment words ("Best four of five problem set grades" -> "problem set").
    """
    text = part
    if unit.kind == "table_row":
        cells = [cell.strip() for cell in part.split("|") if cell.strip()]
        text = _best_name_cell(cells) or part

    if ":" in text:
        prefix, rest = text.split(":", 1)
        if GENERIC_PREFIX.match(prefix.strip()) and MENTION_PATTERN.search(rest):
            text = rest.strip()

    text = LEADING_FILLER.sub("", text.strip())
    candidate = NAME_STOP.split(text, maxsplit=1)[0].strip(" -.:;")
    candidate = LEADING_FILLER.sub("", candidate).strip(" -.:;")
    mentions = list(MENTION_PATTERN.finditer(candidate))

    names_before_colon = bool(re.match(rf"{re.escape(candidate)}\s*:", text)) if candidate else False
    if candidate and not mentions and names_before_colon and len(candidate.split()) <= MAX_SHORT_NAME_WORDS \
            and candidate[:1].isupper():
        pass  # "Instructions manual: draft due ..." - a short capitalised label before a colon is the name
    elif not candidate or not mentions:
        mention = _first_mention(text)
        candidate = mention or " ".join(text.split()[:MAX_NAME_WORDS])
    elif len(candidate.split()) > MAX_SHORT_NAME_WORDS and not _looks_like_title(candidate):
        candidate = _shorten_name(candidate, mentions)

    candidate = re.sub(r"\b(\w+)\s+\1\b", r"\1", candidate, flags=re.IGNORECASE)   # "Exam Exam #3" -> "Exam #3"
    candidate = re.sub(r"\s+", " ", candidate).strip(" -.:;'\"()")
    return candidate[:1].upper() + candidate[1:] if candidate else "Unnamed assessment"


def _looks_like_title(candidate: str) -> bool:
    """'Reading Response Posts and Annotations' is a title (capitalised words), so it is kept whole."""
    words = [word for word in candidate.split() if word.lower() not in {"and", "of", "the", "for", "on", "in", "to"}]
    return len(words) <= MAX_NAME_WORDS - 1 and all(word[:1].isupper() or word[:1].isdigit() for word in words)


def _shorten_name(candidate: str, mentions: list[re.Match]) -> str:
    """Cut a long name after the last assessment word in its first few words."""
    words_before = [len(candidate[:match.end()].split()) for match in mentions]
    early = [count for count in words_before if count <= MENTION_SEARCH_WORDS]
    if early and max(early) <= MAX_SHORT_NAME_WORDS:
        return " ".join(candidate.split()[:max(early)])
    return mentions[0].group(0)


def _mention_strength(text: str) -> int:
    """3 = numbered name ('Quiz 2'), 2 = clear name ('Final Exam'), 1 = weak word ('Analysis'), 0 = none."""
    strength = 0
    for match in MENTION_PATTERN.finditer(text):
        word = match.group(0).lower()
        if _has_number(match.group(0)):
            strength = max(strength, 3)
        elif word.startswith(WEAK_WORDS):
            strength = max(strength, 1)
        else:
            strength = max(strength, 2)
    return strength


def _best_name_cell(cells: list[str]) -> str:
    """In a table row, choose the cell that names the assessment.

    Number, week and percentage cells are skipped. The strongest mention wins; on a tie the
    later cell wins, because schedules usually put the assessment column after the topic.
    """
    best_cell, best_strength = "", -1
    for cell in cells:
        if re.fullmatch(r"(?:week\s*)?[\dIVXLivxl\-\s.]+|\d+(?:\.\d+)?\s*%.*|q\d|l\d+|r\d+|lec\s*\d+", cell,
                        re.IGNORECASE):
            continue
        strength = _mention_strength(cell)
        if strength >= best_strength and (strength > 0 or best_strength < 0):
            best_cell, best_strength = cell, strength
    return best_cell or (cells[0] if cells else "")


# ---------------------------------------------------------------------------- one part

def _pick_weight(part: str, flags: list[str]) -> float | None:
    for value, _position in find_weights(part):
        if 0 < value <= MAX_WEIGHT:
            return value
        flags.append("weight_out_of_range")
    return None


def build_record(part: str, unit: TextUnit, detection_probability: float, predicted_type: str,
                 type_probability: float, course: str, source_file: str,
                 semester: SemesterCalendar) -> dict[str, Any]:
    """Create one assessment record (a plain dict) from one text part."""
    flags: list[str] = []

    dates = find_dates(part, semester)
    deadline, date_flags = choose_deadline(dates)
    flags.extend(date_flags)
    start_date = deadline.start_date if deadline else None
    end_date = deadline.end_date if deadline else None
    if is_tba(part) and not deadline:
        flags.append("date_tba")

    week = None
    week_matches = find_weeks(part)
    if week_matches:
        week = week_matches[0][0]
    if week is None:
        week = week_from_table_row(unit.text, unit.header)
    if week is None and unit.week_context:
        week = unit.week_context
    if start_date is not None:
        date_week = semester.week_of(start_date)
        if week is None:
            week = date_week
        elif date_week is not None and date_week != week:
            flags.append("week_date_mismatch")
    if week is not None and not (1 <= week <= 60):
        week = None

    weight = _pick_weight(part, flags)
    if start_date is None and week is None:
        flags.append("no_date_or_week")

    confidence = round((detection_probability + type_probability) / 2, 2)
    return {
        "record_id": uuid.uuid4().hex[:10],
        "course": course,
        "item": extract_name(part, unit),
        "type": predicted_type,
        "date": start_date,
        "end_date": end_date,
        "week": week,
        "weight": weight,
        "description": "",
        "evidence": unit.text,
        "source_file": source_file,
        "page": unit.page,
        "confidence": confidence,
        "flags": sorted(set(flags)),
        "needs_review": False,          # decided after duplicates are merged
        "confirmed": False,
        "origin": RecordOrigin.AI.value,
    }


def _share_each_weight(records: list[dict], part_texts: list[str]) -> None:
    """'Quiz 1 in Week 4 and Quiz 2 in Week 9; each is worth 5%' -> both quizzes get 5%."""
    shared_weight = None
    for record, text in zip(records, part_texts):
        if record["weight"] is not None and EACH_PATTERN.search(text):
            shared_weight = record["weight"]
    if shared_weight is not None:
        for record in records:
            if record["weight"] is None:
                record["weight"] = shared_weight


# ---------------------------------------------------------------------------- document

def extract_assessments(units: list[TextUnit], model: AssessmentModel, course: str, source_file: str,
                        semester: SemesterCalendar, detection_threshold: float) -> list[dict[str, Any]]:
    """Run detection + extraction on all units of one document."""
    if not units:
        return []
    model_inputs = [preprocess_text(unit.text, unit.section, unit.kind) for unit in units]
    probabilities = model.detection_probabilities(model_inputs)

    records: list[dict[str, Any]] = []
    for unit, probability in zip(units, probabilities):
        if probability < detection_threshold:
            continue
        parts = [part for part in split_into_parts(unit.text) if not is_release_only(part)]
        # Keep parts that name an assessment (or table rows with a weight, e.g. "Hands-ons | 5%").
        parts = [part for part in parts
                 if MENTION_PATTERN.search(part) or (unit.kind == "table_row" and find_weights(part))]
        if not parts:
            continue
        type_inputs = [preprocess_text(part, unit.section, unit.kind) for part in parts]
        type_predictions = model.predict_types(type_inputs)
        unit_records = [build_record(part, unit, float(probability), predicted_type, type_probability,
                                     course, source_file, semester)
                        for part, (predicted_type, type_probability) in zip(parts, type_predictions)]
        _share_each_weight(unit_records, parts)
        records.extend(unit_records)

    logger.info("%s: %d candidate records from %d units", source_file, len(records), len(units))
    return records


def finalise_review_flags(records: list[dict[str, Any]], review_threshold: float) -> list[dict[str, Any]]:
    """Mark records that a student should check (low confidence or ambiguous values)."""
    for record in records:
        flags = set(record.get("flags", []))
        if record["confidence"] < review_threshold:
            flags.add("low_confidence")
        record["flags"] = sorted(flags)
        record["needs_review"] = bool(flags & (REVIEW_FLAGS | {"low_confidence"}))
    return records


def describe_flags(flags: list[str]) -> str:
    """Human-readable explanation of a record's flags."""
    return "; ".join(FLAG_DESCRIPTIONS.get(flag, flag) for flag in flags)
