"""Integration tests: the whole workflow on the sample outlines, and the Streamlit app."""

from pathlib import Path

import pytest

from src.pipeline import combine_records, process_documents

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def processed(sample_dir_module, base_config, model):
    files = [(path.name, path.read_bytes(), path.stem.split("_")[0])
             for path in sorted(sample_dir_module.glob("*.*")) if path.suffix in (".pdf", ".docx")]
    files += [(path.name, path.read_bytes(), "Broken") for path in sorted((sample_dir_module / "invalid").glob("*.pdf"))]
    return process_documents(files, base_config, model)


@pytest.fixture(scope="module")
def sample_dir_module():
    return PROJECT_ROOT / "data" / "sample"


def test_valid_and_invalid_files_are_separated(processed):
    ok = {result.file_name for result in processed if result.ok}
    failed = {result.file_name: result.message for result in processed if not result.ok}
    assert len(ok) == 5
    # The scanned file fails here because Tesseract is not required to run the tests.
    expected_failures = {"corrupted_outline.pdf", "empty_outline.pdf", "renamed_text_file.pdf"}
    assert expected_failures <= set(failed)
    assert all(message for message in failed.values())


def test_expected_records_from_samples(processed):
    frame = combine_records(processed)
    assert frame["course"].nunique() == 5
    cs210 = frame[frame["course"] == "CS210"].set_index("item")
    assert cs210.loc["Midterm Exam", "weight"] == 25
    assert str(cs210.loc["Midterm Exam", "date"].date()) == "2026-10-14"
    assert str(cs210.loc["Assignment 1", "date"].date()) == "2026-09-20"     # release date ignored
    math = frame[frame["course"] == "MATH241"].set_index("item")
    assert math.loc["Quiz 3", "week"] == 10 and math.loc["Quiz 3"].isna()["date"]
    phys = frame[frame["course"] == "PHYS102"].set_index("item")
    assert str(phys.loc["Practical Exam", "end_date"].date()) == "2026-12-17"
    assert frame["needs_review"].any()


def test_duplicate_upload_is_detected(base_config, model, sample_dir_module):
    content = (sample_dir_module / "CS210_Data_Structures.pdf").read_bytes()
    results = process_documents([("a.pdf", content, "CS"), ("copy.pdf", content, "CS")], base_config, model)
    assert results[0].ok and not results[1].ok and "duplicate" in results[1].message


def test_streamlit_app_starts_without_errors():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=60)
    app.run()
    assert not app.exception
    for page in ("app_pages/2_Upload_Courses.py", "app_pages/3_Academic_Calendar.py",
                 "app_pages/4_Workload_Analytics.py", "app_pages/5_Export_Settings.py"):
        app.switch_page(page).run()
        assert not app.exception, page
