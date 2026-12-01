"""Build the PDF documents in docs/ from their Markdown sources.

    python scripts/build_docs.py

Creates
    docs/figures/architecture.png            system architecture diagram
    docs/Deadline_Radar_Technical_Guide.pdf  data sources, running, design, libraries, extending
    docs/Deadline_Radar_Project_Report.pdf   project report
    reports/Deadline_Radar_Evaluation_Report.pdf

The Markdown converter supports the subset used in these documents: headings, paragraphs,
bullet and numbered lists, tables, code blocks, images, bold, italic, inline code and links.
"""

import csv
import html
import re
import sys
from datetime import date
from pathlib import Path

import pymupdf as fitz
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, ListFlowable, ListItem, PageBreak,
                                PageTemplate, Paragraph, Preformatted, Spacer, Table, TableStyle)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

DOCS_DIR = PROJECT_ROOT / "docs"
FIGURES_DIR = DOCS_DIR / "figures"
LOGO = PROJECT_ROOT / "assets" / "logo.png"

INDIGO = colors.HexColor("#4F46E5")
NAVY = colors.HexColor("#111A3A")
INK = colors.HexColor("#0F172A")
INK_SECONDARY = colors.HexColor("#475569")
MUTED = colors.HexColor("#8A8F9C")
RULE = colors.HexColor("#E3E5EE")
SOFT = colors.HexColor("#EEF0FF")
CODE_BG = colors.HexColor("#F4F5FA")

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 18 * mm
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN
MAX_IMAGE_HEIGHT = PAGE_HEIGHT - 2 * MARGIN - 40 * mm

DOCUMENTS = [
    {"source": DOCS_DIR / "technical_guide.md", "output": DOCS_DIR / "Deadline_Radar_Technical_Guide.pdf",
     "title": "Deadline Radar", "subtitle": "Technical Guide",
     "summary": "Datasets and sources, how to run the app, how it was built, libraries, testing, evaluation "
                "and how to extend the project."},
    {"source": DOCS_DIR / "project_report.md", "output": DOCS_DIR / "Deadline_Radar_Project_Report.pdf",
     "title": "Deadline Radar", "subtitle": "Project Report - ARTI303 Final Project",
     "summary": "AI-Powered Academic Deadline Extraction and Workload Prediction System."},
    {"source": PROJECT_ROOT / "reports" / "evaluation_report.md",
     "output": PROJECT_ROOT / "reports" / "Deadline_Radar_Evaluation_Report.pdf",
     "title": "Deadline Radar", "subtitle": "AI Evaluation Report",
     "summary": "Results of the extraction system on held-out course outlines."},
]


# ------------------------------------------------------------------------------- fonts / styles

def register_fonts() -> tuple[str, str, str]:
    """Use Segoe UI when available (Windows), otherwise the built-in Helvetica."""
    fonts_dir = Path("C:/Windows/Fonts")
    candidates = {"regular": "segoeui.ttf", "bold": "segoeuib.ttf", "italic": "segoeuii.ttf",
                  "bolditalic": "segoeuiz.ttf"}
    if all((fonts_dir / name).exists() for name in candidates.values()):
        for key, name in candidates.items():
            pdfmetrics.registerFont(TTFont(f"DR-{key}", str(fonts_dir / name)))
        pdfmetrics.registerFontFamily("DR-regular", normal="DR-regular", bold="DR-bold",
                                      italic="DR-italic", boldItalic="DR-bolditalic")
        return "DR-regular", "DR-bold", "DR-italic"
    return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"


REGULAR, BOLD, ITALIC = register_fonts()
STYLES = {
    "body": ParagraphStyle("body", fontName=REGULAR, fontSize=9.6, leading=14, textColor=INK, spaceAfter=5),
    "h1": ParagraphStyle("h1", fontName=BOLD, fontSize=17, leading=21, textColor=NAVY, spaceBefore=4, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName=BOLD, fontSize=13.5, leading=18, textColor=INDIGO, spaceBefore=12,
                         spaceAfter=6),
    "h3": ParagraphStyle("h3", fontName=BOLD, fontSize=11, leading=15, textColor=NAVY, spaceBefore=9, spaceAfter=4),
    "cell": ParagraphStyle("cell", fontName=REGULAR, fontSize=8, leading=10.5, textColor=INK, alignment=TA_LEFT),
    "cell_head": ParagraphStyle("cell_head", fontName=BOLD, fontSize=8, leading=10.5, textColor=colors.white),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=8, leading=10.5, textColor=INK),
    "caption": ParagraphStyle("caption", fontName=ITALIC, fontSize=8, leading=11, textColor=MUTED, spaceAfter=8),
    "bullet": ParagraphStyle("bullet", fontName=REGULAR, fontSize=9.6, leading=13.5, textColor=INK),
}


# ------------------------------------------------------------------------------- architecture figure

ARCHITECTURE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 700" width="1200" height="700">
<style>
 text { font-family: Segoe UI, Inter, Arial, sans-serif; }
 .t { font-size: 17px; font-weight: 700; fill: #0F172A; }
 .s { font-size: 13px; fill: #475569; }
 .h { font-size: 14px; font-weight: 700; fill: #4F46E5; letter-spacing: 1px; }
</style>
<rect width="1200" height="700" fill="#FFFFFF"/>
<text x="30" y="40" class="h">INTERFACE</text>
<rect x="30" y="55" width="1140" height="86" rx="16" fill="#111A3A"/>
<text x="56" y="92" style="font-size:18px;font-weight:700;fill:#FFFFFF">Streamlit app  (app.py + app_pages/)</text>
<text x="56" y="120" style="font-size:14px;fill:#C9CEE6">Dashboard  |  Upload Courses  |  Academic Calendar  |  Workload Analytics  |  Export and Settings      (src/ui.py: theme, components, session state)</text>
<text x="30" y="186" class="h">PROCESSING PIPELINE  (src/pipeline.py)</text>
<g>
 <rect x="30" y="200" width="170" height="150" rx="14" fill="#EEF0FF" stroke="#C7CAFF"/>
 <text x="46" y="232" class="t">1. Load</text><text x="46" y="258" class="s">pdf_extractor</text>
 <text x="46" y="278" class="s">docx_extractor</text><text x="46" y="298" class="s">ocr_processor</text>
 <text x="46" y="328" class="s">+ validation</text>
 <rect x="218" y="200" width="170" height="150" rx="14" fill="#EEF0FF" stroke="#C7CAFF"/>
 <text x="234" y="232" class="t">2. Clean</text><text x="234" y="258" class="s">text_cleaner</text>
 <text x="234" y="278" class="s">sections, weeks</text><text x="234" y="298" class="s">sentences</text>
 <rect x="406" y="200" width="200" height="150" rx="14" fill="#4F46E5"/>
 <text x="422" y="232" style="font-size:17px;font-weight:700;fill:#FFFFFF">3. AI extraction</text>
 <text x="422" y="258" style="font-size:13px;fill:#E4E2FF">ai_model: TF-IDF +</text>
 <text x="422" y="278" style="font-size:13px;fill:#E4E2FF">Logistic Regression</text>
 <text x="422" y="298" style="font-size:13px;fill:#E4E2FF">ai_extractor</text>
 <text x="422" y="318" style="font-size:13px;fill:#E4E2FF">date_processor</text>
 <rect x="624" y="200" width="170" height="150" rx="14" fill="#EEF0FF" stroke="#C7CAFF"/>
 <text x="640" y="232" class="t">4. Transform</text><text x="640" y="258" class="s">duplicate_detector</text>
 <text x="640" y="278" class="s">data_validator</text><text x="640" y="298" class="s">(Pydantic)</text>
 <rect x="812" y="200" width="170" height="150" rx="14" fill="#EEF0FF" stroke="#C7CAFF"/>
 <text x="828" y="232" class="t">5. Analyse</text><text x="828" y="258" class="s">workload_analyzer</text>
 <text x="828" y="278" class="s">KPIs, warnings</text><text x="828" y="298" class="s">summary</text>
 <rect x="1000" y="200" width="170" height="150" rx="14" fill="#EEF0FF" stroke="#C7CAFF"/>
 <text x="1016" y="232" class="t">6. Output</text><text x="1016" y="258" class="s">visualization</text>
 <text x="1016" y="278" class="s">calendar_view</text><text x="1016" y="298" class="s">exporter (CSV, .ics)</text>
</g>
<g stroke="#4F46E5" stroke-width="3" fill="none">
 <path d="M200 275 H218"/><path d="M388 275 H406"/><path d="M606 275 H624"/><path d="M794 275 H812"/><path d="M982 275 H1000"/>
</g>
<text x="30" y="404" class="h">SHARED FOUNDATIONS</text>
<rect x="30" y="418" width="268" height="96" rx="14" fill="#F8F9FD" stroke="#E3E5EE"/>
<text x="46" y="450" class="t">models/assessment.py</text><text x="46" y="476" class="s">shared record: course, item, type,</text>
<text x="46" y="496" class="s">date, week, weight, evidence ...</text>
<rect x="318" y="418" width="268" height="96" rx="14" fill="#F8F9FD" stroke="#E3E5EE"/>
<text x="334" y="450" class="t">config/config.yaml + .env</text><text x="334" y="476" class="s">semester, thresholds, workload</text>
<text x="334" y="496" class="s">scoring, OCR, logging</text>
<rect x="606" y="418" width="268" height="96" rx="14" fill="#F8F9FD" stroke="#E3E5EE"/>
<text x="622" y="450" class="t">artifacts/ (joblib model)</text><text x="622" y="476" class="s">loaded at start; retrained</text>
<text x="622" y="496" class="s">automatically if needed</text>
<rect x="894" y="418" width="276" height="96" rx="14" fill="#F8F9FD" stroke="#E3E5EE"/>
<text x="910" y="450" class="t">utils.py + logging</text><text x="910" y="476" class="s">paths, config loading,</text>
<text x="910" y="496" class="s">console + rotating log file</text>
<text x="30" y="560" class="h">OFFLINE SCRIPTS  (scripts/)  AND TESTS</text>
<rect x="30" y="574" width="1140" height="96" rx="14" fill="#FFF7EC" stroke="#F5D9B0"/>
<text x="50" y="608" class="t">collect_ocw_syllabi  ->  hand labels  ->  generate_training_outlines  ->  train_model  ->  evaluate  ->  reports/</text>
<text x="50" y="640" class="s">make_sample_documents (demo + broken files)  |  save_demo_results  |  build_docs  |  tests/ (74 pytest tests incl. Streamlit smoke test)</text>
</svg>"""


def build_architecture_figure() -> Path:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    output = FIGURES_DIR / "architecture.png"
    document = fitz.open("svg", ARCHITECTURE_SVG.encode("utf-8"))
    document[0].get_pixmap(matrix=fitz.Matrix(2, 2)).save(str(output))
    document.close()
    return output


# ------------------------------------------------------------------------------- markdown -> flowables

def inline(text: str) -> str:
    """Convert inline Markdown to reportlab's mini-HTML."""
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r'<font face="Courier" color="#3730A3">\1</font>', text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<link href="\2" color="#4F46E5">\1</link>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])", r"<i>\1</i>", text)
    return text


def image_flowable(path: Path, caption: str) -> list:
    if not path.exists():
        return [Paragraph(f"[missing image: {html.escape(str(path.name))}]", STYLES["caption"])]
    width, height = ImageReader(str(path)).getSize()
    scale = min(CONTENT_WIDTH / width, MAX_IMAGE_HEIGHT / height)
    picture = Image(str(path), width=width * scale, height=height * scale)
    picture.hAlign = "CENTER"
    return [KeepTogether([picture, Paragraph(html.escape(caption), STYLES["caption"])])]


def table_flowable(rows: list[list[str]]) -> Table:
    columns = max(len(row) for row in rows)
    rows = [row + [""] * (columns - len(row)) for row in rows]
    def visible(cell: str) -> str:
        return re.sub(r"[`*]", "", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cell))

    lengths = [max(len(visible(row[index])) for row in rows) for index in range(columns)]
    weights = [min(max(length, 8), 60) for length in lengths]
    widths = [CONTENT_WIDTH * weight / sum(weights) for weight in weights]
    data = [[Paragraph(inline(cell), STYLES["cell_head"] if row_index == 0 else STYLES["cell"]) for cell in row]
            for row_index, row in enumerate(rows)]
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F8FC")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def code_flowable(lines: list[str]) -> Table:
    block = Preformatted("\n".join(lines), STYLES["code"])
    table = Table([[block]], colWidths=[CONTENT_WIDTH])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
                               ("BOX", (0, 0), (-1, -1), 0.5, RULE),
                               ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return table


def markdown_to_flowables(text: str, base_dir: Path, skip_first_heading: bool) -> list:
    flowables: list = []
    lines = text.splitlines()
    index = 0
    paragraph: list[str] = []
    first_heading_skipped = not skip_first_heading

    def flush_paragraph():
        if paragraph:
            flowables.append(Paragraph(inline(" ".join(paragraph)), STYLES["body"]))
            paragraph.clear()

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if stripped.startswith("```"):
            flush_paragraph()
            code_lines = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index])
                index += 1
            flowables += [code_flowable(code_lines), Spacer(1, 6)]
        elif stripped.startswith("#"):
            flush_paragraph()
            level = len(stripped) - len(stripped.lstrip("#"))
            title = stripped[level:].strip()
            if level == 1 and not first_heading_skipped:
                first_heading_skipped = True
            else:
                flowables.append(Paragraph(inline(title), STYLES[f"h{min(level, 3)}"]))
        elif stripped.startswith("|"):
            flush_paragraph()
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                cells = [cell.strip() for cell in lines[index].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                    rows.append(cells)
                index += 1
            flowables += [table_flowable(rows), Spacer(1, 8)]
            continue
        elif re.match(r"^!\[[^\]]*\]\([^)]+\)", stripped):
            flush_paragraph()
            caption, path = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", stripped).groups()
            flowables += image_flowable((base_dir / path).resolve(), caption)
        elif re.match(r"^\s*([*-]|\d+\.)\s+", line):
            flush_paragraph()
            ordered = bool(re.match(r"^\s*\d+\.", line))
            items = []
            while index < len(lines) and (re.match(r"^\s*([*-]|\d+\.)\s+", lines[index]) or
                                          (lines[index].startswith("  ") and lines[index].strip() and items)):
                current = lines[index]
                if re.match(r"^\s*([*-]|\d+\.)\s+", current):
                    items.append(re.sub(r"^\s*([*-]|\d+\.)\s+", "", current))
                else:
                    items[-1] += " " + current.strip()
                index += 1
            flowables.append(ListFlowable(
                [ListItem(Paragraph(inline(item), STYLES["bullet"]), leftIndent=12) for item in items],
                bulletType="1" if ordered else "bullet", start="1" if ordered else None,
                bulletFontName=REGULAR, bulletFontSize=8 if not ordered else 9.6,
                bulletColor=INDIGO, leftIndent=14, spaceAfter=6))
            continue
        elif stripped in ("---", "***"):
            flush_paragraph()
        elif not stripped:
            flush_paragraph()
        else:
            paragraph.append(stripped)
        index += 1
    flush_paragraph()
    return flowables


# ------------------------------------------------------------------------------- document template

def sources_table_markdown() -> str:
    rows = ["| ID | Course | Term | Pages used |", "|---|---|---|---|"]
    with open(PROJECT_ROOT / "data" / "sources" / "sources.csv", encoding="utf-8") as source_file:
        for row in csv.DictReader(source_file):
            pages = f"[syllabus]({row['syllabus_url']})"
            if row["calendar_url"]:
                pages += f", [calendar]({row['calendar_url']})"
            rows.append(f"| {row['source_id']} | {row['course_title']} | {row['term']} | {pages} |")
    return "\n".join(rows)


def build_document(spec: dict) -> Path:
    markdown = spec["source"].read_text(encoding="utf-8").replace("{{SOURCES_TABLE}}", sources_table_markdown())
    output = spec["output"]

    def draw_cover(canvas, _document):
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, stroke=0, fill=1)
        canvas.setFillColor(INDIGO)
        canvas.circle(PAGE_WIDTH - 40 * mm, PAGE_HEIGHT - 60 * mm, 70 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.HexColor("#6D5BF0"))
        canvas.circle(PAGE_WIDTH - 40 * mm, PAGE_HEIGHT - 60 * mm, 45 * mm, stroke=0, fill=1)
        canvas.drawImage(str(LOGO), MARGIN, PAGE_HEIGHT - 70 * mm, width=26 * mm, height=26 * mm, mask="auto")
        canvas.setFillColor(colors.white)
        canvas.setFont(BOLD, 34)
        canvas.drawString(MARGIN, PAGE_HEIGHT / 2 + 20 * mm, spec["title"])
        canvas.setFont(REGULAR, 17)
        canvas.setFillColor(colors.HexColor("#C9CEE6"))
        canvas.drawString(MARGIN, PAGE_HEIGHT / 2 + 6 * mm, spec["subtitle"])
        canvas.setFont(REGULAR, 11)
        text = canvas.beginText(MARGIN, PAGE_HEIGHT / 2 - 10 * mm)
        text.setFillColor(colors.HexColor("#AEB5D6"))
        for chunk in re.findall(r".{1,80}(?:\s|$)", spec["summary"]):
            text.textLine(chunk.strip())
        canvas.drawText(text)
        canvas.setFont(REGULAR, 10)
        canvas.setFillColor(colors.HexColor("#AEB5D6"))
        canvas.drawString(MARGIN, 30 * mm, "ARTI303 Programming for Artificial Intelligence - Final Project")
        canvas.drawString(MARGIN, 24 * mm, f"Imam Abdulrahman Bin Faisal University  |  {date.today():%d %B %Y}")
        canvas.restoreState()

    def draw_page(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.6)
        canvas.line(MARGIN, PAGE_HEIGHT - 12 * mm, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 12 * mm)
        canvas.drawImage(str(LOGO), MARGIN, PAGE_HEIGHT - 10.5 * mm, width=5 * mm, height=5 * mm, mask="auto")
        canvas.setFont(BOLD, 8.5)
        canvas.setFillColor(NAVY)
        canvas.drawString(MARGIN + 7 * mm, PAGE_HEIGHT - 9 * mm, f"Deadline Radar  -  {spec['subtitle']}")
        canvas.setFont(REGULAR, 8)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(PAGE_WIDTH - MARGIN, 10 * mm, f"Page {document.page}")
        canvas.restoreState()

    document = BaseDocTemplate(str(output), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                               topMargin=MARGIN + 2 * mm, bottomMargin=MARGIN, title=f"{spec['title']} - "
                               f"{spec['subtitle']}", author="Deadline Radar project team")
    frame = Frame(MARGIN, MARGIN, CONTENT_WIDTH, PAGE_HEIGHT - 2 * MARGIN - 2 * mm, id="content")
    document.addPageTemplates([PageTemplate(id="cover", frames=[frame], onPage=draw_cover),
                               PageTemplate(id="body", frames=[frame], onPage=draw_page)])
    from reportlab.platypus import NextPageTemplate
    story = [NextPageTemplate("body"), PageBreak()]
    story += markdown_to_flowables(markdown, spec["source"].parent, skip_first_heading=True)
    document.build(story)
    return output


def main() -> None:
    print("Figure:", build_architecture_figure())
    for spec in DOCUMENTS:
        print("PDF:", build_document(spec))


if __name__ == "__main__":
    main()
