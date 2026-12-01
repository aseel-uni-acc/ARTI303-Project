"""Shared helpers: project paths, configuration loading and logging setup."""

import hashlib
import logging
import os
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
DEFAULT_CONFIG_FILE = CONFIG_DIR / "config.yaml"
LOCAL_CONFIG_FILE = CONFIG_DIR / "config.local.yaml"

LOG_FILE_MAX_BYTES = 1_000_000
LOG_FILE_BACKUPS = 3
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"

_logging_ready = False


def load_config(config_path: Path | None = None) -> dict[str, Any]:
    """Read the YAML configuration file and apply environment-variable overrides.

    Order of priority (highest first):
      1. environment variables / .env file (LOG_LEVEL, SEMESTER_START_DATE)
      2. config/config.local.yaml (personal copy, ignored by Git)
      3. config/config.yaml (default settings shipped with the project)
    """
    load_dotenv(PROJECT_ROOT / ".env")

    if config_path is None:
        config_path = LOCAL_CONFIG_FILE if LOCAL_CONFIG_FILE.exists() else DEFAULT_CONFIG_FILE
    try:
        with open(config_path, "r", encoding="utf-8") as config_file:
            config = yaml.safe_load(config_file) or {}
    except FileNotFoundError as error:
        raise FileNotFoundError(f"Configuration file not found: {config_path}") from error
    except yaml.YAMLError as error:
        raise ValueError(f"Configuration file is not valid YAML: {config_path}") from error

    if os.getenv("LOG_LEVEL"):
        config.setdefault("logging", {})["level"] = os.getenv("LOG_LEVEL")
    if os.getenv("SEMESTER_START_DATE"):
        config.setdefault("semester", {})["start_date"] = os.getenv("SEMESTER_START_DATE")
    return config


def setup_logging(config: dict[str, Any]) -> None:
    """Send log messages to the console and to a rotating log file (only configured once)."""
    global _logging_ready
    if _logging_ready:
        return

    logging_settings = config.get("logging", {})
    level_name = str(logging_settings.get("level", "INFO")).upper()
    log_file = PROJECT_ROOT / logging_settings.get("file", "logs/deadline_radar.log")
    log_file.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(LOG_FORMAT)
    file_handler = RotatingFileHandler(log_file, maxBytes=LOG_FILE_MAX_BYTES,
                                       backupCount=LOG_FILE_BACKUPS, encoding="utf-8")
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level_name, logging.INFO))
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    # Third-party libraries are noisy at INFO level.
    for noisy_library in ("PIL", "matplotlib", "urllib3", "watchdog"):
        logging.getLogger(noisy_library).setLevel(logging.WARNING)
    _logging_ready = True


def file_fingerprint(file_bytes: bytes) -> str:
    """Return a short SHA-256 fingerprint used to detect duplicate uploads."""
    return hashlib.sha256(file_bytes).hexdigest()[:16]


def resolve_path(relative_path: str) -> Path:
    """Turn a path from the config file into an absolute path inside the project."""
    path = Path(relative_path)
    return path if path.is_absolute() else PROJECT_ROOT / path


def guess_course_name(file_name: str) -> str:
    """Suggest a readable course name from a file name, e.g. 'CS210_outline.pdf' -> 'CS210 Outline'."""
    stem = Path(file_name).stem
    stem = re.sub(r"[_\-]+", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    return stem.title() if stem.islower() else stem
