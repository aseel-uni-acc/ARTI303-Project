# Deadline Radar - AI Usage Report

ARTI303 Final Project. This report lists the use of generative AI tools in the project.

## 1. Summary

* **Were generative AI tools used?** Yes.
* **Tools and versions:**
  * Claude (Anthropic, claude.ai, November-December 2026), used by Fatimah Aldarwish and Aseel Alashqar.
  * Gemini (Google, Pro plan, November-December 2026), used by Aseel Alashqar.
  * ChatGPT (OpenAI, November-December 2026), used by Jana Ali Al Ramadhan, Raseel Abdullah Aljabr and Linah Mousa Nashir.
* **Where AI was used:** choosing the project idea and planning the work; generating and
  explaining code for the AI extraction, processing pipeline and calendar parts; explaining the
  dataset and evaluation results; combining the modules, debugging and final checks; fixing the
  README and a failing test; drafting the presentation slides.
* **What AI did not do:** the trained models, the evaluation numbers and the screenshots come from
  running the project's own code (`scripts/train_model.py`, `scripts/evaluate.py`). No AI tool is
  used inside the application: Deadline Radar runs locally with scikit-learn models and needs no
  API key.

## 2. Prompt log

| # | Date | Member | Tool | Prompt (short summary) | Purpose |
|---|---|---|---|---|---|
| 1 | 2026-11-02 to 11-11 | Fatimah | Claude | Asked for project ideas and a plan for the chosen idea | Choose the topic ("Deadline Radar") and plan the work split |
| 2 | 2026-11-13 to 11-29 | Fatimah | Claude | Asked Claude to write the text preprocessing (placeholder tokens) and the two TF-IDF + Logistic Regression classifiers with saving and loading (`src/ai_model.py`) | Generate code for the AI models |
| 3 | 2026-11-13 to 11-29 | Fatimah | Claude | Asked Claude to write the keyword-rule baseline for comparison | Generate code for the baseline |
| 4 | 2026-11-13 to 11-29 | Fatimah | Claude | Asked Claude to write the extraction of assessment names, dates, weeks and weights from the detected lines (`src/ai_extractor.py`) | Generate code for the extraction |
| 5 | 2026-11-13 to 11-29 | Fatimah | Claude | Asked Claude to write the training script (`scripts/train_model.py`) | Generate code for training |
| 6 | 2026-12-05 | Fatimah | Claude | Pasted a failing pytest result; asked for README fixes | Fix a Windows line-ending problem (`.gitattributes`) and the README |
| 7 | 2026-12-05 | Fatimah | Claude | Asked for a draft presentation | Draft slides and speaker notes |
| 8 | 2026-12-05 | Jana | ChatGPT | Asked for an explanation of the dataset, ground truth annotations, and model evaluation results | Understand the dataset preparation and interpret the model's performance |
| 9 | 2026-12-05 | Raseel | ChatGPT | Asked ChatGPT to generate and explain code for the data processing pipeline | Generate code and understand the processing pipeline implementation |
| 10 | 2026-12-05 | Linah | ChatGPT | Asked ChatGPT to generate code for the project and explain the code and its functionality | Generate code and understand its implementation |
| 11 | 2026-12-05 | Aseel | Claude, Gemini | Asked to check the code for any errors | Debugging and final checking |

## 3. Suggestions received and decisions

| # | Suggestion (short) | Accepted / modified / rejected | Reason |
|---|---|---|---|
| 1 | Project idea "Deadline Radar" and five-part work split | Accepted | Useful to every student; fits the Document Processing category |
| 2 | `pdfplumber` and `dateparser` for reading PDFs and dates | Modified | PyMuPDF and regular expressions were used instead; `dateparser` matches words such as "may" |
| 3 | Generated code for the classifiers, baseline, extraction and training | Accepted | Worked as generated; checked with the unit tests and the evaluation |
| 4 | `.gitattributes` and README fixes | Accepted | The failing test passed on Windows afterwards |
| 5 | Presentation draft | Accepted, then reviewed by each presenter | Each member checks their own slides |

## 4. Verification of generated content

| # | What was verified | How | Result |
|---|---|---|---|
| 1 | AI extraction code | Unit tests in `tests/test_ai_extractor.py`; trained with `scripts/train_model.py` and evaluated on the 7 unseen test outlines with `scripts/evaluate.py` | Tests pass; detector F1 89.5% vs 75.1% for the keyword baseline |
| 2 | Numbers on the slides | Compared with `reports/metrics.json` and `reports/evaluation_report.md` | Match |
| 3 | Whole project | `python -m pytest` on Windows 11, Python 3.14 | 74 passed |

## 5. Corrections made

| # | Problem found | Correction |
|---|---|---|
| 1 | `test_empty_pdf_is_rejected` failed on Windows because Git converted line endings inside a PDF | Added `.gitattributes` |
| 2 | README clone command contained `< >`; it referred to a file that does not exist | Fixed |

## 6. Independent work statement

* **Jana Ali Al Ramadhan (Dataset and Evaluation):** I worked on dataset preparation and model evaluation. I used ChatGPT to understand the dataset, ground truth annotations, and model evaluation results.
* **Raseel Abdullah Aljabr (Processing Pipeline):** I worked on the processing pipeline, focusing on organizing the data processing steps and ensuring the pipeline works correctly.
* **Fatimah Aldarwish (AI Extraction):** the code for the AI part was generated with Claude. I
  reviewed it, ran the unit tests (`tests/test_ai_extractor.py` and the full suite, 74 passing on
  Windows), and checked the evaluation results of the trained model against the keyword baseline
  (`reports/evaluation_report.md`).
* **Linah Mousa Nashir (Calendar and Visuals):** I worked on developing the calendar and visual components of the project. I used ChatGPT to generate code and explain its functionality to help me understand the implementation.
* **Aseel Ehab Rasim Alashqar (App and Engineering):** the code for combining the libraries,
  linking the data, dividing the work, creating the reports and evaluating the work was a
  combination of my own work and help from Claude and Gemini.

## 7. Declaration

We confirm that this report lists all AI assistance used in the project.

Jana Ali Al Ramadhan · Raseel Abdullah Aljabr · Fatimah Aldarwish · Linah Mousa Nashir ·
Aseel Ehab Rasim Alashqar — December 5, 2026
