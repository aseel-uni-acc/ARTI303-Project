"""Generate SYNTHETIC course outlines that are used only to TRAIN the classifiers.

Why: 23 hand-labelled real outlines are not many examples for a text classifier, and
most real outlines have no exact dates. The generator writes outlines with many
different layouts, assessment names, date styles and "hard negative" sentences
(policy text that contains words such as exam, project or 10%), so the model learns
the difference between "Quiz 2 is on 12 Oct (5%)" and "Missed quizzes cannot be made up".

Because the generator knows what it wrote, the labels are exact. These files are never
used for testing; evaluation uses the real outlines and the hand-written samples.

Run from the project root (fixed random seed, so the output is reproducible):
    python scripts/generate_training_outlines.py
"""

import csv
import html
import random
import sys
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.pdf_builder import html_to_pdf  # noqa: E402

OUTPUT_DIR = PROJECT_ROOT / "data" / "training" / "generated_pdf"
LABELS_FILE = PROJECT_ROOT / "data" / "training" / "ground_truth_generated.csv"
NUMBER_OF_OUTLINES = 45
RANDOM_SEED = 42
FOOTER = "SYNTHETIC TRAINING OUTLINE - generated for model training only"
SEMESTER_STARTS = [date(2025, 1, 12), date(2025, 8, 24), date(2026, 1, 11), date(2026, 8, 23)]

SUBJECTS = ["Database Systems", "Operating Systems", "Computer Networks", "Calculus II", "Statistics for Data Science",
            "Digital Logic Design", "Software Engineering", "Organic Chemistry", "Microeconomics", "Human Anatomy",
            "Artificial Intelligence", "Computer Vision", "Thermodynamics", "Business Communication",
            "Discrete Mathematics", "Web Development", "Cyber Security", "Data Mining", "Signals and Systems",
            "Cell Biology", "Probability Theory", "Marketing Principles", "Embedded Systems", "Numerical Methods"]
CODES = ["CS", "IT", "MATH", "STAT", "EE", "CHEM", "ECON", "BIO", "AI", "CE", "BUS", "PHYS", "DS"]

# name templates per assessment type; {n} = number
ITEM_TEMPLATES = {
    "Quiz": ["Quiz {n}", "Short Quiz {n}", "Online Quiz {n}", "Quiz #{n}", "In-class Quiz {n}", "Pop Quiz {n}"],
    "Assignment": ["Assignment {n}", "Homework {n}", "Problem Set {n}", "HW {n}", "Programming Assignment {n}",
                   "Written Assignment {n}", "Essay {n}", "Case Study {n}", "Worksheet {n}", "Reading Response {n}"],
    "Project": ["Course Project", "Final Project", "Project Proposal", "Project Milestone {n}", "Group Project",
                "Capstone Project Report", "Project Progress Report", "Term Project"],
    "Midterm Exam": ["Midterm Exam", "Midterm Examination", "Mid-term Test", "Midterm {n}", "Mid-semester Exam",
                     "Exam {n}", "Hour Exam {n}"],
    "Final Exam": ["Final Exam", "Final Examination", "Comprehensive Final Exam", "Final Test"],
    "Practical Exam": ["Practical Exam", "Practical Test", "Lab Practical Exam", "Practical Examination",
                       "OSCE Practical"],
    "Lab Assessment": ["Lab Report {n}", "Lab {n}", "Laboratory Report {n}", "Lab Quiz {n}", "Lab Assignment {n}",
                       "Lab Test"],
    "Presentation": ["Presentation", "Oral Presentation", "Group Presentation", "Poster Presentation",
                     "Seminar Presentation", "Final Presentation", "Project Presentation"],
    "Coursework": ["Participation", "Class Participation", "Attendance and Participation", "Tutorial Participation",
                   "Discussion Board", "Coursework", "Online Activities", "Weekly Reflections"],
    "Other": ["Peer Evaluation", "Mid-semester Check-in", "Research Ethics Certificate", "Reading Log",
              "Professional Portfolio"],
}

NEGATIVE_SENTENCES = [
    "Late assignments lose 10% of the mark for each day they are late.",
    "Missed quizzes cannot be made up without an official excuse.",
    "Exams are closed book unless the instructor states otherwise.",
    "Students who miss more than 25% of the classes may be barred from the final exam.",
    "The project-based approach of this course encourages teamwork and creativity.",
    "Office hours are held every Tuesday from 1:00 to 3:00 pm.",
    "All submissions must be uploaded to the learning management system as PDF files.",
    "Academic integrity violations will result in a grade of zero for the assignment.",
    "Lab safety training must be completed before the first laboratory session.",
    "Exam-style practice questions are posted every week and are not graded.",
    "A grade of 60% or higher is required to pass the course.",
    "Use of calculators is permitted during quizzes and exams.",
    "Students should bring a laptop to every lab session.",
    "Group members will evaluate each other at the end of the project.",
    "Make-up exams are only offered for documented medical emergencies.",
    "The final grade is calculated from the weighted average of all components.",
    "Reading assignments should be completed before each lecture.",
    "Please read the assignment instructions carefully before starting.",
    "Your presentation skills will improve throughout the semester.",
    "This course was last revised on {pub_date}.",
    "Outline approved by the department on {pub_date}.",
    "Assignment {n} will be released on {date} on the course website.",
    "Solutions to Problem Set {n} will be posted after the deadline.",
    "Quiz {n} results will be announced in the following lecture.",
    "Homework {n} is released today and will be discussed in the tutorial.",
    "Grades: A = 90% and above, B = 80% to 89%, C = 70% to 79%.",
    "Recordings of the lectures are available within 24 hours.",
    "Students are encouraged to form study groups for the exams.",
    "The textbook is available in the library and as an e-book.",
    "There is no curve; everyone can earn an A.",
]
DESCRIPTION_SENTENCES = [
    "This course introduces the core ideas of {subject} with many practical examples.",
    "Students will apply {subject} methods to real problems through projects and labs.",
    "By the end of the course students will be able to explain and use the main concepts of {subject}.",
    "Lectures are supported by weekly tutorials and laboratory sessions.",
    "Prerequisite: an introductory course in mathematics or programming.",
]
TOPICS = ["Introduction", "Foundations", "Core concepts", "Case studies", "Applications", "Review session",
          "Advanced topics", "Modelling", "Tools and techniques", "Guest lecture", "Problem solving",
          "Data and evidence", "Design principles", "Revision", "Project work"]


def format_date(day: date, rng: random.Random, include_year: bool = True) -> str:
    styles = ["%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y", "%d/%m/%Y", "%Y-%m-%d", "%A, %B %d, %Y",
              "%a %d %b %Y"]
    no_year_styles = ["%B %d", "%b %d", "%d %B", "%d %b", "%a, %b %d"]
    style = rng.choice(styles if include_year else no_year_styles)
    text = day.strftime(style)
    return text.replace(" 0", " ").lstrip("0") if not style.startswith("%Y") else text


def make_items(rng: random.Random, semester_start: date) -> list[dict]:
    """Choose a realistic set of assessments with weights that add up to 100."""
    plan = []
    counts = {"Quiz": rng.choice([0, 2, 3, 4]), "Assignment": rng.choice([0, 2, 3, 4, 5]),
              "Project": rng.choice([0, 1, 1, 2]), "Midterm Exam": rng.choice([0, 1, 1, 2]),
              "Final Exam": rng.choice([0, 1, 1, 1]), "Practical Exam": rng.choice([0, 0, 1]),
              "Lab Assessment": rng.choice([0, 0, 2, 3]), "Presentation": rng.choice([0, 1]),
              "Coursework": rng.choice([0, 1]), "Other": rng.choice([0, 0, 0, 1])}
    for assessment_type, count in counts.items():
        templates = ITEM_TEMPLATES[assessment_type]
        numbered = [t for t in templates if "{n}" in t]
        if count >= 2 and numbered:
            template = rng.choice(numbered)
            names = [template.format(n=number) for number in range(1, count + 1)]
        else:
            names = rng.sample([t.replace(" {n}", "").replace("{n}", "") for t in templates],
                               k=min(count, len(templates)))
        for name in names:
            plan.append({"item": name, "type": assessment_type})
    if not plan:
        plan.append({"item": "Final Exam", "type": "Final Exam"})

    raw_weights = [rng.randint(2, 8) * (3 if item["type"] in ("Final Exam", "Midterm Exam", "Project") else 1)
                   for item in plan]
    total = sum(raw_weights)
    weights = [max(1, round(100 * weight / total)) for weight in raw_weights]
    weights[-1] += 100 - sum(weights)
    for item, weight in zip(plan, weights):
        item["weight"] = weight if weight > 0 else None

    for item in plan:
        week = rng.randint(2, 15)
        if item["type"] == "Final Exam":
            week = rng.choice([16, 17])
        elif item["type"] == "Midterm Exam":
            week = rng.randint(6, 10)
        day = semester_start + timedelta(days=(week - 1) * 7 + rng.randint(0, 4))
        item["week"] = week
        item["date"] = day
    plan.sort(key=lambda item: item["week"])
    return plan


def build_outline(index: int, rng: random.Random) -> tuple[str, list[dict]]:
    semester_start = rng.choice(SEMESTER_STARTS)
    subject = rng.choice(SUBJECTS)
    code = f"{rng.choice(CODES)} {rng.randint(100, 499)}"
    items = make_items(rng, semester_start)
    publication_date = semester_start - timedelta(days=rng.randint(5, 30))
    parts = [f"<h1>{code} - {subject}</h1>",
             f"<p>Course outline | Instructor: Dr. Example {index}</p>"]
    if rng.random() < 0.5:
        parts.append(f"<p>Last updated: {format_date(publication_date, rng)}</p>")
    parts.append("<h2>" + rng.choice(["Course Description", "Overview", "About this course"]) + "</h2>")
    parts.append("<p>" + " ".join(s.format(subject=subject) for s in rng.sample(DESCRIPTION_SENTENCES, 3)) + "</p>")

    labels: list[dict] = []
    grading_style = rng.choice(["table", "list", "paragraph", "table_with_dates"])
    schedule_style = rng.choice(["week_table", "date_table", "session_table", "week_headings", "none"])
    show_week_in_grading = grading_style == "table_with_dates"

    # ---------------- grading section
    parts.append("<h2>" + rng.choice(["Assessment", "Grading", "Grading Policy", "Assessment Plan",
                                      "Course Requirements"]) + "</h2>")
    if grading_style in ("table", "table_with_dates"):
        header = ["Assessment", "Weight"] + (["Due date"] if show_week_in_grading else [])
        rows = ["<tr>" + "".join(f"<th>{cell}</th>" for cell in header) + "</tr>"]
        for item in items:
            cells = [item["item"], f"{item['weight']}%"]
            evidence = f"{item['item']} | {item['weight']}%"
            if show_week_in_grading:
                use_tba = item["type"] == "Final Exam" and rng.random() < 0.4
                date_text = "TBA" if use_tba else format_date(item["date"], rng)
                cells.append(date_text)
                evidence += f" | {date_text}"
                item["date_known"] = not use_tba
            rows.append("<tr>" + "".join(f"<td>{html.escape(cell)}</td>" for cell in cells) + "</tr>")
            item["evidence_grading"] = evidence
        parts.append("<table>" + "".join(rows) + "</table>")
    elif grading_style == "list":
        for item in items:
            separator = rng.choice([": ", " - ", " ... ", " ("])
            line = f"{item['item']}{separator}{item['weight']}%" + (")" if separator == " (" else "")
            parts.append(f"<p>- {html.escape(line)}</p>")
            item["evidence_grading"] = line
    else:
        for item in items:
            release_day = item["date"] - timedelta(days=rng.randint(7, 14))
            template = rng.choice([
                "The {name} is worth {w}% of the final grade.",
                "{name} counts for {w}% of the course mark.",
                "There will be a {name_lower} worth {w}% of the grade.",
                "{name} ({w}%) assesses the material covered in class.",
                "{name} is released on {release} and must be submitted by {due}; it is worth {w}%.",
                "{name} will be posted on {release} and is due on {due} ({w}%).",
            ])
            sentence = template.format(name=item["item"], name_lower=item["item"].lower(), w=item["weight"],
                                       release=format_date(release_day, rng), due=format_date(item["date"], rng))
            if "{due}" in template:
                item["date_known"] = True
            parts.append(f"<p>{html.escape(sentence)}</p>")
            item["evidence_grading"] = sentence
    parts.append("<p>" + html.escape(rng.choice(NEGATIVE_SENTENCES).format(
        n=rng.randint(1, 5), date=format_date(semester_start + timedelta(days=30), rng),
        pub_date=format_date(publication_date, rng))) + "</p>")

    # ---------------- schedule section
    if schedule_style != "none":
        parts.append("<h2>" + rng.choice(["Course Schedule", "Weekly Schedule", "Calendar", "Tentative Schedule"])
                     + "</h2>")
    if schedule_style in ("week_table", "date_table", "session_table"):
        first_header = {"week_table": "Week", "date_table": "Date", "session_table": "Session"}[schedule_style]
        rows = [f"<tr><th>{first_header}</th><th>Topic</th><th>Assessment</th></tr>"]
        for week in range(1, 17):
            week_items = [item for item in items if item["week"] == week]
            topic = rng.choice(TOPICS)
            if schedule_style == "week_table":
                first_cell = str(week)
            elif schedule_style == "date_table":
                first_cell = format_date(semester_start + timedelta(days=(week - 1) * 7), rng, include_year=False)
            else:
                first_cell = str(week * 2)
            assessment_cell = "; ".join(
                f"{item['item']} {rng.choice(['due', '', '(in class)', 'due'])}".strip() for item in week_items)
            if not week_items and rng.random() < 0.15:
                assessment_cell = f"Assignment {rng.randint(1, 4)} released"
            rows.append(f"<tr><td>{first_cell}</td><td>{topic}</td><td>{html.escape(assessment_cell)}</td></tr>")
            for item in week_items:
                item["evidence_schedule"] = f"{first_cell} | {topic} | {assessment_cell}"
                if schedule_style == "week_table":
                    item["week_known"] = True
        parts.append("<table>" + "".join(rows) + "</table>")
    elif schedule_style == "week_headings":
        for week in range(1, 17):
            parts.append(f"<h3>Week {week}: {rng.choice(TOPICS)}</h3>")
            for item in [item for item in items if item["week"] == week]:
                line = rng.choice(["{name} due", "Assignment due: {name}", "{name}", "{name} on {date}"]).format(
                    name=item["item"], date=format_date(item["date"], rng))
                parts.append(f"<p>{html.escape(line)}</p>")
                item["evidence_schedule"] = line
                item["week_known"] = True
                if "{date}" in line or " on " in line:
                    item["date_known"] = True

    # ---------------- policies
    parts.append("<h2>" + rng.choice(["Policies", "Course Policies", "Late Work", "Academic Integrity"]) + "</h2>")
    for sentence in rng.sample(NEGATIVE_SENTENCES, 4):
        parts.append("<p>" + html.escape(sentence.format(
            n=rng.randint(1, 5), date=format_date(semester_start + timedelta(days=40), rng),
            pub_date=format_date(publication_date, rng))) + "</p>")

    for item in items:
        evidences = [item.get("evidence_grading", ""), item.get("evidence_schedule", "")]
        labels.append({
            "item": item["item"], "type": item["type"],
            "date": item["date"].isoformat() if item.get("date_known") else "",
            "week": item["week"] if item.get("week_known") or item.get("date_known") else "",
            "weight": item["weight"], "evidence": " || ".join(e for e in evidences if e),
        })
    return "\n".join(parts), labels


def main() -> None:
    rng = random.Random(RANDOM_SEED)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    all_labels = []
    for index in range(1, NUMBER_OF_OUTLINES + 1):
        doc_id = f"gen_{index:02d}"
        outline_html, labels = build_outline(index, rng)
        html_to_pdf(outline_html, OUTPUT_DIR / f"{doc_id}.pdf", footer=FOOTER)
        for label in labels:
            all_labels.append({"doc_id": doc_id, "aliases": "", "end_date": "", "notes": "generated", **label})
    fields = ["doc_id", "item", "aliases", "type", "date", "end_date", "week", "weight", "evidence", "notes"]
    with open(LABELS_FILE, "w", newline="", encoding="utf-8") as label_file:
        writer = csv.DictWriter(label_file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_labels)
    print(f"Generated {NUMBER_OF_OUTLINES} outlines with {len(all_labels)} labelled assessments")


if __name__ == "__main__":
    main()
