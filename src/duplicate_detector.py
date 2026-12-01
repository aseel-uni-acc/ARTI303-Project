"""Duplicate detection: the same assessment is often mentioned twice in one outline.

Example: the grading table says "Midterm Exam | 25%" and the schedule says
"Week 8 | Review | Midterm Examination". These are one assessment, so the two records
are merged into one that has both the weight (25%) and the week (8).

Two records are treated as the same assessment when:
  * they belong to the same course,
  * their normalised names are very similar (difflib similarity >= threshold),
  * they contain the same numbers ("Quiz 1" is never merged with "Quiz 2"), and
  * their weeks/dates agree, unless the name is unique (numbered, midterm, final ...),
    in which case different dates are merged but flagged as "conflicting_values".
"""

import logging
import re
from difflib import SequenceMatcher
from typing import Any

logger = logging.getLogger(__name__)

ABBREVIATIONS = [
    (r"\bp-?sets?\b", "problem set"), (r"\bps\s*(?=\d)", "problem set "), (r"\bhw\b", "homework"),
    (r"\bhomeworks\b", "homework"), (r"\bmid-?\s?term\b", "midterm"), (r"\bexamination\b", "exam"),
    (r"\bmid-?\s?semester\b", "midterm"), (r"\blab(?:oratory)?\b", "lab"), (r"\bno\.?\s*(?=\d)", ""),
    (r"#", " "), (r"\bquizzes\b", "quiz"), (r"\bexams\b", "exam"), (r"\bassignments\b", "assignment"),
    (r"\bprojects\b", "project"), (r"\bpresentations\b", "presentation"), (r"\bproblem sets\b", "problem set"),
]
FILLER_WORDS = {"the", "a", "an", "due", "of", "for", "and", "on", "in", "class", "take", "home", "takehome"}
UNIQUE_NAME_WORDS = ("midterm", "final", "proposal", "practical")
GENERIC_NAME_WORDS = {"exam", "test", "quiz", "assignment", "project", "report", "paper"}


def normalise_name(name: str) -> str:
    """'Pset #2 due' -> 'problem set 2'; 'Mid-term Examination' -> 'midterm exam'."""
    text = name.lower()
    # Durations are not part of the identity: "3-hour final exam" = "final exam".
    text = re.sub(r"\b(?:\d+(?:\.\d+)?|one|two|three|half)[\s-]?(?:hours?|hrs?|minutes?|mins?)\b", " ", text)
    for pattern, replacement in ABBREVIATIONS:
        text = re.sub(pattern, replacement, text)
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    words = [word for word in text.split() if word not in FILLER_WORDS]
    return " ".join(words)


def _numbers(text: str) -> list[str]:
    return re.findall(r"\d+", text)


def names_match(first: str, second: str, threshold: float) -> bool:
    first_key, second_key = normalise_name(first), normalise_name(second)
    if not first_key or not second_key:
        return False
    if _numbers(first_key) != _numbers(second_key):
        return False
    if first_key == second_key:
        return True
    shorter, longer = sorted((first_key, second_key), key=len)
    # "midterm" vs "midterm exam": the longer name only adds a generic word such as "exam"
    extra_words = set(longer.split()) - set(shorter.split())
    if longer.startswith(shorter) and extra_words and extra_words <= GENERIC_NAME_WORDS:
        return True
    return SequenceMatcher(None, first_key, second_key).ratio() >= threshold


def _is_unique_name(name: str) -> bool:
    key = normalise_name(name)
    return bool(_numbers(key)) or any(word in key for word in UNIQUE_NAME_WORDS)


def _time_compatible(first: dict, second: dict) -> bool:
    if first.get("date") and second.get("date"):
        return first["date"] == second["date"]
    if first.get("week") and second.get("week"):
        return first["week"] == second["week"]
    return True


def merge_records(base: dict[str, Any], other: dict[str, Any]) -> dict[str, Any]:
    """Combine two records about the same assessment. Missing values are filled in."""
    merged = dict(base)
    flags = set(base.get("flags", [])) | set(other.get("flags", []))
    for field in ("date", "end_date", "week", "weight"):
        base_value, other_value = merged.get(field), other.get(field)
        if base_value is None and other_value is not None:
            merged[field] = other_value
        elif base_value is not None and other_value is not None and base_value != other_value:
            flags.add("conflicting_values")
    if merged.get("date") or merged.get("week"):
        flags.discard("no_date_or_week")
    if len(other.get("item", "")) > len(merged.get("item", "")) and normalise_name(other["item"]).startswith(
            normalise_name(merged["item"]).split(" ")[0]):
        merged["item"] = other["item"]          # keep the more descriptive name ("Midterm Examination")
    evidence_parts = [part for part in (base.get("evidence", ""), other.get("evidence", "")) if part]
    merged["evidence"] = " || ".join(dict.fromkeys(evidence_parts))
    merged["confidence"] = max(base.get("confidence", 0), other.get("confidence", 0))
    merged["flags"] = sorted(flags)
    return merged


def remove_duplicates(records: list[dict[str, Any]], threshold: float) -> tuple[list[dict[str, Any]], int]:
    """Merge duplicate records. Returns the unique records and the number of merges."""
    unique: list[dict[str, Any]] = []
    merges = 0
    for record in records:
        for index, existing in enumerate(unique):
            if existing["course"] != record["course"]:
                continue
            if not names_match(existing["item"], record["item"], threshold):
                continue
            if _time_compatible(existing, record) or _is_unique_name(record["item"]):
                unique[index] = merge_records(existing, record)
                merges += 1
                break
        else:
            unique.append(dict(record))
    logger.info("Duplicate detection: %d records -> %d (%d merged)", len(records), len(unique), merges)
    return unique, merges
