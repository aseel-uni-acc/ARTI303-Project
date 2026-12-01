"""Save the processed results of the synthetic demo outlines to data/sample/.

The Upload page can load this file with "Load previously processed demo results", so the
app can still show a full calendar and dashboard if the AI model is not available.

Run from the project root:
    python scripts/save_demo_results.py
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.exporter import records_csv  # noqa: E402
from src.pipeline import combine_records, load_model, process_documents  # noqa: E402
from src.utils import load_config  # noqa: E402

SAMPLE_DIR = PROJECT_ROOT / "data" / "sample"
COURSE_NAMES = {
    "CS210_Data_Structures.pdf": "CS210 Data Structures",
    "MATH241_Linear_Algebra.pdf": "MATH241 Linear Algebra",
    "ARTI250_Intro_Machine_Learning.pdf": "ARTI250 Machine Learning",
    "PHYS102_General_Physics_II.docx": "PHYS102 Physics II",
    "ENGL205_Technical_Writing.pdf": "ENGL205 Technical Writing",
}


def main() -> None:
    config = load_config()
    model, message = load_model(config)
    if model is None:
        raise SystemExit(message)
    files = [(name, (SAMPLE_DIR / name).read_bytes(), course) for name, course in COURSE_NAMES.items()]
    records = combine_records(process_documents(files, config, model))
    output = SAMPLE_DIR / "processed_demo_assessments.csv"
    output.write_bytes(records_csv(records))
    print(f"Saved {len(records)} records to {output}")


if __name__ == "__main__":
    main()
