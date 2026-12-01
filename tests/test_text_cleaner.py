"""CLEAN: fixing messy PDF text."""

from src.document_types import TextUnit
from src.text_cleaner import (assign_sections, clean_document_units, clean_text, detect_section,
                              remove_repeated_lines, split_sentences, standardise_dates)


def test_ligatures_hyphens_and_line_breaks_are_fixed():
    assert clean_text("ﬁnal assign-\nment is due\non Monday") == "final assignment is due on Monday"


def test_dates_and_weights_are_standardised():
    assert standardise_dates("due Sept. 18th and the 7th of October")[0] == "due Sep 18 and the 7 October"
    assert clean_text("Quiz (10 percent) and lab (5 %)") == "Quiz (10%) and lab (5%)"


def test_missing_space_before_due_is_restored():
    assert clean_text("Problem Set 9Due") == "Problem Set 9 Due"


def test_repeated_footer_is_removed_but_table_rows_are_kept():
    topics = ["Sorting", "Graphs", "Hashing"]
    units = []
    for page, topic in zip((1, 2, 3), topics):
        units += [TextUnit("CS101 Course Outline", page),
                  TextUnit(f"Lecture on {topic}", page),
                  TextUnit("Quiz at end of class", page, kind="table_row"),
                  TextUnit(f"Reading about {topic} and practice", page),
                  TextUnit(f"Page {page} of 3", page)]
    kept, removed = remove_repeated_lines(units, page_count=3)
    assert removed == 6                                   # 3 headers + 3 page numbers
    assert sum(unit.text == "Quiz at end of class" for unit in kept) == 3
    assert not any(unit.text.startswith(("Page", "CS101 Course")) for unit in kept)


def test_section_detection():
    assert detect_section("Grading Policy") == "grading"
    assert detect_section("Course Schedule") == "schedule"
    assert detect_section("Late Submission Policy") == "policies"
    assert detect_section("Homework: 15%") is None          # a list item, not a heading
    assert detect_section("The final exam is worth 40% of the grade.") is None


def test_week_heading_gives_week_context():
    units = assign_sections([TextUnit("Week 3: Recursion", 1), TextUnit("Quiz 1 due", 1),
                             TextUnit("Grading", 1), TextUnit("Homework 20%", 1)])
    assert units[1].week_context == 3
    assert units[3].week_context is None and units[3].section == "grading"


def test_sentence_split_keeps_abbreviations_and_ellipsis():
    assert split_sentences("Read ch. 3 first, e.g. the intro. Then submit HW 1.") == [
        "Read ch. 3 first, e.g. the intro.", "Then submit HW 1."]
    assert split_sentences("Lab Report 2 ... 9%") == ["Lab Report 2 ... 9%"]


def test_split_date_and_follow_up_weight_are_joined():
    units = [TextUnit("Assignment 2 is due on November", 1), TextUnit("19, 2026.", 1),
             TextUnit("Assignment 1 is due on 20/09/2026. It is worth 5%.", 1)]
    cleaned, report = clean_document_units(units, page_count=1)
    texts = [unit.text for unit in cleaned]
    assert "Assignment 2 is due on November 19, 2026." in texts
    assert "Assignment 1 is due on 20/09/2026. It is worth 5%." in texts
    assert report.split_dates_repaired == 1 and report.follow_up_sentences_merged == 1
