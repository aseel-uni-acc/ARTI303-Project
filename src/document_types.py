"""Small data containers shared by the document-processing modules."""

from dataclasses import dataclass, field


class DocumentError(Exception):
    """A problem with an uploaded file that the student should see as a clear message."""


@dataclass
class TextUnit:
    """One piece of text from a document: a paragraph, a sentence or a table row.

    kind    -- "paragraph", "sentence", "table_row" or "ocr_line"
    header  -- for table rows: the header row of the same table (helps read a "Week" column)
    section -- the outline section the text belongs to (grading, schedule, policies ...)
    week_context -- week number of the schedule heading above this unit ("Week 7"), if any
    """

    text: str
    page: int
    kind: str = "paragraph"
    header: str = ""
    section: str = "general"
    week_context: int | None = None


@dataclass
class ExtractedDocument:
    """Everything the pipeline knows about one uploaded document."""

    file_name: str
    file_hash: str
    file_type: str
    page_count: int
    method: str                         # "text layer", "OCR" or "Word document"
    units: list[TextUnit] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def raw_text(self) -> str:
        return "\n".join(unit.text for unit in self.units)

    @property
    def character_count(self) -> int:
        return sum(len(unit.text) for unit in self.units)
