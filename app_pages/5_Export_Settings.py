"""PAGE 5 - Export and Settings: downloads, semester configuration, thresholds, courses, app information."""

import copy
import html
import json
from datetime import date

import pandas as pd
import streamlit as st
import yaml

from assets.icons import icon
from src.exporter import calendar_ics, export_file_name, records_csv, schedule_csv, weekly_csv
from src.theme import PRIMARY
from src.ui import (ORIGINAL_PREFIX, analysis, card_container, get_config, get_model, get_records, get_today,
                    page_header, section_title, set_records)
from src.utils import LOCAL_CONFIG_FILE, PROJECT_ROOT, load_config

METRICS_FILE = PROJECT_ROOT / "reports" / "metrics.json"
SOURCES_FILE = PROJECT_ROOT / "data" / "sources" / "sources.csv"
REAL = "real (MIT OpenCourseWare)"
DEMO = "synthetic (hand-written demo)"

config = get_config()
page_header("Export & Settings", "Download your schedule, adjust the semester and workload rules, and manage "
                                 "courses.", "settings")

tab_export, tab_semester, tab_workload, tab_courses, tab_about = st.tabs(
    ["Export", "Semester", "Workload rules", "Courses", "About the app"])

# =========================================================================== export
with tab_export:
    data = analysis()
    schedule, weekly = data["schedule"], data["weekly"]
    if schedule.empty:
        st.info("Nothing to export yet. Process some course outlines first.", icon=":material/info:")
    else:
        downloads = [
            ("Assessment schedule", "One row per assessment: course, item, type, date, week, weight, origin.",
             schedule_csv(schedule), export_file_name("schedule", "csv"), "text/csv", "list"),
            ("Weekly workload summary", "One row per semester week: counts by type, score and level.",
             weekly_csv(weekly), export_file_name("weekly_workload", "csv"), "text/csv", "chart"),
            ("Processed records (full)", "Every field, with evidence, confidence, flags and the original AI "
                                         "values next to your corrections.",
             records_csv(get_records()), export_file_name("processed_records", "csv"), "text/csv", "layers"),
            ("Calendar file (.ics)", "Import into Google Calendar, Outlook or Apple Calendar. Week-only items "
                                     "span their week.",
             calendar_ics(schedule, f"Deadline Radar - {config['semester']['name']}"),
             export_file_name("calendar", "ics"), "text/calendar", "calendar"),
        ]
        columns = st.columns(len(downloads))
        for column, (title, description, payload, file_name, mime, icon_name) in zip(columns, downloads):
            with column:
                with card_container():
                    st.html(f'<div class="dr-kpi-icon" style="background:#EEF0FF">{icon(icon_name, PRIMARY, 20)}'
                            f'</div><div class="dr-row-title" style="margin-top:8px">{title}</div>'
                            f'<div class="dr-row-sub" style="min-height:76px">{description}</div>')
                    st.download_button("Download", payload, file_name=file_name, mime=mime, type="primary",
                                       icon=":material/download:", width="stretch", key=f"dl_{file_name}")
        corrected = (get_records()["origin"] != "AI extracted").sum()
        st.caption(f"{len(schedule)} assessments, {corrected} corrected or added by you. Exports keep the AI values "
                   f"in the '{ORIGINAL_PREFIX}*' columns of the full records file.")
        section_title("Preview", "list", "assessment schedule")
        st.dataframe(pd.read_csv(pd.io.common.BytesIO(schedule_csv(schedule))), width="stretch",
                     hide_index=True, height=320)

# =========================================================================== semester
with tab_semester:
    semester = config["semester"]
    with st.form("semester_form"):
        col1, col2, col3 = st.columns(3)
        name = col1.text_input("Semester name", value=semester["name"])
        start = col2.date_input("First day of week 1", value=pd.Timestamp(semester["start_date"]).date(),
                                help="Week numbers ('Week 7') are converted to dates from this day.")
        weeks = col3.number_input("Number of weeks", min_value=8, max_value=30, value=int(semester["total_weeks"]))
        col4, col5 = st.columns(2)
        order = col4.radio("Read numeric dates like 05/10/2026 as", ["DMY", "MDY"], horizontal=True,
                           index=0 if semester["date_order"] == "DMY" else 1,
                           format_func=lambda value: "Day/Month (5 October)" if value == "DMY"
                           else "Month/Day (May 10)")
        today_value = col5.date_input("Today (for 'upcoming' and 'this week')", value=get_today(),
                                      help="Change this to preview another part of the semester in the demo.")
        if st.form_submit_button("Apply semester settings", type="primary"):
            config["semester"].update({"name": name, "start_date": start.isoformat(), "total_weeks": int(weeks),
                                       "date_order": order})
            st.session_state["today_override"] = None if today_value == date.today() else today_value
            st.success("Semester settings applied to this session.", icon=":material/check_circle:")
    st.caption("Changing the date order only affects documents processed after the change.")

# =========================================================================== workload
with tab_workload:
    workload = config["workload"]
    with st.form("workload_form"):
        st.markdown("**Workload level thresholds** (weekly score at which a level starts)")
        col1, col2, col3 = st.columns(3)
        moderate = col1.number_input("Moderate from", 1.0, 20.0, float(workload["levels"]["moderate"]), 0.5)
        high = col2.number_input("High from", 1.0, 30.0, float(workload["levels"]["high"]), 0.5)
        critical = col3.number_input("Critical from", 1.0, 40.0, float(workload["levels"]["critical"]), 0.5)
        st.markdown("**Extra points**")
        col4, col5, col6 = st.columns(3)
        exam_points = col4.slider("Per examination", 0.0, 3.0, float(workload["exam_extra_points"]), 0.5)
        same_day_points = col5.slider("Per extra assessment on the same day", 0.0, 3.0,
                                      float(workload["same_day_extra_points"]), 0.5)
        upcoming_days = col6.slider("'Upcoming' window (days)", 3, 30, int(config["dashboard"]["upcoming_days"]))
        if st.form_submit_button("Apply workload rules", type="primary"):
            if not moderate < high < critical:
                st.error("Thresholds must increase: Moderate < High < Critical.", icon=":material/error:")
            else:
                workload["levels"].update({"moderate": moderate, "high": high, "critical": critical})
                workload["exam_extra_points"] = exam_points
                workload["same_day_extra_points"] = same_day_points
                config["dashboard"]["upcoming_days"] = int(upcoming_days)
                st.success("Workload rules applied to this session.", icon=":material/check_circle:")

    save_col, reset_col = st.columns(2)
    if save_col.button("Save all settings as my defaults", icon=":material/save:", width="stretch",
                       help=f"Writes {LOCAL_CONFIG_FILE.name}, which is ignored by Git."):
        LOCAL_CONFIG_FILE.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        st.success(f"Saved to config/{LOCAL_CONFIG_FILE.name}.", icon=":material/check_circle:")
    if reset_col.button("Reset to the project defaults", icon=":material/restart_alt:", width="stretch"):
        if LOCAL_CONFIG_FILE.exists():
            LOCAL_CONFIG_FILE.unlink()
        st.session_state["config"] = copy.deepcopy(load_config())
        st.rerun()

# =========================================================================== courses
with tab_courses:
    records = get_records()
    if records.empty:
        st.info("No courses yet.", icon=":material/info:")
    else:
        summary = records.groupby("course").agg(assessments=("item", "count"),
                                                known_weight=("weight", "sum"),
                                                source=("source_file", "first")).reset_index()
        st.dataframe(summary, width="stretch", hide_index=True,
                     column_config={"known_weight": st.column_config.NumberColumn("Known weight", format="%.1f%%")})
        col1, col2 = st.columns(2)
        with col1:
            with card_container():
                st.markdown("**Rename a course**")
                old_name = st.selectbox("Course", summary["course"], key="rename_from")
                new_name = st.text_input("New name", value=old_name, key="rename_to")
                if st.button("Rename", icon=":material/edit:") and new_name.strip() and new_name != old_name:
                    records.loc[records["course"] == old_name, "course"] = new_name.strip()
                    set_records(records)
                    st.rerun()
        with col2:
            with card_container():
                st.markdown("**Remove a course**")
                remove_name = st.selectbox("Course", summary["course"], key="remove_course")
                confirm = st.checkbox("Yes, remove all of its assessments from this session")
                if st.button("Remove course", icon=":material/delete:", disabled=not confirm):
                    set_records(records[records["course"] != remove_name])
                    st.rerun()

# =========================================================================== about
with tab_about:
    model, model_message = get_model()
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        section_title("How Deadline Radar works", "sparkle")
        steps = [("Load", "Read PDF / Word files with PyMuPDF and python-docx; OCR fallback for scans."),
                 ("Validate", "Reject empty, scanned, damaged, duplicate or wrong files with a clear message."),
                 ("Clean", "Fix broken lines, ligatures, headers/footers; standardise dates; find sections."),
                 ("AI extraction", "TF-IDF + Logistic Regression detect assessment lines and predict their type."),
                 ("Transform", "Read names, dates, weeks and weights; merge duplicates; validate with Pydantic."),
                 ("Explore & visualise", "Unified calendar, weekly workload heatmap and warnings."),
                 ("Export", "CSV schedule, weekly summary, full records and an .ics calendar.")]
        st.html("".join(f'<div class="dr-list-row"><div class="dr-date-box"><b>{index}</b><span>step</span></div>'
                        f'<div><div class="dr-row-title">{name}</div><div class="dr-row-sub">{text}</div></div></div>'
                        for index, (name, text) in enumerate(steps, start=1)))
        section_title("Privacy", "shield")
        st.html('<p class="dr-row-sub" style="font-size:0.86rem">Uploaded files are processed in memory for this '
                'browser session only. They are not written to disk, not sent to any external service and are '
                'gone when the session ends. Only the exports you download leave the app.</p>')
    with right:
        section_title("AI model", "target")
        with card_container():
            if model is None:
                st.error(model_message)
            else:
                meta = model.metadata
                st.html(f"""<table style="width:100%;font-size:0.85rem">
<tr><td class="dr-muted" style="padding:3px 0">Algorithm</td><td>{html.escape(meta.get('algorithm', ''))}</td></tr>
<tr><td class="dr-muted" style="padding:3px 0">Trained</td><td>{html.escape(meta.get('trained_at', ''))}</td></tr>
<tr><td class="dr-muted" style="padding:3px 0">Training lines</td><td>{meta.get('detector_training_lines')}
 ({meta.get('detector_positive_lines')} assessment lines)</td></tr>
<tr><td class="dr-muted" style="padding:3px 0">Type examples</td><td>{meta.get('type_training_examples')}</td></tr>
<tr><td class="dr-muted" style="padding:3px 0">Strongest words</td>
<td>{html.escape(', '.join(word for word, _ in model.top_words(8)))}</td></tr></table>""")
                if model_message:
                    st.info(model_message)
        section_title("Evaluation on unseen outlines", "check")
        with card_container():
            if METRICS_FILE.exists():
                metrics = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
                rows = []
                for source, label in ((REAL, "Real MIT outlines"), (DEMO, "Synthetic demo outlines")):
                    if source in metrics:
                        records_metrics, lines = metrics[source]["records"], metrics[source]["lines"]
                        rows.append({"Test set": label, "Precision": records_metrics["precision"],
                                     "Recall": records_metrics["recall"], "F1": records_metrics["f1"],
                                     "Type accuracy": records_metrics["type_accuracy"],
                                     "Detector F1 (baseline)": f"{lines['detector_model']['f1']:.2f} "
                                                               f"({lines['detector_baseline']['f1']:.2f})"})
                st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
                st.caption("Full report: reports/evaluation_report.md (run python scripts/evaluate.py).")
            else:
                st.caption("Run python scripts/evaluate.py to create the evaluation report.")
        section_title("Data sources", "book")
        with card_container():
            if SOURCES_FILE.exists():
                sources = pd.read_csv(SOURCES_FILE)
                st.caption(f"{len(sources)} public course outlines from MIT OpenCourseWare "
                           f"({sources['license'].iloc[0]}), plus clearly marked synthetic sample outlines.")
                st.dataframe(sources[["source_id", "course_title", "term", "license", "syllabus_url"]],
                             hide_index=True, width="stretch", height=220,
                             column_config={"syllabus_url": st.column_config.LinkColumn("URL")})
