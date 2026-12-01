"""Shared Streamlit helpers: styling, reusable components and session state (Member E).

Pages stay short because everything they share lives here:
  * inject_styles()       - the visual theme (cards, sidebar, typography)
  * page_header(), kpi_card(), section_title(), empty_state(), badge() - components
  * get_config(), get_model(), get_records(), set_records(), analysis() - state and data
"""

import copy
import html
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from assets.icons import icon, svg_image
from assets.illustrations import EMPTY_CALENDAR, EMPTY_CHART, EMPTY_UPLOAD
from models.assessment import RECORD_COLUMNS, RecordOrigin
from src.data_validator import records_to_dataframe
from src.date_processor import SemesterCalendar
from src.pipeline import load_model
from src.theme import (BORDER, INK, INK_MUTED, INK_SECONDARY, LEVEL_COLORS, LEVEL_SOFT, LEVEL_TEXT, NAVY, PAGE,
                       PRIMARY, PRIMARY_SOFT, TYPE_COLORS)
from src.utils import PROJECT_ROOT, load_config, setup_logging
from src.workload_analyzer import (dashboard_kpis, prepare_schedule, semester_summary, weekly_workload,
                                   workload_warnings)

ASSETS_DIR = PROJECT_ROOT / "assets"
EDITABLE_FIELDS = ["item", "type", "date", "week", "weight"]
ORIGINAL_PREFIX = "ai_"

EMPTY_ILLUSTRATIONS = {"upload": EMPTY_UPLOAD, "calendar": EMPTY_CALENDAR, "chart": EMPTY_CHART}


# ------------------------------------------------------------------------------------- styling

def inject_styles() -> None:
    """Global CSS. Selectors use Streamlit's stable data-testid attributes."""
    st.html(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea, select {{
  font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
}}
.stApp {{ background: {PAGE}; }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1320px; }}
h1, h2, h3, h4 {{ color: {INK}; letter-spacing: -0.01em; }}

/* Sidebar */
[data-testid="stSidebar"] {{ background: {NAVY}; border-right: none; }}
[data-testid="stSidebar"] * {{ color: #C9CEE6; }}
[data-testid="stSidebarNav"] a, [data-testid="stSidebarNavLink"] {{ border-radius: 10px; margin: 2px 6px; }}
[data-testid="stSidebarNavLink"]:hover {{ background: rgba(255,255,255,0.06); }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{ background: rgba(124,118,255,0.22); }}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{ color: #FFFFFF !important; font-weight: 600; }}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,0.08); }}
[data-testid="stSidebarHeader"] {{ padding-top: 1.1rem; }}
[data-testid="stLogo"] {{ height: 2.6rem; max-width: 100%; }}
.dr-side-card {{ background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.08);
  border-radius: 14px; padding: 12px 14px; margin: 6px 4px 10px; font-size: 12.5px; line-height: 1.5; }}
.dr-side-card b {{ color: #FFFFFF; font-size: 13px; }}
.dr-side-bar {{ height: 6px; border-radius: 4px; background: rgba(255,255,255,0.12); margin-top: 8px; overflow: hidden; }}
.dr-side-bar span {{ display: block; height: 100%; background: #8B85FF; border-radius: 4px; }}

/* Buttons and inputs */
.stButton > button, .stDownloadButton > button {{ border-radius: 10px; font-weight: 600; padding: 0.45rem 1rem; }}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {{
  background: {PRIMARY}; border-color: {PRIMARY}; }}
[data-testid="stFileUploaderDropzone"] {{ border: 2px dashed #C7CAFF; background: #FAFAFF; border-radius: 16px;
  padding: 1.6rem; }}
[data-testid="stExpander"] {{ border: 1px solid {BORDER}; border-radius: 14px; background: #FFFFFF; }}
[data-testid="stDataFrame"], [data-testid="stDataEditor"] {{ border-radius: 12px; }}
[data-testid="stTabs"] button {{ font-weight: 600; }}
[data-testid="stMetric"] {{ background: #FFFFFF; border: 1px solid {BORDER}; border-radius: 14px; padding: 12px 16px; }}
[data-testid="stVerticalBlockBorderWrapper"] > div > [data-testid="stVerticalBlock"] {{ gap: 0.75rem; }}
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .dr-card-anchor) {{
  background: #FFFFFF; border-radius: 16px; border: 1px solid {BORDER};
  box-shadow: 0 1px 2px rgba(15,23,42,0.04), 0 6px 18px rgba(15,23,42,0.04); }}
[data-testid="stElementContainer"]:has(.dr-card-anchor) {{ display: none; }}

/* Components */
.dr-header {{ display: flex; align-items: center; gap: 14px; margin-bottom: 1.1rem; }}
.dr-header-icon {{ width: 46px; height: 46px; border-radius: 14px; background: {PRIMARY_SOFT};
  display: flex; align-items: center; justify-content: center; }}
.dr-header h1 {{ font-size: 1.65rem; font-weight: 800; margin: 0; padding: 0; line-height: 1.2; }}
.dr-header p {{ margin: 2px 0 0; color: {INK_SECONDARY}; font-size: 0.95rem; }}
.dr-card {{ background: #FFFFFF; border: 1px solid {BORDER}; border-radius: 16px; padding: 18px 20px;
  box-shadow: 0 1px 2px rgba(15,23,42,0.04), 0 6px 18px rgba(15,23,42,0.04); height: 100%; }}
.dr-kpi {{ display: flex; flex-direction: column; gap: 8px; min-height: 172px; padding: 16px 16px; }}
.dr-kpi-note {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.dr-summary {{ color: {INK_SECONDARY}; font-size: 0.9rem; margin: -4px 0 12px 29px; line-height: 1.5; }}
.dr-kpi-icon {{ width: 38px; height: 38px; border-radius: 11px; display: flex; align-items: center;
  justify-content: center; }}
.dr-kpi-value {{ font-size: 1.65rem; font-weight: 800; color: {INK}; line-height: 1; white-space: nowrap; }}
.dr-kpi-label {{ font-size: 0.82rem; color: {INK_SECONDARY}; font-weight: 500; }}
.dr-kpi-note {{ font-size: 0.75rem; color: {INK_MUTED}; }}
.dr-section {{ display: flex; align-items: center; gap: 9px; margin: 1.4rem 0 0.6rem; }}
.dr-section h3 {{ font-size: 1.08rem; font-weight: 700; margin: 0; padding: 0; }}
.dr-section span.dr-sub {{ color: {INK_MUTED}; font-size: 0.85rem; margin-left: 4px; }}
.dr-badge {{ display: inline-flex; align-items: center; gap: 5px; padding: 2px 9px; border-radius: 999px;
  font-size: 0.72rem; font-weight: 600; white-space: nowrap; }}
.dr-dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}
.dr-empty {{ text-align: center; padding: 26px 10px 18px; }}
.dr-empty h4 {{ margin: 6px 0 4px; font-size: 1.05rem; }}
.dr-empty p {{ color: {INK_SECONDARY}; font-size: 0.9rem; margin: 0 auto; max-width: 460px; }}
.dr-hero {{ background: linear-gradient(120deg, #4F46E5 0%, #6D5BF0 55%, #8B7BFF 100%); border-radius: 22px;
  padding: 26px 30px; color: #FFFFFF; display: flex; align-items: center; justify-content: space-between;
  gap: 20px; overflow: hidden; min-height: 210px; }}
.dr-hero h2 {{ color: #FFFFFF; font-size: 1.75rem; font-weight: 800; margin: 0 0 6px; }}
.dr-hero p {{ color: #E4E2FF; margin: 0; font-size: 0.97rem; max-width: 560px; line-height: 1.55; }}
.dr-hero-art {{ width: 340px; min-width: 260px; height: 210px; }}
.dr-chip {{ display: inline-flex; align-items: center; gap: 6px; background: rgba(255,255,255,0.16);
  border: 1px solid rgba(255,255,255,0.22); border-radius: 999px; padding: 4px 12px; font-size: 0.8rem;
  margin: 14px 8px 0 0; color: #FFFFFF; }}
.dr-list-row {{ display: flex; align-items: center; gap: 12px; padding: 10px 0; border-bottom: 1px solid #EEF0F5; }}
.dr-list-row:last-child {{ border-bottom: none; }}
.dr-date-box {{ width: 46px; min-width: 46px; height: 50px; border-radius: 12px; background: {PRIMARY_SOFT};
  display: flex; flex-direction: column; align-items: center; justify-content: center; line-height: 1.1; }}
.dr-date-box b {{ font-size: 1.05rem; color: {PRIMARY}; }}
.dr-date-box span {{ font-size: 0.66rem; color: {INK_SECONDARY}; text-transform: uppercase; font-weight: 600; }}
.dr-row-title {{ font-weight: 600; color: {INK}; font-size: 0.92rem; }}
.dr-row-sub {{ color: {INK_MUTED}; font-size: 0.78rem; }}
.dr-alert {{ display: flex; gap: 11px; align-items: flex-start; border-radius: 12px; padding: 11px 14px;
  margin-bottom: 8px; font-size: 0.88rem; line-height: 1.45; }}
.dr-legend {{ display: flex; flex-wrap: wrap; gap: 8px 16px; font-size: 0.8rem; color: {INK_SECONDARY}; }}
.dr-legend span {{ display: inline-flex; align-items: center; gap: 6px; }}
.dr-muted {{ color: {INK_MUTED}; font-size: 0.82rem; }}
.dr-doc-row {{ display: flex; align-items: center; gap: 12px; }}
.dr-doc-icon {{ width: 42px; height: 42px; border-radius: 11px; background: {PRIMARY_SOFT}; display: flex;
  align-items: center; justify-content: center; }}

/* Calendar */
.dr-cal {{ width: 100%; border-collapse: separate; border-spacing: 0; background: #FFFFFF; border-radius: 16px;
  overflow: hidden; border: 1px solid {BORDER}; table-layout: fixed; }}
.dr-cal th {{ background: #F8F9FD; color: {INK_SECONDARY}; font-size: 0.75rem; font-weight: 700; padding: 10px 6px;
  text-transform: uppercase; letter-spacing: 0.04em; border-bottom: 1px solid {BORDER}; }}
.dr-cal th.dr-weekcol, .dr-cal td.dr-weekcol {{ width: 92px; }}
.dr-cal td {{ vertical-align: top; height: 118px; padding: 6px; border-right: 1px solid #EEF0F5;
  border-bottom: 1px solid #EEF0F5; }}
.dr-cal td:last-child {{ border-right: none; }}
.dr-cal td.dr-out {{ background: #FAFBFD; }}
.dr-cal td.dr-out .dr-daynum {{ color: #C3C7D4; }}
.dr-cal td.dr-today {{ background: #F6F5FF; }}
.dr-cal td.dr-busy {{ box-shadow: inset 0 0 0 2px #E34948; }}
.dr-daynum {{ font-size: 0.8rem; font-weight: 600; color: {INK_SECONDARY}; display: flex; justify-content: space-between;
  align-items: center; margin-bottom: 4px; }}
.dr-today .dr-daynum b {{ background: {PRIMARY}; color: #FFFFFF; border-radius: 999px; padding: 1px 7px; }}
.dr-count {{ background: #E34948; color: #FFFFFF; border-radius: 999px; font-size: 0.66rem; padding: 0 6px;
  font-weight: 700; }}
.dr-ev {{ display: block; border-radius: 6px; padding: 2px 6px; margin-bottom: 3px; font-size: 0.71rem;
  font-weight: 600; line-height: 1.35; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.dr-ev.dr-upcoming {{ outline: 2px solid {INK}; outline-offset: -2px; }}
.dr-weekcol {{ background: #F8F9FD; }}
.dr-weeklabel {{ font-size: 0.72rem; font-weight: 700; color: {INK_SECONDARY}; }}
.dr-weekonly {{ display: block; border-radius: 6px; padding: 2px 6px; margin-top: 3px; font-size: 0.68rem;
  font-weight: 600; border: 1.5px dashed; background: #FFFFFF; white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; }}
.dr-weekview {{ display: grid; grid-template-columns: repeat(7, 1fr); gap: 8px; }}
.dr-weekday {{ background: #FFFFFF; border: 1px solid {BORDER}; border-radius: 14px; padding: 10px; min-height: 230px; }}
.dr-weekday.dr-today {{ border-color: {PRIMARY}; box-shadow: 0 0 0 2px #DCDAFF; }}
.dr-weekday h5 {{ font-size: 0.78rem; color: {INK_SECONDARY}; margin: 0 0 8px; font-weight: 700; }}
.dr-weekcard {{ border-radius: 10px; padding: 8px 9px; margin-bottom: 7px; font-size: 0.76rem; line-height: 1.35;
  border-left: 4px solid; background: #F8F9FD; color: {INK}; }}
.dr-weekcard small {{ color: {INK_MUTED}; display: block; }}
</style>""")


# ------------------------------------------------------------------------------------- components

def page_header(title: str, subtitle: str, icon_name: str) -> None:
    st.html(f"""<div class="dr-header"><div class="dr-header-icon">{icon(icon_name, PRIMARY, 24)}</div>
<div><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div></div>""")


def section_title(title: str, icon_name: str, subtitle: str = "") -> None:
    sub = f'<span class="dr-sub">{html.escape(subtitle)}</span>' if subtitle else ""
    st.html(f'<div class="dr-section">{icon(icon_name, PRIMARY, 20)}<h3>{html.escape(title)}</h3>{sub}</div>')


def kpi_card(label: str, value: Any, icon_name: str, color: str, note: str = "") -> str:
    """Return the HTML of one KPI card (several are placed in st.columns)."""
    soft = f"{color}1A"   # 10% opacity background
    note_html = f'<div class="dr-kpi-note">{html.escape(note)}</div>' if note else ""
    return (f'<div class="dr-card dr-kpi"><div class="dr-kpi-icon" style="background:{soft}">'
            f'{icon(icon_name, color, 20)}</div><div class="dr-kpi-value">{html.escape(str(value))}</div>'
            f'<div class="dr-kpi-label">{html.escape(label)}</div>{note_html}</div>')


def type_badge(assessment_type: str) -> str:
    color = TYPE_COLORS.get(assessment_type, INK_MUTED)
    return (f'<span class="dr-badge" style="background:{color}1F;color:{INK}">'
            f'<span class="dr-dot" style="background:{color}"></span>{html.escape(assessment_type)}</span>')


def level_badge(level: str) -> str:
    return (f'<span class="dr-badge" style="background:{LEVEL_SOFT.get(level, "#EEE")};'
            f'color:{LEVEL_TEXT.get(level, INK)}"><span class="dr-dot" style="background:'
            f'{LEVEL_COLORS.get(level, INK_MUTED)}"></span>{html.escape(level)}</span>')


def type_legend(types: list[str] | None = None) -> str:
    names = types or list(TYPE_COLORS)
    items = "".join(f'<span><span class="dr-dot" style="background:{TYPE_COLORS[name]}"></span>{name}</span>'
                    for name in names if name in TYPE_COLORS)
    return f'<div class="dr-legend">{items}</div>'


def empty_state(kind: str, title: str, message: str) -> None:
    art = svg_image(EMPTY_ILLUSTRATIONS.get(kind, EMPTY_CHART), "220px", "150px")
    art = art.replace("display:block", "display:block;margin:0 auto")
    st.html(f"""<div class="dr-card dr-empty">{art}
<h4>{html.escape(title)}</h4><p>{html.escape(message)}</p></div>""")


def alert(message: str, level: str) -> str:
    """Workload / conflict message with an icon and a text label (never colour alone)."""
    palette = {"Critical": ("#FBE3E3", "#9E1F1F", "flame"), "High": ("#FDEBE3", "#9A3F17", "alert"),
               "Conflict": ("#EEF0FF", "#3730A3", "layers"), "Moderate": ("#FFF4DA", "#7A5200", "info"),
               "Info": ("#F1F5F9", INK_SECONDARY, "info")}
    background, text, icon_name = palette.get(level, palette["Info"])
    return (f'<div class="dr-alert" style="background:{background};color:{text}">{icon(icon_name, text, 19)}'
            f'<div><b>{html.escape(level)}</b> - {html.escape(message)}</div></div>')


def card_container():
    """A white card container (st.container with border + styling hook)."""
    container = st.container(border=True)
    container.html('<span class="dr-card-anchor"></span>')
    return container


# ------------------------------------------------------------------------------------- state

@st.cache_resource(show_spinner="Loading the AI model ...")
def _cached_model(model_path: str):
    return load_model(load_config())


def get_config() -> dict[str, Any]:
    """Configuration for this browser session (Settings page changes only this copy)."""
    if "config" not in st.session_state:
        base = load_config()
        setup_logging(base)
        st.session_state["config"] = copy.deepcopy(base)
    return st.session_state["config"]


def get_model():
    config = get_config()
    return _cached_model(config["extraction"]["model_path"])


def get_today() -> date:
    return st.session_state.get("today_override") or date.today()


def get_records() -> pd.DataFrame:
    if "records" not in st.session_state:
        st.session_state["records"] = pd.DataFrame(columns=RECORD_COLUMNS)
    return st.session_state["records"]


def set_records(frame: pd.DataFrame, source: str | None = None) -> None:
    st.session_state["records"] = frame.reset_index(drop=True)
    if source:
        st.session_state["data_source"] = source


def add_original_values(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep the AI's original values next to the editable ones, so corrections are visible."""
    frame = frame.copy()
    for field in EDITABLE_FIELDS:
        frame[ORIGINAL_PREFIX + field] = frame[field]
    return frame


def records_from_results(results) -> pd.DataFrame:
    records = [record for result in results if result.ok for record in result.records]
    return add_original_values(records_to_dataframe(records))


def mark_corrections(frame: pd.DataFrame) -> pd.DataFrame:
    """Set the origin column: AI extracted / AI, corrected by user / Added manually."""
    frame = frame.copy()
    for index, row in frame.iterrows():
        if row.get("origin") == RecordOrigin.MANUAL.value:
            continue
        changed = False
        for field in EDITABLE_FIELDS:
            original = row.get(ORIGINAL_PREFIX + field)
            current = row.get(field)
            if pd.isna(original) and pd.isna(current):
                continue
            if field == "date":
                original = pd.to_datetime(original, errors="coerce")
                current = pd.to_datetime(current, errors="coerce")
                if pd.isna(original) and pd.isna(current):
                    continue
            if pd.isna(original) or pd.isna(current) or original != current:
                changed = True
                break
        frame.at[index, "origin"] = RecordOrigin.AI_CORRECTED.value if changed else RecordOrigin.AI.value
    return frame


def analysis() -> dict[str, Any]:
    """Schedule, weekly workload, warnings and KPIs for the current records and settings."""
    config = get_config()
    semester = SemesterCalendar.from_config(config)
    records = get_records()
    schedule = prepare_schedule(records, semester)
    weekly = weekly_workload(schedule, semester, config)
    warnings = workload_warnings(weekly, schedule)
    kpis = dashboard_kpis(schedule, weekly, semester, get_today(), config)
    return {"config": config, "semester": semester, "records": records, "schedule": schedule, "weekly": weekly,
            "warnings": warnings, "kpis": kpis, "summary": semester_summary(kpis, warnings)}


def sidebar_status() -> None:
    """Small semester card at the bottom of the sidebar."""
    config = get_config()
    semester = SemesterCalendar.from_config(config)
    today = get_today()
    week = semester.week_of(today)
    total = semester.total_weeks
    progress = 0 if not week else min(100, round(100 * week / total))
    week_text = f"Week {week} of {total}" if week and week <= total else ("Not started" if not week else "Finished")
    records = get_records()
    source = st.session_state.get("data_source", "none")
    source_text = {"none": "No outlines yet", "uploaded": "Your uploaded outlines",
                   "demo": "Demo outlines (synthetic)", "saved": "Saved demo results"}.get(source, source)
    with st.sidebar:
        st.html(f"""<div class="dr-side-card"><b>{html.escape(config['semester']['name'])}</b><br>
{week_text} &middot; {today:%a %d %b %Y}<div class="dr-side-bar"><span style="width:{progress}%"></span></div></div>
<div class="dr-side-card">{icon('layers', '#8B85FF', 15)} <b>{len(records)}</b> assessments<br>
<span style="font-size:11.5px">{html.escape(source_text)}</span></div>""")


def logo_path() -> Path:
    return ASSETS_DIR / "wordmark.png"


SAVED_DEMO_RESULTS = PROJECT_ROOT / "data" / "sample" / "processed_demo_assessments.csv"


def load_saved_demo_results() -> int:
    """Load the saved results of the synthetic demo outlines (works without the AI model)."""
    saved = pd.read_csv(SAVED_DEMO_RESULTS)
    saved["flags"] = saved["flags"].fillna("").map(lambda text: [flag for flag in str(text).split("; ") if flag])
    for column in ("date", "end_date"):
        saved[column] = pd.to_datetime(saved[column], errors="coerce")
    saved["week"] = pd.to_numeric(saved["week"], errors="coerce").astype("Int64")
    for column in ("needs_review", "confirmed"):
        saved[column] = saved[column].astype(str).str.lower().eq("true")
    set_records(add_original_values(saved), source="saved")
    return len(saved)
