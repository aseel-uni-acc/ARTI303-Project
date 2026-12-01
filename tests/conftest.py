"""Shared pytest fixtures."""

import copy
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pymupdf as fitz
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ai_model import AssessmentModel  # noqa: E402
from src.date_processor import SemesterCalendar  # noqa: E402
from src.utils import load_config, resolve_path  # noqa: E402

SAMPLE_DIR = PROJECT_ROOT / "data" / "sample"


@pytest.fixture(scope="session")
def base_config() -> dict:
    return load_config(PROJECT_ROOT / "config" / "config.yaml")


@pytest.fixture
def config(base_config) -> dict:
    """A fresh copy for each test, so a test can change settings safely."""
    return copy.deepcopy(base_config)


@pytest.fixture(scope="session")
def semester(base_config) -> SemesterCalendar:
    return SemesterCalendar.from_config(base_config)


@pytest.fixture(scope="session")
def model(base_config) -> AssessmentModel:
    return AssessmentModel.load(resolve_path(base_config["extraction"]["model_path"]))


@pytest.fixture
def sample_dir() -> Path:
    return SAMPLE_DIR


def make_pdf(lines: list[str]) -> bytes:
    """Create a simple one-page PDF with the given text lines (for tests)."""
    document = fitz.open()
    page = document.new_page()
    y_position = 72
    for line in lines:
        page.insert_text((72, y_position), line, fontsize=11)
        y_position += 18
    data = document.tobytes()
    document.close()
    return data


@pytest.fixture
def pdf_factory():
    return make_pdf


def record(course="CS101", item="Quiz 1", type_="Quiz", day=None, week=None, weight=None, **extra) -> dict:
    """A minimal assessment record for analyzer / exporter tests."""
    base = {"record_id": f"{course}-{item}-{day}-{week}".replace(" ", "_"), "course": course, "item": item,
            "type": type_, "date": pd.Timestamp(day) if day else pd.NaT, "end_date": pd.NaT,
            "week": week, "weight": weight, "date_precision": "Exact date" if day else "Week only",
            "description": "", "evidence": "", "source_file": "test.pdf", "page": 1, "confidence": 0.9,
            "flags": [], "needs_review": False, "confirmed": False, "origin": "AI extracted"}
    base.update(extra)
    return base


@pytest.fixture
def record_factory():
    return record


@pytest.fixture
def fall_2026_day():
    """Helper: date inside the default Fall 2026 semester."""
    return lambda month, day: date(2026, month, day)
