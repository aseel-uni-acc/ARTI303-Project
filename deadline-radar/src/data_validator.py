"""VALIDATE stage for extracted records: every record must fit the shared Assessment schema.

Pydantic checks types and ranges (weight 0-100, week 1-60, end date after start date).
Records that fail are not silently dropped: the problem is reported to the student.
"""

import logging
from typing import Any

import pandas as pd
from pydantic import ValidationError

from models.assessment import RECORD_COLUMNS, Assessment

logger = logging.getLogger(__name__)

WEIGHT_TOTAL_TOLERANCE = 0.5   # percentage points allowed for rounding


def validate_records(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Validate records with Pydantic. Returns (valid records, problem messages)."""
    valid: list[dict[str, Any]] = []
    problems: list[str] = []
    for record in records:
        try:
            assessment = Assessment(**record)
        except ValidationError as error:
            details = "; ".join(f"{'.'.join(str(p) for p in issue['loc'])}: {issue['msg']}"
                                for issue in error.errors())
            problems.append(f"{record.get('course', '?')} - {record.get('item', '?')}: {details}")
            logger.warning("Invalid record skipped: %s", details)
            continue
        valid.append(assessment.model_dump(mode="python"))
    return valid, problems


def records_to_dataframe(records: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert records to a DataFrame with the agreed column order and data types."""
    frame = pd.DataFrame(records, columns=RECORD_COLUMNS)
    if frame.empty:
        return frame
    frame["type"] = frame["type"].map(lambda value: getattr(value, "value", value))
    frame["date_precision"] = frame["date_precision"].map(lambda value: getattr(value, "value", value))
    frame["origin"] = frame["origin"].map(lambda value: getattr(value, "value", value))
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["end_date"] = pd.to_datetime(frame["end_date"], errors="coerce")
    frame["week"] = pd.to_numeric(frame["week"], errors="coerce").astype("Int64")
    frame["weight"] = pd.to_numeric(frame["weight"], errors="coerce")
    frame["flags"] = frame["flags"].map(lambda value: value if isinstance(value, list) else [])
    return frame


def check_course_weights(frame: pd.DataFrame) -> list[str]:
    """Explain courses whose known weights do not add up to 100% (informational only)."""
    messages = []
    if frame.empty:
        return messages
    for course, group in frame.groupby("course"):
        total = group["weight"].dropna().sum()
        if total == 0:
            messages.append(f"{course}: no weights were found in the outline.")
        elif total > 100 + WEIGHT_TOTAL_TOLERANCE:
            messages.append(f"{course}: weights add up to {total:g}%. Some items are probably parts of a "
                            "category (for example 'Quizzes 20%' and 'Quiz 1'); please check.")
        elif total < 100 - WEIGHT_TOTAL_TOLERANCE:
            messages.append(f"{course}: known weights add up to {total:g}%; some weights are not stated.")
    return messages
