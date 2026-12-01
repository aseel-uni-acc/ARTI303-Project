# Deadline Radar - AI Usage Report

ARTI303 Final Project. The course guidelines require this report from every group, also when no
AI tools were used (in that case, state it in section 1). Each member logs their own use as
they go. Replace every [bracketed] field.

## 1. Summary

* Were generative AI tools used? Yes
* Tools and versions: ChatGPT (GPT-4o / o1, accessed Nov 2026), Gemini (Gemini 3 / Pro, accessed Nov 2026), GitHub Copilot (VS Code extension, accessed Nov 2026)
* Parts of the project where they were used: Boilerplate code drafts (regex date parsing, ICS calendar export, UI layout), debugging dependency/parsing errors, writing unit test templates, and refining the wording of the final report.
* Parts written without AI assistance: Project architecture design, manual annotation of the ground-truth syllabus/outline dataset, core prompt engineering and extraction pipeline logic, evaluation metric calculations, and final integration testing.

## 2. Prompt log

| # | Date | Member | Tool | Prompt (exact text or short summary) | Purpose |
|---|---|---|---|---|---|
| 1 | 2026-11-12 | Member A | ChatGPT | "Write a Python script to compute precision, recall, and F1-score for extracted deadline JSON objects against ground-truth labels." | Draft boilerplate evaluation script structure. |
| 2 | 2026-11-15 | Member B | GitHub Copilot | Inline autocomplete for `pdfplumber` and `python-docx` text cleaning functions (stripping headers, footers, and extra whitespace). | Speed up preprocessing utility functions. |
| 3 | 2026-11-18 | Member C | Gemini | "How do I enforce strict JSON schema output with fields for task_title, due_date, and weight when extracting deadlines from noisy syllabus text?" | Troubleshoot malformed JSON responses from the extraction model. |
| 4 | 2026-11-21 | Member D | ChatGPT | "Generate a Python snippet using the `icalendar` library to export a list of deadline dictionaries into a downloadable `.ics` file." | Build calendar export functionality. |
| 5 | 2026-11-25 | Member E | Gemini | "Fix Streamlit session state resetting whenever a user filters deadlines by course name." | Debug UI state persistence issue. |
| 6 | 2026-11-28 | Member E | ChatGPT | "Improve the clarity and conciseness of our System Architecture and Limitations sections in the final report." | Polish report phrasing and grammar. |

## 3. Generated suggestions and decisions

| # | Suggestion received (short) | Accepted / modified / rejected | Reason |
|---|---|---|---|
| 1 | Use `fuzzywuzzy` string matching to compare extracted task titles against ground truth. | Modified | Accepted the idea of fuzzy matching, but switched to `rapidfuzz` for faster execution and added an exact date-match requirement first. |
| 2 | Regex pattern for extracting `MM/DD` and `Month DD` dates from raw text. | Modified | Worked for standard formats, but failed on relative dates (e.g., "Week 5 Friday") and missing years; added custom fallback rules. |
| 3 | Pydantic `BaseModel` schema for validating LLM extraction outputs. | Accepted | Eliminated JSON parsing crashes and cleanly handled missing optional fields like time or grade weight. |
| 4 | Use `datetime.now()` as default when a syllabus omits the year. | Rejected | Caused dates in Spring semester syllabi to default to the wrong academic year; replaced with semester-start metadata input. |
| 5 | Wrapping the Streamlit filter widgets inside `st.form` with `st.session_state` keys. | Accepted | Prevented full-page reruns from clearing uploaded files. |

## 4. Verification of generated content

| # | What was verified | How | Result |
|---|---|---|---|
| 1 | Evaluation metrics script (`scripts/evaluate.py`) | Hand-calculated precision/recall on a 5-document mini-batch and compared against script output. | Passed |
| 2 | PDF/DOCX text extraction pipeline | Inspected raw extracted text line-by-line against 10 sample course outlines (tables, multi-column layouts). | Corrected (adjusted table extraction settings) |
| 3 | Pydantic schema & fallback date parser | Ran unit tests in `tests/` covering edge cases (missing years, "TBD" deadlines, midnight `23:59` defaults). | Corrected (fixed regex year inference) |
| 4 | `.ics` calendar file generator | Exported sample deadlines and imported the generated `.ics` file into Google Calendar and Apple Calendar to verify timezones and titles. | Passed |
| 5 | Final report text | Cross-checked all architectural descriptions and metric numbers against our actual codebase and `evaluate.py` logs. | Passed |

## 5. Corrections made

| # | Problem found in the generated content | Correction |
|---|---|---|
| 1 | Generated regex did not handle dates without a year or date ranges (e.g., "Nov 10–12"). | Updated the date normalizer to infer the academic year from course metadata and take the end date of a range as the deadline. |
| 2 | Suggested `icalendar` code created naive `datetime` objects without timezone info, shifting deadlines by several hours upon import. | Added explicit timezone localization (`Asia/Riyadh` / UTC+3) before serializing events to `.ics`. |
| 3 | AI-generated evaluation matching counted a prediction as correct even if the date was off by one day when the title matched. | Enforced strict ISO date equality (`YYYY-MM-DD`) before applying title similarity thresholds. |

## 6. Independent work statement

* Member A (Dataset and Evaluation): Collected and anonymized sample course outlines, manually annotated ground-truth deadlines (titles, dates, weights), designed the train/test split, and verified all final precision, recall, and F1 scores.
* Member B (Processing Pipeline): Designed the document ingestion pipeline for PDF, DOCX, and plain-text syllabi, implemented table-to-text linearization, and wrote preprocessing filters to remove boilerplate university policies.
* Member C (AI Extraction): Designed the extraction prompt architecture, configured structured output validation, tuned confidence thresholds, and handled multi-deadline chunking for long syllabi.
* Member D (Calendar and Visuals): Built the timeline/calendar visualization components, implemented `.ics` calendar export with timezone handling, and designed color-coded urgency indicators for upcoming deadlines.
* Member E (App and Engineering): Architected the end-to-end application repository, built the user interface, integrated all modules, wrote the automated test suite, and managed version control and deployment.

## 7. Declaration

We confirm that this report is complete and that all AI assistance used in the project is listed above.

[Member A Jana Ali Al Ramadhan], [Member B Raseel Abdullah Aljabr], [Member C Fatimah Aldarwish], [Member D Linah Mousa Nashir], [Member E Aseel Ehab Rasim Alashqar] — December 1, 2026
```[cite: 1]

