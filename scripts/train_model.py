"""Train the assessment detector and type classifier, then save them (Member C).

Run from the project root:
    python scripts/train_model.py

The model is saved to the path in config/config.yaml (artifacts/assessment_classifier.joblib).
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.training import model_file, train_and_save_model  # noqa: E402
from src.utils import load_config, setup_logging  # noqa: E402


def main() -> None:
    config = load_config()
    setup_logging(config)
    model, summary = train_and_save_model(config)
    print("Training summary:", json.dumps(summary, indent=2))
    print("Saved to:", model_file(config))
    print("Words that most strongly indicate an assessment line:")
    for word, weight in model.top_words(15):
        print(f"  {word:<28} {weight:+.2f}")


if __name__ == "__main__":
    main()
