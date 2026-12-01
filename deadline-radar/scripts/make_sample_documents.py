"""Create the SYNTHETIC sample course outlines used for the live demo and for testing.

All courses, instructors and dates in these files are invented for testing only.
They are clearly marked "SYNTHETIC SAMPLE" in the footer of every page, so they can
never be confused with a real university document.

The five outlines deliberately use different styles, so the demo shows how the
pipeline copes with real-world variety:
  CS210   PDF, assessment table with exact dates, a publication date and a release date
  MATH241 PDF, weekly schedule table with week numbers only + separate grading list
  ARTI250 PDF, paragraph style, numeric dates (DD/MM/YYYY), an ambiguous date and a TBA exam
  PHYS102 Word (.docx), table with week, date, date range and weight columns
  ENGL205 PDF, list style, dates without a year, "15 percent", a date split across lines

It also creates broken files for testing the validation step:
  empty page, scanned (image only), corrupted bytes, wrong file type.

Run from the project root:
    python scripts/make_sample_documents.py
"""

import sys
from pathlib import Path

import pymupdf as fitz  # PyMuPDF
from docx import Document
from docx.shared import Pt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.pdf_builder import html_to_pdf  # noqa: E402

SAMPLE_DIR = PROJECT_ROOT / "data" / "sample"
INVALID_DIR = SAMPLE_DIR / "invalid"
FOOTER = "SYNTHETIC SAMPLE - invented course outline for testing Deadline Radar"
SCAN_DPI = 110

CS210_HTML = """
<h1>CS 210 - Data Structures</h1>
<p><b>Course outline, Fall 2026</b> | Instructor: Dr. Sample Instructor | Office hours: Mon and Wed 10:00-11:30</p>
<p>Last updated: August 15, 2026</p>
<h2>Course Description</h2>
<p>This course introduces fundamental data structures such as lists, stacks, queues, trees, heaps,
hash tables and graphs, together with the analysis of their running time. Students implement every
structure in Python and apply it to practical problems.</p>
<h2>Learning Outcomes</h2>
<p>- Analyse the time and space complexity of algorithms using Big-O notation.</p>
<p>- Implement and test linear and non-linear data structures.</p>
<p>- Choose an appropriate data structure for a given problem.</p>
<h2>Assessment Plan</h2>
<table>
<tr><th>Assessment</th><th>Weight</th><th>Due date</th></tr>
<tr><td>Quiz 1</td><td>5%</td><td>September 16, 2026</td></tr>
<tr><td>Assignment 1</td><td>10%</td><td>Sep 20, 2026</td></tr>
<tr><td>Quiz 2</td><td>5%</td><td>Oct 7, 2026</td></tr>
<tr><td>Midterm Exam</td><td>25%</td><td>Wednesday, October 14, 2026</td></tr>
<tr><td>Assignment 2</td><td>10%</td><td>Nov 1, 2026</td></tr>
<tr><td>Lab Test</td><td>10%</td><td>Nov 11, 2026</td></tr>
<tr><td>Assignment 3</td><td>10%</td><td>Nov 24, 2026</td></tr>
<tr><td>Final Exam</td><td>25%</td><td>To be announced by the registrar</td></tr>
</table>
<p>Assignment 1 will be released on September 6, 2026 and is due on September 20, 2026 at 11:59 pm.
All assignments are submitted through the learning management system.</p>
<h2>Late Submission Policy</h2>
<p>Late submissions lose 10% of the mark per day and are not accepted after three days.
Extensions are only given for documented emergencies.</p>
<h2>Academic Integrity</h2>
<p>You may discuss ideas with classmates, but all submitted code and reports must be your own work.
Copying from other students or online sources will be reported.</p>
"""

MATH241_HTML = """
<h1>MATH 241 - Linear Algebra</h1>
<p>Fall 2026 | Section 01 | Instructor: Dr. Example Lecturer</p>
<h2>Course Overview</h2>
<p>Linear algebra studies vectors, matrices and linear transformations. The course covers systems of
linear equations, determinants, vector spaces, eigenvalues and orthogonality, with applications in
data science and engineering.</p>
<h2>Grading</h2>
<p>- Weekly quizzes (4 quizzes): 20%</p>
<p>- Homework: 15%</p>
<p>- Midterm examination: 25%</p>
<p>- Final examination: 40%</p>
<p>Exam-style practice questions are posted every week; they are not graded.</p>
<h2>Weekly Schedule</h2>
<table>
<tr><th>Week</th><th>Topic</th><th>Assessment</th></tr>
<tr><td>1</td><td>Systems of linear equations</td><td>-</td></tr>
<tr><td>2</td><td>Row reduction and echelon forms</td><td>-</td></tr>
<tr><td>3</td><td>Matrix operations</td><td>Quiz 1</td></tr>
<tr><td>4</td><td>Matrix inverses</td><td>Homework 1 due</td></tr>
<tr><td>5</td><td>Determinants</td><td>Quiz 2</td></tr>
<tr><td>6</td><td>Vector spaces</td><td>Homework 2 due</td></tr>
<tr><td>7</td><td>Subspaces and span</td><td>-</td></tr>
<tr><td>8</td><td>Review</td><td>Midterm Examination</td></tr>
<tr><td>9</td><td>Linear independence</td><td>-</td></tr>
<tr><td>10</td><td>Bases and dimension</td><td>Quiz 3; Homework 3 due</td></tr>
<tr><td>11</td><td>Eigenvalues and eigenvectors</td><td>-</td></tr>
<tr><td>12</td><td>Diagonalisation</td><td>Homework 4 due</td></tr>
<tr><td>13</td><td>Orthogonality</td><td>-</td></tr>
<tr><td>14</td><td>Least squares</td><td>Quiz 4; Homework 5 due</td></tr>
<tr><td>15</td><td>Review</td><td>-</td></tr>
<tr><td>16-17</td><td>Final examination period</td><td>Final Examination (date set by the registrar)</td></tr>
</table>
<h2>Attendance</h2>
<p>Students missing more than 25% of lectures may be barred from the final examination.</p>
"""

ARTI250_HTML = """
<h1>ARTI 250 - Introduction to Machine Learning</h1>
<p>Fall 2026 | Lecturer: Dr. Placeholder Name | Teaching assistant: Example Assistant</p>
<p>Please note that this outline was published on 20/08/2026.</p>
<h2>About the Course</h2>
<p>Students learn supervised and unsupervised learning, model evaluation and the responsible use of
machine learning. Practical work uses Python, NumPy, pandas and scikit-learn.</p>
<h2>Course Assessment</h2>
<p>Quiz 1 will be held in Week 4 and Quiz 2 in Week 9; each quiz is worth 5% of the final grade.
Assignment 1 is released on 06/09/2026 and must be submitted by 20/09/2026. It is worth 5%.
Assignment 2 is due on 05/10/2026 and is worth 5%.</p>
<p>The midterm exam takes place on 15/10/2026 and counts for 20%.
Assignment 3 must be submitted on November 19, 2026, and accounts for 15%.</p>
<p>The course project has two parts: the project proposal (5%) is due on 25/10/2026 and the final
project report (15%) is due on 26/11/2026. Project presentations will take place during Week 15 (10%).</p>
<p>The final exam (15%) will be scheduled by the university; the date is TBA.</p>
<h2>Policies</h2>
<p>Each student may use two grace days for assignments during the semester. Work submitted after the
grace days receives a penalty of 20% per day.</p>
"""

ENGL205_HTML = """
<h1>ENGL 205 - Technical Writing</h1>
<p>Fall 2026 | Instructor: Prof. Demo Writer</p>
<p>Syllabus version 2, approved September 1, 2026.</p>
<h2>Course Description</h2>
<p>Technical Writing develops the writing and presentation skills needed in science and engineering:
memos, instructions, proposals, reports and oral presentations for different audiences.</p>
<h2>Major Assignments</h2>
<p>- Memo assignment (10 percent): due Sept. 18th.</p>
<p>- Instructions manual: draft due on the 7th of October; final version due Oct. 21st (15%).</p>
<p>- Oral presentation 1 (5%): week of October 26.</p>
<p>- Group project proposal (10%) due November 4, 2026.</p>
<p>- Peer review workshop participation (5%): Tuesday, November 10.</p>
<p>- Final group presentation (15%) on December 2, 2026.</p>
<p>- The final portfolio (25%) is due on November<br/>26, 2026.</p>
<p>- Weekly reading responses (15%) are submitted every Sunday.</p>
<p>Feedback on the memo will be returned on September 25.</p>
<h2>Classroom Policies</h2>
<p>Laptops are allowed for note taking. Respectful discussion is expected at all times.</p>
"""

PHYS102_PARAGRAPHS_BEFORE = [
    ("PHYS 102 - General Physics II", True),
    ("Fall 2026 course outline. Coordinator: Dr. Sample Physicist.", False),
    ("Document issued on 18 August 2026.", False),
    ("Course Description", True),
    ("Electricity and magnetism, circuits, waves and optics, with weekly laboratory sessions.", False),
    ("Assessment Schedule", True),
]
PHYS102_TABLE = [
    ["Assessment", "Week", "Date", "Weight"],
    ["Lab Report 1", "3", "10 Sep 2026", "3%"],
    ["Lab Report 2", "5", "24 Sep 2026", "3%"],
    ["Quiz 1", "6", "29 Sep 2026", "5%"],
    ["Midterm Exam", "8", "13 Oct 2026", "20%"],
    ["Lab Report 3", "9", "22 Oct 2026", "3%"],
    ["Quiz 2", "11", "3 Nov 2026", "5%"],
    ["Lab Report 4", "12", "12 Nov 2026", "3%"],
    ["Lab Report 5", "14", "25 Nov 2026", "3%"],
    ["Practical Exam", "17", "13-17 Dec 2026", "15%"],
    ["Final Exam", "17-18", "TBA", "40%"],
]
PHYS102_PARAGRAPHS_AFTER = [
    ("Laboratory Rules", True),
    ("Lab coats and closed shoes are required. Students who miss a lab session must attend a make-up "
     "session in the same week.", False),
]


def build_pdf_samples() -> None:
    samples = {
        "CS210_Data_Structures.pdf": CS210_HTML,
        "MATH241_Linear_Algebra.pdf": MATH241_HTML,
        "ARTI250_Intro_Machine_Learning.pdf": ARTI250_HTML,
        "ENGL205_Technical_Writing.pdf": ENGL205_HTML,
    }
    for file_name, html in samples.items():
        html_to_pdf(html, SAMPLE_DIR / file_name, footer=FOOTER)
        print(f"created {file_name}")


def build_docx_sample() -> None:
    document = Document()
    for text, is_heading in PHYS102_PARAGRAPHS_BEFORE:
        paragraph = document.add_paragraph()
        run = paragraph.add_run(text)
        run.bold = is_heading
        run.font.size = Pt(14 if is_heading else 11)
    table = document.add_table(rows=len(PHYS102_TABLE), cols=len(PHYS102_TABLE[0]))
    table.style = "Table Grid"
    for row_index, row in enumerate(PHYS102_TABLE):
        for column_index, value in enumerate(row):
            table.cell(row_index, column_index).text = value
    for text, is_heading in PHYS102_PARAGRAPHS_AFTER:
        paragraph = document.add_paragraph()
        paragraph.add_run(text).bold = is_heading
    document.add_paragraph(FOOTER)
    document.save(SAMPLE_DIR / "PHYS102_General_Physics_II.docx")
    print("created PHYS102_General_Physics_II.docx")


def build_invalid_samples() -> None:
    INVALID_DIR.mkdir(parents=True, exist_ok=True)

    empty = fitz.open()
    empty.new_page()
    empty.save(INVALID_DIR / "empty_outline.pdf")
    empty.close()

    # A "scanned" outline: page images only, no selectable text.
    source = fitz.open(SAMPLE_DIR / "CS210_Data_Structures.pdf")
    scanned = fitz.open()
    for page in source:
        image = page.get_pixmap(dpi=SCAN_DPI)
        new_page = scanned.new_page(width=page.rect.width, height=page.rect.height)
        new_page.insert_image(new_page.rect, pixmap=image)
    scanned.save(INVALID_DIR / "scanned_outline.pdf")
    scanned.close()
    source.close()

    valid_bytes = (SAMPLE_DIR / "MATH241_Linear_Algebra.pdf").read_bytes()
    (INVALID_DIR / "corrupted_outline.pdf").write_bytes(valid_bytes[:400] + b"\x00garbage" * 50)
    (INVALID_DIR / "renamed_text_file.pdf").write_text("This is a plain text file renamed to .pdf\n", encoding="utf-8")
    (INVALID_DIR / "notes.txt").write_text("Plain text notes are not a supported upload type.\n", encoding="utf-8")
    print("created invalid samples")


def main() -> None:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    build_pdf_samples()
    build_docx_sample()
    build_invalid_samples()


if __name__ == "__main__":
    main()
