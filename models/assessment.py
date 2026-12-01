"""The shared assessment record used by every part of Deadline Radar.

The team agreed on one table format so that every member could build at the same
time: course, item, type, date, week, weight (+ supporting fields). Pydantic checks
every record, so a wrong value (for example a weight of 140%) is caught early.
"""

import datetime as dt
from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_WEEK_NUMBER = 60          # no semester is longer than this
MAX_WEIGHT_PERCENT = 100.0


class AssessmentType(str, Enum):
    QUIZ = "Quiz"
    ASSIGNMENT = "Assignment"
    PROJECT = "Project"
    MIDTERM = "Midterm Exam"
    FINAL = "Final Exam"
    PRACTICAL = "Practical Exam"
    LAB = "Lab Assessment"
    PRESENTATION = "Presentation"
    COURSEWORK = "Coursework"
    OTHER = "Other"


EXAM_TYPES = {AssessmentType.MIDTERM.value, AssessmentType.FINAL.value, AssessmentType.PRACTICAL.value}
ASSESSMENT_TYPE_VALUES = [item.value for item in AssessmentType]


class DatePrecision(str, Enum):
    EXACT = "Exact date"
    RANGE = "Date range"
    WEEK = "Week only"
    UNKNOWN = "Unknown"


class RecordOrigin(str, Enum):
    AI = "AI extracted"
    AI_CORRECTED = "AI, corrected by user"
    MANUAL = "Added manually"


class Assessment(BaseModel):
    """One graded item (quiz, assignment, exam ...) taken from a course outline."""

    record_id: str
    course: str = Field(min_length=1)
    item: str = Field(min_length=1, description="Assessment name, e.g. 'Quiz 2'")
    type: AssessmentType = AssessmentType.OTHER
    date: dt.date | None = None
    end_date: dt.date | None = None
    week: int | None = Field(default=None, ge=1, le=MAX_WEEK_NUMBER)
    weight: float | None = Field(default=None, ge=0, le=MAX_WEIGHT_PERCENT)
    date_precision: DatePrecision = DatePrecision.UNKNOWN
    description: str = ""
    evidence: str = ""
    source_file: str = ""
    page: int | None = None
    confidence: float = Field(default=1.0, ge=0, le=1)
    flags: list[str] = Field(default_factory=list)
    needs_review: bool = False
    confirmed: bool = False
    origin: RecordOrigin = RecordOrigin.AI

    @field_validator("course", "item")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = " ".join(str(value).split())
        if not value:
            raise ValueError("must not be empty")
        return value

    @model_validator(mode="after")
    def check_dates(self) -> "Assessment":
        if self.end_date and self.date and self.end_date < self.date:
            raise ValueError("end date is before the start date")
        if self.end_date and not self.date:
            raise ValueError("end date given without a start date")
        # Keep the precision consistent with the values that are actually present.
        if self.date and self.end_date and self.end_date != self.date:
            self.date_precision = DatePrecision.RANGE
        elif self.date:
            self.date_precision = DatePrecision.EXACT
        elif self.week:
            self.date_precision = DatePrecision.WEEK
        else:
            self.date_precision = DatePrecision.UNKNOWN
        return self


# Column order used for tables and CSV exports.
RECORD_COLUMNS = [
    "record_id", "course", "item", "type", "date", "end_date", "week", "weight",
    "date_precision", "description", "evidence", "source_file", "page",
    "confidence", "flags", "needs_review", "confirmed", "origin",
]
