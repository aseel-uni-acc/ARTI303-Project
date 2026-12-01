"""Collect public course outlines from MIT OpenCourseWare (Member A: dataset).

For every course listed in data/sources/ocw_course_slugs.txt this script:
  1. downloads the public "Syllabus" page and, when it exists, the "Calendar" page,
  2. keeps only the useful content (headings, paragraphs, lists and tables),
  3. saves a cleaned HTML copy in data/raw/ocw_html/,
  4. renders a PDF course outline in data/raw/ocw_pdf/ with an attribution footer,
  5. records the URL, title and license of every source in data/sources/sources.csv.

MIT OpenCourseWare content is published under the Creative Commons
Attribution-NonCommercial-ShareAlike 4.0 license (CC BY-NC-SA 4.0), which allows
non-commercial reuse and adaptation with attribution. The script reads the
license link from each page so the sources file reflects what the page states.

Run from the project root:
    python scripts/collect_ocw_syllabi.py
"""

import csv
import html
import logging
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.pdf_builder import html_to_pdf  # noqa: E402

SLUG_FILE = PROJECT_ROOT / "data" / "sources" / "ocw_course_slugs.txt"
SOURCES_CSV = PROJECT_ROOT / "data" / "sources" / "sources.csv"
HTML_DIR = PROJECT_ROOT / "data" / "raw" / "ocw_html"
PDF_DIR = PROJECT_ROOT / "data" / "raw" / "ocw_pdf"

BASE_URL = "https://ocw.mit.edu/courses"
REQUEST_TIMEOUT_SECONDS = 30
PAUSE_BETWEEN_REQUESTS_SECONDS = 1.0  # be polite to the public server
USER_AGENT = "DeadlineRadar-coursework-dataset-collector/1.0"

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


class OutlineHTMLParser(HTMLParser):
    """Collect headings, paragraphs, list items and table rows from a page.

    Only the <main> part of the page is kept so menus and footers are ignored.
    """

    BLOCK_TAGS = {"p", "li", "h1", "h2", "h3", "h4", "h5"}

    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[tuple[str, object]] = []
        self._inside_main = False
        self._skip_depth = 0
        self._current_tag: str | None = None
        self._buffer: list[str] = []
        self._table_rows: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "main":
            self._inside_main = True
        if not self._inside_main:
            return
        if tag in {"script", "style", "nav", "button"}:
            self._skip_depth += 1
        elif tag == "table":
            self._table_rows = []
        elif tag == "tr" and self._table_rows is not None:
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []
        elif tag == "br":
            self._append_text(" ")
        elif tag in self.BLOCK_TAGS and self._cell is None:
            self._flush_block()
            self._current_tag = tag
            self._buffer = []

    def handle_endtag(self, tag: str) -> None:
        if not self._inside_main:
            return
        if tag == "main":
            self._flush_block()
            self._inside_main = False
        elif tag in {"script", "style", "nav", "button"}:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif tag in {"td", "th"} and self._cell is not None and self._row is not None:
            self._row.append(_normalise_space("".join(self._cell)))
            self._cell = None
        elif tag == "tr" and self._row is not None and self._table_rows is not None:
            if any(cell for cell in self._row):
                self._table_rows.append(self._row)
            self._row = None
        elif tag == "table" and self._table_rows is not None:
            if self._table_rows:
                self.blocks.append(("table", self._table_rows))
            self._table_rows = None
        elif tag == self._current_tag:
            self._flush_block()

    def handle_data(self, data: str) -> None:
        if self._inside_main and self._skip_depth == 0:
            self._append_text(data)

    def _append_text(self, text: str) -> None:
        if self._cell is not None:
            self._cell.append(text)
        elif self._current_tag is not None:
            self._buffer.append(text)

    def _flush_block(self) -> None:
        if self._current_tag is None:
            return
        text = _normalise_space("".join(self._buffer))
        if text:
            kind = "heading" if self._current_tag.startswith("h") else self._current_tag
            self.blocks.append((kind, text))
        self._current_tag = None
        self._buffer = []


def _normalise_space(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def download_page(url: str) -> str | None:
    """Download a web page and return its HTML, or None when it is not available."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        logger.warning("HTTP %s for %s", error.code, url)
    except (urllib.error.URLError, TimeoutError) as error:
        logger.warning("Could not download %s (%s)", url, error)
    return None


def read_page_title(page_html: str) -> str:
    match = re.search(r"<title>(.*?)</title>", page_html, re.S)
    title = _normalise_space(match.group(1)) if match else ""
    # Titles look like "Syllabus | Course Name | MIT OpenCourseWare"
    parts = [part.strip() for part in title.split("|")]
    return parts[1] if len(parts) >= 3 else title


def read_license(page_html: str) -> tuple[str, str]:
    match = re.search(r'href="(https?://creativecommons.org/licenses/([a-z\-]+)/([\d.]+)/?[^"]*)"', page_html)
    if not match:
        return "See page footer", ""
    url, code, version = match.groups()
    return f"CC {code.upper()} {version}", url


def blocks_to_html(blocks: list[tuple[str, object]]) -> str:
    """Convert parsed blocks back into simple, printable HTML."""
    parts: list[str] = []
    for kind, content in blocks:
        if kind == "heading":
            parts.append(f"<h3>{html.escape(str(content))}</h3>")
        elif kind == "li":
            parts.append(f"<p>- {html.escape(str(content))}</p>")
        elif kind == "p":
            parts.append(f"<p>{html.escape(str(content))}</p>")
        elif kind == "table":
            rows_html = []
            for row_index, row in enumerate(content):  # type: ignore[arg-type]
                cell_tag = "th" if row_index == 0 else "td"
                cells = "".join(f"<{cell_tag}>{html.escape(cell)}</{cell_tag}>" for cell in row)
                rows_html.append(f"<tr>{cells}</tr>")
            parts.append("<table>" + "".join(rows_html) + "</table>")
    return "\n".join(parts)


def collect_course(slug: str, source_number: int) -> dict | None:
    """Download one course and build its outline PDF. Returns a sources.csv row."""
    syllabus_url = f"{BASE_URL}/{slug}/pages/syllabus/"
    calendar_url = f"{BASE_URL}/{slug}/pages/calendar/"

    syllabus_html = download_page(syllabus_url)
    if not syllabus_html:
        logger.error("Skipping %s: syllabus page not available", slug)
        return None
    time.sleep(PAUSE_BETWEEN_REQUESTS_SECONDS)
    calendar_html = download_page(calendar_url)
    time.sleep(PAUSE_BETWEEN_REQUESTS_SECONDS)

    syllabus_parser = OutlineHTMLParser()
    syllabus_parser.feed(syllabus_html)
    blocks = [("heading", "Syllabus")] + syllabus_parser.blocks

    if calendar_html:
        calendar_parser = OutlineHTMLParser()
        calendar_parser.feed(calendar_html)
        if calendar_parser.blocks:
            blocks += [("heading", "Calendar")] + calendar_parser.blocks

    title = read_page_title(syllabus_html)
    license_name, license_url = read_license(syllabus_html)
    source_id = f"ocw_{source_number:02d}"
    term_match = re.search(r"(fall|spring|summer|january-iap)-(\d{4})$", slug)
    term = f"{term_match.group(1).title()} {term_match.group(2)}" if term_match else ""

    header = (
        f"<h1>{html.escape(title)}</h1>"
        f"<p class='note'>Source: MIT OpenCourseWare, {html.escape(term)}. "
        f"{html.escape(syllabus_url)}. License: {html.escape(license_name)}. "
        "Reformatted as a PDF course outline for the Deadline Radar dataset.</p>"
    )
    body_html = header + blocks_to_html(blocks)

    HTML_DIR.mkdir(parents=True, exist_ok=True)
    (HTML_DIR / f"{source_id}.html").write_text(body_html, encoding="utf-8")
    footer = f"{source_id} | MIT OpenCourseWare | {license_name}"
    html_to_pdf(body_html, PDF_DIR / f"{source_id}.pdf", footer=footer)
    logger.info("Saved %s: %s", source_id, title)

    return {
        "source_id": source_id,
        "course_title": title,
        "term": term,
        "provider": "MIT OpenCourseWare",
        "syllabus_url": syllabus_url,
        "calendar_url": calendar_url if calendar_html else "",
        "license": license_name,
        "license_url": license_url,
        "pdf_file": f"data/raw/ocw_pdf/{source_id}.pdf",
        "accessed": time.strftime("%Y-%m-%d"),
    }


def main() -> None:
    slugs = [line.strip() for line in SLUG_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    logger.info("Collecting %d course outlines", len(slugs))
    rows = []
    for number, slug in enumerate(slugs, start=1):
        row = collect_course(slug, number)
        if row:
            rows.append(row)

    SOURCES_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(SOURCES_CSV, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    logger.info("Wrote %d sources to %s", len(rows), SOURCES_CSV)


if __name__ == "__main__":
    main()
