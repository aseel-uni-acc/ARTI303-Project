# Deadline Radar: AI-Powered Academic Deadline Extraction and Workload Prediction System

**ARTI303 Programming for Artificial Intelligence - Final Project Report**
Imam Abdulrahman Bin Faisal University - Semester 1, 2026
Category: Document Processing / AI for Education

## 1. Project title and team members

| Role | Name | Student ID |
|---|---|---|
| Member A - Dataset and Evaluation | Jana Ali Al Ramadhan | 2250004933 |
| Member B - Processing Pipeline |  Raseel Abdullah Aljabr | 2240005469 |
| Member C - AI Extraction | Fatimah Aldarwish | 2250005047 |
| Member D - Calendar and Visuals | Linah Mousa Nashir | 2230007226 |
| Member E - App and Engineering | Aseel Ehab Rasim Alashqar | 2250009331 |

Repository: [[GitHub link](https://github.com/aseel-uni-acc/ARTI303-Project)]. 

## 2. Introduction

Every course gives students an outline (syllabus) that lists its quizzes, assignments,
projects and examinations. A student taking five or six courses therefore has five or six
documents, each written in a different style: some use grading tables, some list a weekly
schedule, some describe assessments in paragraphs, and some only give week numbers. Important
deadlines are easy to miss, and weeks where several deadlines fall together are usually noticed
too late.

Deadline Radar is a Streamlit application that reads all outlines, extracts every assessment
with its date, week and weight using a trained text classifier, merges them into one calendar
and shows a weekly workload heatmap with warnings about busy weeks.

## 3. Problem definition

* **Problem:** assessment information is unstructured, scattered across documents and
  inconsistent in format (dates such as "Nov. 19th", "19/11/2026", "Week 8" or "TBA").
* **Input:** PDF or Word course outlines (text, tables, scanned pages through OCR).
* **Expected output:** a validated table of assessments (course, item, type, date, week, weight,
  evidence, confidence), a unified calendar, weekly workload analytics and CSV / .ics exports.
* **Why AI is appropriate:** a keyword search cannot tell "Quiz 2 is on 12 Oct (5%)" from
  "Missed quizzes cannot be made up"; a classifier trained on labelled outline lines learns the
  context (verbs such as *due*, percentages, table structure, section) and generalises to new
  layouts. On unseen real outlines the trained detector reaches F1 0.90 against 0.75 for a
  keyword rule.

## 4. Target users and client requirements

Target users are university students with several courses per semester. Requirements gathered
from the project brief: upload several outlines at once and name each course; reject invalid
files without crashing; extract assessment name, type, date, week, weight, evidence, confidence
and date precision; never invent dates or weights; flag uncertain information; allow manual
correction; show one colour-coded calendar with filters; show a configurable workload heatmap
and warnings; show dashboard analytics; export CSV files.

## 5. Project objectives

1. Automate the extraction of assessment information from PDF/DOCX course outlines.
2. Combine the assessment schedules of several courses.
3. Display all deadlines in one academic calendar.
4. Identify busy weeks and deadline conflicts.
5. Provide workload analytics computed from the extracted data.
6. Let students correct and complete the extracted information.
7. Export the final schedule (CSV and calendar file).

## 6. Existing solutions and comparison

| Solution | What it does | Limitation compared with Deadline Radar |
|---|---|---|
| Google Calendar / Outlook | General calendars | Every deadline typed by hand; no workload analysis |
| LMS calendars (Blackboard, Moodle, Canvas) | Show deadlines entered by instructors | Only items the instructor entered; outline-only items and weights are missing |
| Student planners (MyStudyLife, Notion templates) | Manual task and timetable planning | Manual entry; no extraction from documents |
| Generic document AI tools | Extract fields from forms and invoices | Not designed for syllabi; no calendar or workload view; often paid cloud services |

Deadline Radar is the only option in this list that starts from the outline documents
themselves, runs locally without sending files to external services, and adds a transparent
workload score per week.

## 7. Dataset and data sources

* **Real data:** 40 public course outlines from MIT OpenCourseWare (syllabus and calendar
  pages), license CC BY-NC-SA 4.0. URLs, titles, terms and licenses are recorded in
  `data/sources/sources.csv`. 23 outlines were hand-labelled with 298 assessments following
  the labelling guide in `data/README.md`.
* **Synthetic demo data:** 5 invented Fall 2026 outlines (4 PDF, 1 Word) with different
  layouts and date styles, plus broken files for validation tests.
* **Synthetic training data:** 45 template-generated outlines (506 assessments, seed 42) used
  only for training, including "hard negative" policy sentences.
* **Split:** the labelled real outlines were split into 16 training and 7 test documents with
  `train_test_split(test_size=0.3, random_state=42)`.
* **Limitations:** one university, English only, few explicit dates in the real outlines.

## 8. System design and architecture

![Architecture](figures/architecture.png)

The code is organised in layers: `app.py` and `app_pages/` contain only interface code;
`src/` contains reusable processing modules that do not depend on Streamlit (except `ui.py`);
`models/assessment.py` defines the shared Pydantic record (course, item, type, date, week,
weight ...), agreed by all members so that every part could be built in parallel;
`config/config.yaml` holds every threshold; `scripts/` reproduces the data, model and reports;
`tests/` holds 74 pytest tests.

## 9. Data processing workflow

| Stage | Implementation |
|---|---|
| Load | PyMuPDF reads text blocks and detects tables (cells joined with " | "); python-docx reads paragraphs and tables; scanned PDFs go to Tesseract OCR |
| Validate | extension, size, file signature, empty, password protected, damaged, scanned, duplicate upload; extracted records validated with Pydantic |
| Clean | Unicode normalisation (ligatures), rejoining hyphenated words and broken lines, repairing split dates, removing repeated headers/footers and page numbers, standardising dates ("Sept. 18th" to "Sep 18") and percentages, section detection, sentence splitting, attaching "It is worth 5%." to the previous sentence |
| Explore | counts per type, course and week; busiest week; KPIs on the dashboard |
| Visualize | unified calendar, workload heatmap, score bars, course-by-week and weekday heatmaps, timeline, type and weight charts |
| Transform | structured records with ISO dates, week numbers from the semester calendar, week date ranges, date precision, merged duplicates |
| Export | schedule CSV, weekly summary CSV, full records CSV (with original AI values), .ics calendar |
| Summary | plain-language semester summary and workload warnings |

## 10. AI method and implementation

The AI part is an **information extraction** pipeline built around two supervised text
classifiers (scikit-learn, Lectures 7 and 10):

1. **Assessment detector** - binary classifier deciding whether a text unit describes an assessment.
2. **Type classifier** - multi-class classifier for the 10 assessment types.

Both are `Pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
LogisticRegression(class_weight="balanced"))`. Before vectorising, the text is lower-cased,
punctuation is removed and concrete values are replaced with placeholder tokens (dates to
`datetoken`, percentages to `percenttoken`, week references to `weektoken`, numbers to
`numtoken`); the outline section and whether the unit is a table row are added as context words.
Stop words are kept because words such as *due*, *by* and *on* carry meaning here.

Logistic regression was chosen because it is simple, trains in seconds, works well with a few
thousand sparse TF-IDF features, gives calibrated-enough probabilities for a confidence score,
and its coefficients explain the decisions (the strongest words are *due*, percentages, table
cells, *exam* and *quiz*).

After detection, rule-based helpers turn each positive unit into a record: lines with several
numbered assessments are split; release-only mentions are skipped; the name is read from the
table cell or the phrase before the verb; dates are found with regular expressions and their
role (deadline, announcement, publication) is decided from the words before them; weeks come
from the text, a "Week" table column or the week heading above; weights from percentages
("each" weights are shared). Duplicate records are merged, a confidence score
(average of detector and type probability) is attached, and low-confidence or ambiguous records
are flagged for review. Nothing is invented: if a value is not in the text it stays empty.

The trained model is saved with joblib in `artifacts/`; if it cannot be loaded (for example a
different scikit-learn version), the app retrains it from the labelled data automatically.

## 11. AI evaluation and results

Evaluation uses only documents that were not used for training (`python scripts/evaluate.py`).

**Record level (whole pipeline):**

| Test set | Labelled | Predicted | Matched | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| 7 real MIT outlines | 107 | 103 | 92 | 89.3% | 86.0% | 87.6% |
| 5 synthetic demo outlines | 49 | 49 | 49 | 100% | 100% | 100% |

| Test set | Type accuracy | Date accuracy | Week accuracy | Weight accuracy |
|---|---|---|---|---|
| Real outlines | 78.3% | no dates stated | 80.5% (41 cases) | 100% (29 cases) |
| Demo outlines | 95.9% | 100% (29 cases) | 100% (42 cases) | 100% (40 cases) |

**Line level - trained model vs keyword baseline (real test outlines):**

| System | Precision | Recall | F1 | Type accuracy |
|---|---|---|---|---|
| Trained model | 88.7% | 90.4% | 89.5% | 78.5% |
| Keyword baseline | 88.3% | 65.4% | 75.1% | 69.4% |

![Model vs baseline](../reports/figures/model_vs_baseline.png)

**Interpretation.** At almost the same precision, the trained detector finds many more
assessment lines than the keyword rule (recall 90% vs 65%), mainly lines without a percentage
(schedule rows such as "Midterm 1" or "Quiz 2"). Weights are always correct when found. Most
type errors on real outlines are between neighbouring categories: twelve weekly "discussion
post" items in one history outline were typed as Coursework instead of Assignment, and
"Final paper" was typed as Final Exam. Week errors come from items whose week is only given
by a heading two or more lines above. The demo outlines score perfectly because they were
written by the team in formats the pipeline was designed for; they show the date handling but
are not evidence of performance on unseen layouts.

**Error examples** (all from the test documents, see `reports/error_examples.csv`):

* *Correct:* CS210 "Assignment 1" gets the due date 20 Sep 2026, not the release date
  6 Sep 2026 written in the same sentence; "Quiz 1 in Week 4 and Quiz 2 in Week 9; each quiz is
  worth 5%" becomes two records with weeks 4 and 9 and 5% each.
* *Wrong name:* "Session 15: OT: Blockage; problem set 4 due" produced the name "OT" (taken
  from the session title) instead of "Problem set 4", so the record did not match.
* *Missed:* four "Week N analysis due" rows of a music outline were below the detection
  threshold; "Completion of mandatory finger exercises | 10%" was extracted as "Exercises".
* *Extra:* "Assignment due: Timeline proposals" created a second record named "Assignment".
* *Ambiguous dates:* 05/10/2026 is read as 5 October (day/month order from the configuration)
  and flagged for review; "draft due 7 October; final version due Oct 21" uses the last
  deadline and is flagged *multiple dates*; "Final Exam - TBA" keeps an empty date.

## 12. Application screenshots and results

![Dashboard](screenshots/01_dashboard.png)

![Upload and processing results](screenshots/10_upload_results.png)

![Review and correct](screenshots/12_review.png)

![Academic calendar](screenshots/03_calendar_month.png)

![Workload heatmap](screenshots/05_workload_heatmap.png)

![Export](screenshots/07_export.png)

## 13. Limitations

* Small labelled set (23 real outlines from one university); results on other layouts may be lower.
* English only; Arabic outlines are not supported.
* Real outlines rarely state dates, so date accuracy is mainly measured on synthetic outlines.
* The same assessment written with two different names stays as two records.
* Tables without borders or with wrapped cells may be split into several rows.
* OCR was verified with a mocked OCR engine; real scan quality depends on Tesseract.
* The workload score counts assessments; it does not know how long each one takes.

## 14. Ethical considerations

* **Data licensing:** only openly licensed outlines (CC BY-NC-SA 4.0) were collected, with
  attribution and URLs; synthetic files are clearly marked.
* **Privacy:** uploaded outlines are processed in memory, never stored or sent to external
  services; no student data is collected.
* **Responsible output:** values that are not in the outline are never invented; uncertain
  records are flagged; workload levels are described as indicators, not predictions of
  academic performance. Students remain responsible for checking official deadlines.
* **AI assistance:** any use of generative AI tools during development is documented in the
  AI Usage Report.

## 15. Conclusion

Deadline Radar shows that a small, explainable machine-learning model combined with careful
text cleaning and transparent rules can turn unstructured course outlines into a reliable
semester calendar. The complete Load-Validate-Clean-Explore-Visualize-Transform-Export-Summary
workflow is implemented, tested with 74 automated tests and evaluated on unseen documents
(F1 87.6% on real outlines). Future work: Arabic support, more labelled outlines from different
universities, a comparison with a pretrained language model, and reminders before deadlines.

## 16. References

1. ARTI303 lecture slides 1-14, Imam Abdulrahman Bin Faisal University, 2026 (Python, software engineering, NumPy, pandas, visualisation, preprocessing, NLP, MLOps).
2. MIT OpenCourseWare, https://ocw.mit.edu (course syllabi and calendars, CC BY-NC-SA 4.0); full list in `data/sources/sources.csv`.
3. Creative Commons, Attribution-NonCommercial-ShareAlike 4.0, https://creativecommons.org/licenses/by-nc-sa/4.0/
4. Pedregosa et al., Scikit-learn: Machine Learning in Python, JMLR 12, 2011; https://scikit-learn.org
5. PyMuPDF documentation, https://pymupdf.readthedocs.io
6. Streamlit documentation, https://docs.streamlit.io
7. Plotly Python documentation, https://plotly.com/python
8. Pydantic documentation, https://docs.pydantic.dev
9. python-docx documentation, https://python-docx.readthedocs.io
10. Tesseract OCR, https://github.com/tesseract-ocr/tesseract
11. RFC 5545, Internet Calendaring and Scheduling (iCalendar), IETF, 2009.

## 17. Individual contributions

| Member | Contribution (to be completed by each member) |
|---|---|
| Jana Ali Al Ramadhan - Dataset and Evaluation | [Collected the 40 outlines, labelled 23, ran the evaluation, wrote sections 7 and 11] |
|  Raseel Abdullah Aljabr - Processing Pipeline | [Load, validate and clean stages, sections 9] |
| Fatimah Aldarwish - AI Extraction | [Classifiers, extraction rules, baseline comparison, section 10] |
| Linah Mousa Nashir - Calendar and Visuals | [Week-to-date conversion, calendar, heatmaps, charts, exports] |
| Aseel Ehab Rasim Alashqar - App and Engineering | [Streamlit app, configuration, logging, tests, README, live demo] |

Timeline followed: data collection and labelling (Nov 11-17), core build (Nov 18-24),
evaluation, tests, report and slides (Nov 25 - Dec 1), final checks and submission (Dec 2-3).
