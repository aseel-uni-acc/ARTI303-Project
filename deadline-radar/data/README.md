# Deadline Radar - Dataset card

## Contents

| Folder / file | What it is | Source | License |
|---|---|---|---|
| `sources/ocw_course_slugs.txt` | the 40 course IDs that were collected | MIT OpenCourseWare | - |
| `sources/sources.csv` | one row per outline: ID, course title, term, syllabus URL, calendar URL, license, license URL, PDF path, access date | MIT OpenCourseWare | CC BY-NC-SA 4.0 |
| `raw/ocw_html/` | cleaned HTML of each syllabus + calendar page (headings, paragraphs, lists, tables) | MIT OpenCourseWare | CC BY-NC-SA 4.0 |
| `raw/ocw_pdf/` | the same content rendered as a PDF course outline with an attribution footer | adapted from MIT OCW | CC BY-NC-SA 4.0 |
| `evaluation/ground_truth_ocw.csv` | 298 hand-labelled assessments in 23 real outlines | labelled by the team | - |
| `evaluation/ground_truth_synthetic.csv` | 49 labelled assessments in the 5 demo outlines | written by the team | - |
| `evaluation/documents.csv` | every labelled document with its file, course, source type and train/test split | - | - |
| `training/generated_pdf/` + `ground_truth_generated.csv` | 45 template-generated synthetic outlines (506 assessments), training only | `scripts/generate_training_outlines.py`, seed 42 | - |
| `sample/` | 5 synthetic Fall 2026 demo outlines (4 PDF, 1 DOCX) and `processed_demo_assessments.csv` | written by the team | - |
| `sample/invalid/` | empty, scanned (image-only), corrupted, renamed and .txt files for validation tests | generated | - |

All synthetic documents carry the footer "SYNTHETIC SAMPLE" or "SYNTHETIC TRAINING OUTLINE";
the course names, instructors and dates in them are invented.

## How the real outlines were collected

`python scripts/collect_ocw_syllabi.py` downloads the public *Syllabus* page and, when it
exists, the *Calendar* page of each course in `sources/ocw_course_slugs.txt`, keeps only the
main content, writes `raw/ocw_html/<id>.html`, renders `raw/ocw_pdf/<id>.pdf` and records the
URL and the license read from the page in `sources/sources.csv` (accessed 30 Nov 2026). The
courses were chosen from recent OCW courses whose syllabus contains a grading breakdown, to
cover engineering, science, mathematics, economics and humanities.

**License:** MIT OpenCourseWare material is published under CC BY-NC-SA 4.0. It may be shared
and adapted for non-commercial purposes with attribution, and adaptations must use the same
license. This project is non-commercial coursework, every file keeps its source URL, and the
reformatted PDFs state the source and license in their header and footer.

**Limitations of the data:** one university (MIT) and English only; most MIT calendars use
session numbers instead of dates; course pages were reformatted to PDF by the script, so they
are cleaner than scanned or hand-made outlines. No personal data is included.

## Labelling guide (ground truth)

Columns: `doc_id, item, aliases, type, date, end_date, week, weight, evidence, notes`.

1. **One record per graded component that has its own name**: each row of a grading table
   ("Problem sets | 30%") and each scheduled deliverable ("Pset 2 due", "Quiz 1").
2. **Release events are not records** ("Pset 4 released", "Assignment 2 out").
3. **Repeated items with the same name in different weeks** are separate records
   ("Response paper" in weeks 1, 3, 4 ...).
4. **Weight** only when a percentage is written for that item. When the text gives a total and
   an "each" value, both are accepted (`30;10` for "Three assignments 30% (10% each)").
5. **Week** only when a week number is written in the line or in the week heading above it
   ("Week 3" heading, "ninth week"). Session / lecture numbers are not weeks.
6. **Date** only when a date is written (ISO format). Dates of exact-date items in the demo
   outlines also have the week derived from the semester calendar.
7. **Type**: the meaning, not only the word - "Midterm Quiz" = Midterm Exam, "Final Quiz" =
   Final Exam, generic "Exam 1" = Midterm Exam, participation/attendance = Coursework,
   hands-on labs and lab reports = Lab Assessment, essays/papers/problem sets = Assignment.
8. **Aliases** list other names used for the same item in the outline ("Final timelines" for
   "Final project"); the evaluation accepts any of them.
9. **Evidence** is a short snippet copied from the cleaned text; several snippets are separated
   by ` || `. The evidence is also used to create line labels for training.

After the first evaluation run on the training split, one labelling miss was found and
corrected (ocw_19 "Problem Set 9", printed as "9Due" in the PDF). The test split was not
changed after looking at results.

## Train / test split

`evaluation/documents.csv`: the 23 labelled real outlines were split with
`train_test_split(test_size=0.3, random_state=42)` into 16 training and 7 test documents
(test: ocw_01, ocw_02, ocw_14, ocw_16, ocw_20, ocw_26, ocw_30). The 5 demo outlines are test
only; the 45 generated outlines are training only; 17 real outlines are unlabelled.
