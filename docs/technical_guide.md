# Deadline Radar - Technical Guide

This guide is for anyone who will run, review or extend Deadline Radar: where the data comes
from, how to run the app, how it was built, which libraries it uses, how it was tested and
evaluated, and how to build on top of it.

## 1. Overview

Deadline Radar is a Streamlit application for university students. It reads course outlines
(PDF or Word), extracts every assessment with an AI text classifier, merges all courses into
one calendar and shows a weekly workload heatmap with warnings about crunch weeks.

| Item | Value |
|---|---|
| Course | ARTI303 Programming for Artificial Intelligence - Final Project |
| Category | Document Processing / AI for Education |
| Entry point | `streamlit run app.py` |
| Language | Python 3.11+ (tested with 3.14 on Windows 11) |
| AI method | TF-IDF + Logistic Regression (scikit-learn), two classifiers, plus extraction rules |
| Data | 40 public MIT OpenCourseWare outlines (CC BY-NC-SA 4.0), 23 hand-labelled; synthetic demo and training outlines |
| Tests | 74 pytest tests, all passing |
| Main result | F1 87.6% on unseen real outlines; detector F1 0.90 vs 0.75 for a keyword baseline |

![Dashboard](screenshots/01_dashboard.png)

## 2. Datasets and resources

### 2.1 Data used by the project

| Data | Location | Size | Source | License / status |
|---|---|---|---|---|
| Real course outlines | `data/raw/ocw_html/`, `data/raw/ocw_pdf/` | 40 outlines | MIT OpenCourseWare syllabus + calendar pages | CC BY-NC-SA 4.0 |
| Source list | `data/sources/sources.csv` | 40 rows | URLs, titles, terms, licenses, access date | - |
| Ground truth (real) | `data/evaluation/ground_truth_ocw.csv` | 298 assessments in 23 outlines | hand-labelled by the team | project data |
| Ground truth (demo) | `data/evaluation/ground_truth_synthetic.csv` | 49 assessments in 5 outlines | written by the team | project data |
| Train/test split | `data/evaluation/documents.csv` | 73 documents | `train_test_split(test_size=0.3, random_state=42)` | project data |
| Synthetic training outlines | `data/training/` | 45 outlines, 506 assessments | `scripts/generate_training_outlines.py` (seed 42) | synthetic |
| Demo outlines | `data/sample/` | 4 PDF + 1 DOCX | written by the team, marked SYNTHETIC SAMPLE | synthetic |
| Broken test files | `data/sample/invalid/` | 5 files | generated | synthetic |
| Saved demo results | `data/sample/processed_demo_assessments.csv` | 49 records | output of the pipeline | generated |

The labelling rules are described in `data/README.md` (dataset card). In short: one record per
named graded item, release events are not records, weights and weeks only when written,
session numbers are not weeks, types by meaning.

### 2.2 The 40 public outlines

{{SOURCES_TABLE}}

All pages: MIT OpenCourseWare, https://ocw.mit.edu, accessed 30 November 2026. The license
allows non-commercial sharing and adaptation with attribution under the same license.

### 2.3 Other resources

* **ARTI303 lecture slides 1-14** - the code follows the course content: modular project
  structure, virtual environments, `requirements.txt`, exceptions, logging and pytest
  (Lecture 3); NumPy and pandas (Lectures 4-5); visualisation and EDA (Lecture 6); scikit-learn
  preprocessing, `Pipeline` and `train_test_split` (Lecture 7); text preprocessing,
  tokenisation, stop words and TF-IDF text representation (Lecture 10); reproducibility, random
  seeds, model persistence and configuration (Lectures 13-14).
* **Project brief and ARTI303 Final Project Guidelines v2** - requirements and grading rubric
  (mapped in section 12).
* **Design references** - the screenshots supplied with the brief (dark dashboard, calendar
  grid, course-load heatmap, upload area, export dialog) guided the layout. All icons,
  illustrations and the logo in `assets/` were drawn for this project as SVG; no emoji are used.

## 3. How to run

### 3.1 Install

```bash
cd ARTI303-Project
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # macOS / Linux: cp .env.example .env
```

Optional OCR for scanned PDFs: install Tesseract and set `TESSERACT_CMD` in `.env` on Windows.

### 3.2 Start the application

```bash
streamlit run app.py
```

Open http://localhost:8501. Use http://localhost:8501/?demo=1 to start with the saved demo results.

### 3.3 Use it

1. **Upload Courses**: drop PDF/DOCX outlines (or *Load demo outlines*), check course names, press *Process all documents*.
2. **Extracted text** tab: raw text, clean text, AI probability per line.
3. **Review and correct** tab: edit, add or delete records, tick *Confirmed*, *Save changes*.
4. **Academic Calendar**: month, week and list views with filters.
5. **Workload Analytics**: heatmap, busiest weeks, warnings.
6. **Export & Settings**: CSV and .ics downloads, semester and workload settings.

![Upload and results](screenshots/10_upload_results.png)

### 3.4 Run the tests

```bash
pytest -q
```

### 3.5 Rebuild data, model, reports and documents

```bash
python scripts/collect_ocw_syllabi.py          # needs internet
python scripts/make_sample_documents.py
python scripts/generate_training_outlines.py
python scripts/train_model.py
python scripts/evaluate.py
python scripts/save_demo_results.py
python scripts/build_docs.py
```

## 4. How the app was built

### 4.1 Architecture

![Architecture](figures/architecture.png)

* `app.py` sets up the page, theme and navigation; `app_pages/` holds the five pages.
* `src/` holds all logic as small modules with docstrings, type hints, logging and exception
  handling; only `src/ui.py` imports Streamlit, so the rest can be tested and reused.
* `models/assessment.py` is the shared record that every part of the team agreed on
  (course, item, type, date, week, weight and supporting fields), validated with Pydantic.
* `config/config.yaml` holds every threshold; `.env` holds machine-specific settings.

### 4.2 Processing workflow (module by module)

| Stage | Module | What happens |
|---|---|---|
| Load | `pdf_extractor.py`, `docx_extractor.py` | PyMuPDF text blocks + `find_tables()` rows in reading order; python-docx paragraphs and tables |
| Validate | `pdf_extractor.py` | extension, size, file signature, empty, password, damaged, scanned; duplicate uploads by SHA-256 fingerprint in `pipeline.py` |
| OCR | `ocr_processor.py` | page image at 200 dpi, Tesseract via pytesseract; clear message when Tesseract is missing |
| Clean | `text_cleaner.py` | NFKC normalisation, hyphenation, line breaks, split dates, header/footer removal, date and percentage standardisation, section and week-heading detection, sentence splitting, "It is worth 5%" merging |
| AI extraction | `ai_model.py`, `ai_extractor.py` | detector + type classifier, splitting multi-assessment lines, names, release-only filter, confidence |
| Transform | `date_processor.py` | dates in 6 formats, ranges, missing years, ambiguous day/month, date roles, weeks (numbers, words, ordinals, table columns), week date ranges, TBA, weights |
| Merge + validate | `duplicate_detector.py`, `data_validator.py` | name normalisation, merging with conflict flags, Pydantic validation, weight totals per course |
| Explore + summary | `workload_analyzer.py` | weekly counts by type, score, level, warnings, KPIs, semester summary |
| Visualize | `visualization.py`, `calendar_view.py` | Plotly heatmaps, bars, timeline, weight dots; HTML month/week calendar |
| Export | `exporter.py` | schedule CSV, weekly CSV, full records CSV, RFC 5545 .ics |

### 4.3 The AI model

* **Units:** every sentence and every table row of a cleaned outline.
* **Preprocessing:** lower-case; dates to `datetoken`, percentages to `percenttoken`, week
  references to `weektoken`, other numbers to `numtoken`; table cells separated by
  `cellbreak`; punctuation removed; section and unit kind added as context words
  (e.g. `sectiongrading kindtablerow`).
* **Features:** `TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)`.
* **Classifiers:** `LogisticRegression(class_weight="balanced", C=4 for the detector, C=6 for types)`.
* **Labels:** a unit containing an evidence snippet of a labelled assessment is positive; the part
  of the unit that names the assessment becomes a type example (`src/training.py`).
* **Training set:** 16 real + 45 generated outlines = 3,370 lines (1,021 positive), 1,148 type examples.
* **Saved model:** `artifacts/assessment_classifier.joblib` with metadata (training date, sizes).
  `pipeline.load_model()` retrains automatically if the file cannot be loaded.
* **Explainability:** the strongest detector words are shown on the About tab (e.g. *due*,
  percentages, table cells, *exam*, *quiz*), and every record keeps its evidence text.
* **Confidence:** mean of detector probability and type probability; below 0.7 a record is
  flagged *low confidence*. Other review flags: ambiguous day/month, multiple dates, TBA,
  week/date mismatch, date outside semester, conflicting values.

### 4.4 Workload score

```
score = assessments in the week
      + 1.0 x exams (midterm, final, practical)
      + 0.5 x extra assessments on a day that already has one
Low < 2 <= Moderate < 4 <= High < 6 <= Critical
```

All numbers are in `config.yaml` and on the Settings page. Week-only items count in their
week; items with neither date nor week are listed as "Not on the calendar".

### 4.5 Interface design

* Light theme with a navy sidebar and an indigo accent (`#4F46E5`), Inter font, rounded white cards.
* One fixed colour per assessment type, from a colour-blind-checked palette, used in the calendar,
  badges and charts; workload levels use separate status colours and always have a text label.
* All icons and illustrations are original SVG drawings (`assets/icons.py`,
  `assets/illustrations.py`), embedded as images.

![Calendar](screenshots/03_calendar_month.png)

![Workload](screenshots/05_workload_heatmap.png)

## 5. Libraries used

| Library | Version | Used for |
|---|---|---|
| streamlit | 1.67.0 | web interface, multipage navigation, data editor, downloads |
| pandas | 3.1.1 | record tables, grouping, crosstabs, CSV |
| numpy | 2.5.5 | probabilities, matrices |
| scikit-learn | 1.9.1 | TF-IDF, Logistic Regression, Pipeline, train_test_split, metrics |
| joblib | 1.6.0 | saving and loading the model |
| pymupdf | 2.2 | PDF text, tables, rendering pages for OCR, generating test PDFs |
| python-docx | 1.2.0 | Word outlines |
| pytesseract | 0.3.13 | OCR fallback (with the Tesseract program) |
| pillow | 13.0.0 | page images for OCR |
| pydantic | 2.14.4 | Assessment record validation |
| plotly | 7.2.0 | interactive charts |
| matplotlib | 3.11.2 | evaluation figures |
| PyYAML | 6.0.4 | configuration file |
| python-dotenv | 1.2.4 | `.env` settings |
| pytest | 9.2.0 | tests |
| reportlab | 5.1.2 | PDF documents |
| Python standard library | - | re, datetime, logging, difflib, dataclasses, html.parser, urllib |

## 6. Configuration reference

| Key | Default | Meaning |
|---|---|---|
| `upload.allowed_extensions` | pdf, docx | accepted file types |
| `upload.max_file_size_mb` | 10 | size limit per file (also `.streamlit/config.toml`) |
| `upload.max_files` | 12 | documents processed together |
| `upload.min_text_characters` | 150 | below this a file counts as empty |
| `upload.scanned_chars_per_page` | 40 | below this (with images) a PDF counts as scanned |
| `ocr.enabled / language / dpi` | true / eng / 200 | OCR settings |
| `semester.name / start_date / total_weeks` | Fall 2026 / 2026-08-23 / 18 | semester calendar |
| `semester.date_order` | DMY | how 05/10/2026 is read |
| `extraction.model_path` | artifacts/assessment_classifier.joblib | trained model |
| `extraction.detection_threshold` | 0.5 | minimum detector probability |
| `extraction.review_confidence_threshold` | 0.7 | below this a record is flagged |
| `extraction.duplicate_name_similarity` | 0.88 | name similarity for merging |
| `extraction.random_seed` | 42 | reproducible training |
| `workload.exam_extra_points` | 1.0 | extra score per exam |
| `workload.same_day_extra_points` | 0.5 | extra score per same-day clash |
| `workload.levels` | 2 / 4 / 6 | moderate / high / critical thresholds |
| `dashboard.upcoming_days` | 14 | "upcoming" window |
| `logging.level / file` | INFO / logs/deadline_radar.log | logging |

`.env`: `TESSERACT_CMD`, `LOG_LEVEL`, `SEMESTER_START_DATE`. No API keys are used.

## 7. Data model

| Field | Type | Notes |
|---|---|---|
| record_id | text | unique id |
| course | text | course name given at upload |
| item | text | assessment name |
| type | one of 10 types | Quiz, Assignment, Project, Midterm Exam, Final Exam, Practical Exam, Lab Assessment, Presentation, Coursework, Other |
| date / end_date | date or empty | exact date or range |
| week | 1-60 or empty | semester week |
| weight | 0-100 or empty | percentage of the course grade |
| date_precision | Exact date / Date range / Week only / Unknown | set automatically |
| evidence | text | the source sentence or table row |
| source_file, page | text, number | where it was found |
| confidence | 0-1 | AI confidence |
| flags, needs_review | list, yes/no | reasons for review |
| confirmed | yes/no | ticked by the student |
| origin | AI extracted / AI, corrected by user / Added manually | change tracking |

## 8. Testing

| Test file | Covers |
|---|---|
| `test_pdf_extractor.py` | PDF and DOCX extraction; wrong type, empty bytes, renamed, too large, empty PDF, corrupted, password protected, scanned without Tesseract, OCR fallback (mocked), OCR disabled |
| `test_text_cleaner.py` | ligatures, hyphens, line breaks, date/weight standardisation, headers/footers, sections, week headings, sentences, split dates, follow-up weights |
| `test_date_processor.py` | 7 date formats, missing year, ambiguous dates (DMY/MDY), ranges, invalid dates, release vs due vs publication dates, weeks, week ranges, weights, TBA |
| `test_ai_extractor.py` | the two examples from the brief, two assessments in one sentence, missing values, policy sentences, release-only mentions, names, type predictions, baseline, preprocessing |
| `test_data_validator.py` | invalid percentage, invalid week, date order, weight totals, name normalisation, duplicates, conflicts |
| `test_workload_analyzer.py` | week-only items, week of a date, score/levels, configurable thresholds, warnings, multiple courses, KPIs, heatmap data, empty data |
| `test_exporter.py` | schedule, weekly and full CSV, .ics events, escaping, week-only events |
| `test_pipeline.py` | all samples end to end, invalid files, duplicate uploads, Streamlit smoke test of every page |

## 9. Evaluation summary

| Test set | Precision | Recall | F1 | Type acc. | Week acc. | Weight acc. | Date acc. |
|---|---|---|---|---|---|---|---|
| 7 real outlines (107 assessments) | 89.3% | 86.0% | 87.6% | 78.3% | 80.5% | 100% | n/a |
| 5 demo outlines (49 assessments) | 100% | 100% | 100% | 95.9% | 100% | 100% | 100% |

Detector on real test lines: model P 88.7% / R 90.4% / F1 89.5%; keyword baseline P 88.3% /
R 65.4% / F1 75.1%. Type accuracy 78.5% vs 69.4%. The full report with examples of correct,
wrong, missed and ambiguous extractions is `reports/evaluation_report.md`; every individual
outcome is in `reports/error_examples.csv`.

![Model vs baseline](../reports/figures/model_vs_baseline.png)

## 10. Extending the project

* **Label more outlines:** add the PDF to `data/raw/` (or any folder), add a row to
  `data/evaluation/documents.csv` (choose `train` or `test`), add its assessments to a ground
  truth CSV following `data/README.md`, then run `train_model.py` and `evaluate.py`.
* **Add an assessment type:** add it to `AssessmentType` in `models/assessment.py`, give it a
  colour in `src/theme.py` and a group in `src/workload_analyzer.py`, label examples, retrain.
* **Try another model:** `AssessmentModel.train()` in `src/ai_model.py` builds two scikit-learn
  pipelines; replace `LogisticRegression` with e.g. `LinearSVC` (with probability calibration)
  or `MultinomialNB` and compare with `scripts/evaluate.py`. A pretrained transformer
  (Hugging Face, Lecture 10) could be added as a third option behind the same interface.
* **Arabic outlines:** add Arabic month names and digits to `date_processor.py`, Arabic section
  words to `text_cleaner.py`, and Arabic labelled outlines for training.
* **New page:** add a file to `app_pages/` and an `st.Page(...)` line in `app.py`; reuse
  `src/ui.py` components (`page_header`, `kpi_card`, `card_container`).
* **Deploy:** push the repository to GitHub and deploy `app.py` on Streamlit Community Cloud
  (OCR needs `packages.txt` with `tesseract-ocr`).
* **Reminders / LMS import:** the `.ics` export is the integration point; an LMS export could be
  added as another loader in `src/` that produces the same Assessment records.

## 11. Troubleshooting

| Problem | Solution |
|---|---|
| `ModuleNotFoundError` | activate `.venv` and run `pip install -r requirements.txt` |
| Scanned PDF message | install Tesseract and set `TESSERACT_CMD` in `.env`, or upload a text PDF |
| "saved model could not be loaded" | different scikit-learn version; the app retrains automatically, or run `python scripts/train_model.py` |
| Port 8501 in use | `streamlit run app.py --server.port 8502` |
| Data disappeared after refreshing the browser | each browser session is separate and files are not stored; process again or use `?demo=1` |
| Upload refused | only PDF/DOCX up to 10 MB; change `upload.max_file_size_mb` and `.streamlit/config.toml` together |
| Wrong dates like 05/10 | set the date order (DMY/MDY) on the Settings page and process again |
| Week numbers shifted | set the first day of week 1 on the Settings page |

## 12. Alignment with the course requirements

| Requirement (Guidelines / brief) | Where it is implemented |
|---|---|
| Problem definition, users, objectives, comparison | `docs/project_report.md` sections 2-6, README section 1 |
| Public data source with URL and license | `data/sources/sources.csv`, `data/README.md` |
| Load - Validate - Clean - Explore - Visualize - Transform - Export - Summary | section 4.2 of this guide; one module per stage |
| Reusable modules, exception handling, logging, configuration, documentation | `src/`, `config/config.yaml`, `src/utils.py`, docstrings |
| Meaningful AI task + evaluation evidence + limitations | `src/ai_model.py`, `src/ai_extractor.py`, `reports/evaluation_report.md` |
| Streamlit app with file input, workflow, AI results, visualisation, invalid input handling | `app.py`, `app_pages/` |
| Example inputs, expected behaviour, tests, setup instructions | `data/sample/`, `tests/`, README |
| Report (PDF), AI usage report, presentation | `docs/` (report PDF, AI usage template, presentation outline) |
| Member A: 30-50 sources, 20-30 labelled, precision/recall, mistakes | 40 sources, 23 labelled, `scripts/evaluate.py` |
| Member B: PDF + DOCX, reject empty/scanned/wrong files, fix lines, standardise dates | `pdf_extractor.py`, `docx_extractor.py`, `text_cleaner.py` |
| Member C: classifier for assessment lines, dates and weights, comparison | `ai_model.py`, `ai_extractor.py`, keyword baseline comparison |
| Member D: week numbers to dates from config, heatmap, EDA charts, CSV + .ics | `date_processor.py`, `workload_analyzer.py`, `visualization.py`, `exporter.py` |
| Member E: Streamlit app, config, logging, tests, README, runs from scratch | `app.py`, `config/`, `tests/`, README |
| Shared format course, item, date, week, weight | `models/assessment.py` |

## 13. Known limitations

* 23 labelled real outlines from one university; English only.
* Real outlines rarely give dates, so date accuracy is measured mainly on synthetic outlines.
* Two different names for the same assessment remain two records.
* Borderless tables and wrapped cells can split rows; OCR quality depends on the scan.
* Session state lives in the browser session; nothing is stored between visits (by design, for privacy).
