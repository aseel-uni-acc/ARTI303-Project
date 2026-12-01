# Deadline Radar

**AI-Powered Academic Deadline Extraction and Workload Prediction System**
ARTI303 Programming for Artificial Intelligence - Final Project
Category: Document Processing / AI for Education

Deadline Radar reads the course outlines (syllabi) of all your courses, finds every quiz,
assignment, project and exam with its date, week and weight, puts them in **one calendar**
and shows a **weekly workload heatmap** that warns you about crunch weeks
("Week 14: two assignments, one project and one lab assessment. Critical workload detected.").

![Dashboard](docs/screenshots/01_dashboard.png)

---

## 1. Problem and solution

| | |
|---|---|
| **Target users** | University students taking several courses in one semester |
| **Problem** | Deadlines are scattered across different PDF/Word outlines; crunch weeks are only noticed when it is too late |
| **Input** | Course outlines as PDF or DOCX (text, tables, or scanned with OCR) |
| **Output** | Structured assessment table, unified calendar, weekly workload heatmap and warnings, CSV and .ics exports |
| **Why AI** | Outlines are unstructured and every instructor writes them differently. A text classifier trained on labelled outlines recognises assessment lines and their type far better than a keyword search (detector F1 0.90 vs 0.75 on unseen real outlines) |

Existing solutions (Google Calendar, Notion, LMS calendars, MyStudyLife) require typing every
deadline by hand or only show deadlines that the instructor entered into the LMS. Deadline
Radar extracts them automatically from the outline itself and adds workload analysis.

## 2. Features

* Upload several PDF / DOCX outlines at once, name each course, remove files, process them together
* Validation with clear messages: wrong type, too large, empty, password protected, damaged, scanned (OCR), duplicate upload
* Text cleaning: ligatures, broken lines, split dates, repeated headers/footers, date and percentage standardisation, section detection
* AI extraction of assessment name, type (10 types), date, date range, week, weight, evidence text, confidence and date precision
* Never invents values: missing information stays empty, TBA dates stay unknown, ambiguous dates are flagged
* Duplicate detection that merges the grading-table entry and the schedule entry of the same assessment
* Editable review table: correct names/types/dates/weeks/weights, add and delete rows, confirm uncertain records; AI values vs corrected vs manual records are tracked
* Unified calendar (month, week and list views), filters by course and type, same-day clashes, upcoming deadlines; week-only items are shown for their week without an invented day
* Weekly workload heatmap with a transparent, configurable score; busiest weeks; warnings
* Dashboard with KPI cards and charts; everything calculated from the processed data
* Export: schedule CSV, weekly summary CSV, full records CSV (with original AI values), .ics calendar
* Settings: semester start, number of weeks, date order (DMY/MDY), "today", workload thresholds, course rename/remove

## 3. Technology stack

| Purpose | Library |
|---|---|
| Interface | Streamlit 1.67 (multipage app with `st.navigation`) |
| PDF reading, tables | PyMuPDF |
| Word documents | python-docx |
| OCR fallback | pytesseract + Tesseract program |
| Data processing | pandas, NumPy |
| AI model | scikit-learn (TfidfVectorizer + LogisticRegression), joblib |
| Validation | Pydantic |
| Charts | Plotly (app), matplotlib (evaluation figures) |
| Configuration | YAML (`config/config.yaml`) + python-dotenv (`.env`) |
| Logging | Python `logging` (console + rotating file `logs/deadline_radar.log`) |
| Tests | pytest |
| PDF documentation | reportlab |

Dates are parsed with regular expressions and Python `datetime` instead of the `dateparser`
package; this keeps the rules transparent and avoids false matches such as the word "may".

## 4. Project structure

```
deadline-radar/
├── app.py                      Streamlit entry point (navigation, theme)
├── app_pages/                  the five pages
│   ├── 1_Dashboard.py
│   ├── 2_Upload_Courses.py
│   ├── 3_Academic_Calendar.py
│   ├── 4_Workload_Analytics.py
│   └── 5_Export_Settings.py
├── src/                        all processing logic (no Streamlit except ui.py)
│   ├── pdf_extractor.py        LOAD + VALIDATE (PDF), dispatch to DOCX
│   ├── docx_extractor.py       LOAD (Word)
│   ├── ocr_processor.py        OCR fallback for scanned PDFs
│   ├── text_cleaner.py         CLEAN + sections + sentences
│   ├── ai_model.py             TF-IDF + Logistic Regression classifiers, keyword baseline
│   ├── ai_extractor.py         AI EXTRACTION of structured records
│   ├── date_processor.py       dates, weeks, weights, semester calendar
│   ├── duplicate_detector.py   merging duplicates
│   ├── data_validator.py       Pydantic validation, DataFrame conversion
│   ├── pipeline.py             the whole workflow for one or many files
│   ├── workload_analyzer.py    EXPLORE + SUMMARY: weekly workload, warnings, KPIs
│   ├── visualization.py        VISUALIZE: Plotly charts
│   ├── calendar_view.py        month / week calendar HTML
│   ├── exporter.py             EXPORT: CSV and .ics
│   ├── training.py             builds training data from the labels
│   ├── evaluation.py           metrics against the ground truth
│   ├── theme.py, ui.py         colours, components, session state
│   └── utils.py                config, logging, paths
├── models/assessment.py        shared Assessment record (Pydantic)
├── artifacts/                  trained model (assessment_classifier.joblib)
├── assets/                     logo, icons and illustrations (all original SVG)
├── config/                     config.yaml (+ config.example.yaml)
├── data/
│   ├── sources/sources.csv     40 public outlines: URL, title, term, license
│   ├── raw/ocw_html, ocw_pdf/  the collected outlines
│   ├── evaluation/             hand-labelled ground truth + train/test split
│   ├── training/               generated synthetic training outlines + labels
│   └── sample/                 synthetic demo outlines + broken test files
├── scripts/                    collect data, make samples, train, evaluate, build docs
├── tests/                      pytest suite (74 tests)
├── reports/                    evaluation report, metrics, error examples, figures
└── docs/                       report, technical guide (PDF), AI usage template, slides outline
```

## 5. Installation

Python 3.11 or newer is required (tested with Python 3.14 on Windows 11).

```bash
git clone <https://github.com/aseel-uni-acc/ARTI303-Project.git> ARTI303-Project
cd ARTI303-Project
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env        # macOS / Linux: cp .env.example .env
```

### OCR (optional, only for scanned PDFs)

Install Tesseract (Windows: the UB Mannheim installer; macOS: `brew install tesseract`;
Ubuntu: `sudo apt install tesseract-ocr`) and, on Windows, put its full path in `.env`:
`TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe`.
Without Tesseract the app still works; scanned files get a clear message instead.

## 6. Configuration

All settings are in `config/config.yaml` (a copy is in `config/config.example.yaml`):
upload limits, OCR, semester start date and length, date order, AI thresholds, workload
scoring and logging. Settings changed on the **Export & Settings** page apply to the current
session; "Save all settings as my defaults" writes `config/config.local.yaml`, which is read
first and is ignored by Git. No API keys are needed - the AI runs locally.

## 7. Running the app

```bash
streamlit run app.py
```

Open http://localhost:8501. Tip: http://localhost:8501/?demo=1 opens the app with the saved
demo results already loaded.

### Demo workflow (matches the live demonstration plan)

1. Open Deadline Radar (Dashboard).
2. **Upload Courses** - upload three or more outlines, or press *Load demo outlines*.
3. Check the course names and press **Process all documents**; optionally *Add problem files* to show validation.
4. Tab **2. Extracted text** - raw text, cleaned text and the AI probability of every line.
5. Tab **3. Review and correct** - fix a flagged record (e.g. type or date), tick *Confirmed*, *Save changes*.
6. **Academic Calendar** - month/week/list views, filters, same-day clashes (red outline).
7. **Workload Analytics** - heatmap, busiest week (Week 8 in the demo data), warnings.
8. **Export & Settings** - download the schedule CSV and the .ics calendar.

If the AI model cannot be loaded, the app retrains it automatically from the labelled data;
if that also fails, *Load previously processed demo results* still shows a full dashboard.

## 8. How the AI extraction works

```
PDF/DOCX -> text units (paragraphs + table rows) -> cleaning + sections + sentences
        -> detector (TF-IDF + Logistic Regression): is this an assessment line?
        -> split lines that name several assessments ("Quiz 1 in Week 4 and Quiz 2 in Week 9")
        -> type classifier (TF-IDF + Logistic Regression): Quiz / Assignment / ... / Other
        -> regular expressions: name, dates (+ role: deadline / announcement / publication),
           week, weight, TBA
        -> duplicate merging -> confidence + review flags -> Pydantic validation
```

* **Preprocessing** (Lecture 10): lower-case, remove punctuation, and replace dates,
  percentages, week references and numbers with placeholder tokens, so the model learns
  patterns ("quiz numtoken due datetoken") rather than specific values. The section of the
  outline (grading, schedule, policies ...) is added as a context word.
* **Model** (Lecture 7): two scikit-learn `Pipeline`s, `TfidfVectorizer(ngram_range=(1, 2))`
  + `LogisticRegression(class_weight="balanced")`. Logistic regression is fast, works with a
  few thousand lines, and its weights can be read to explain decisions.
* **Training data**: line labels are created automatically from the hand-labelled assessments
  (a line containing a labelled evidence snippet is positive). Training uses 16 real outlines
  plus 45 generated synthetic outlines; 7 real and 5 demo outlines are kept for testing.
* **Confidence** = average of the detector probability and the type probability. Records below
  0.7 or with an ambiguous value are flagged for review.

Retrain and re-evaluate:

```bash
python scripts/train_model.py
python scripts/evaluate.py
```

## 9. Results (held-out test documents)

| Test set | Precision | Recall | F1 | Type accuracy | Week accuracy | Weight accuracy | Date accuracy |
|---|---|---|---|---|---|---|---|
| 7 real MIT outlines (107 assessments) | 89.3% | 86.0% | 87.6% | 78.3% | 80.5% | 100% | no dates in these outlines |
| 5 synthetic demo outlines (49 assessments) | 100% | 100% | 100% | 95.9% | 100% | 100% | 100% |

Line detector on real test outlines: trained model F1 **0.90** vs keyword baseline F1 **0.75**;
type accuracy 78.5% vs 69.4%. The demo outlines were written by the team and are easier than
real documents. Full details, examples of errors and limitations: `reports/evaluation_report.md`.

## 10. Testing

```bash
pytest -q
```

74 tests cover PDF/DOCX extraction, invalid/empty/corrupted/password/scanned files, the OCR
fallback (mocked), cleaning, date formats, ambiguous dates, release vs due dates, weeks,
missing values, invalid percentages, duplicates, multiple courses, workload scores and
warnings, heatmap data, CSV and .ics exports, the full pipeline on the samples, and a
Streamlit smoke test that opens every page.

## 11. Data, privacy and ethics

* 40 public outlines from MIT OpenCourseWare, license **CC BY-NC-SA 4.0** - every URL and
  license is in `data/sources/sources.csv`; use is non-commercial and attributed.
* Synthetic outlines are clearly marked "SYNTHETIC SAMPLE" / "SYNTHETIC TRAINING OUTLINE".
* Uploaded files are processed in memory only, never written to disk or sent to any service.
* Workload levels are indicators based on extracted deadlines, not predictions of performance.
* See `data/README.md` for the dataset card and the labelling guide.

## 12. Limitations

* Small labelled set (23 real outlines); results on other universities' layouts may be lower.
* English outlines only; Arabic outlines are not supported yet.
* Real outlines rarely contain dates, so date accuracy is mainly measured on synthetic outlines.
* Different names for the same item ("Midterm Quiz" vs "Quiz 1") are kept as separate records.
* Tables without borders or with wrapped cells can split one row into several.
* OCR quality depends on Tesseract and the scan; OCR was tested with a mocked engine.

## 13. Rebuilding everything from scratch

```bash
python scripts/collect_ocw_syllabi.py          # download the 40 public outlines (needs internet)
python scripts/make_sample_documents.py        # synthetic demo outlines + broken test files
python scripts/generate_training_outlines.py   # synthetic training outlines (seed 42)
python scripts/train_model.py                  # train the classifiers
python scripts/evaluate.py                     # metrics + evaluation report
python scripts/save_demo_results.py            # saved demo results for the fallback button
python scripts/build_docs.py                   # PDF documents in docs/
```

## 14. Further documents

* `docs/Deadline_Radar_Technical_Guide.pdf` - data sources, how to run, how it was built, libraries, extension guide
* `docs/project_report.md` / `.pdf` - project report (team details to be completed)
* `docs/ai_usage_report_template.md` - AI usage report template (required by the guidelines)
* `docs/presentation_outline.md` - slide-by-slide outline for the final presentation
* `reports/evaluation_report.md` - full evaluation
