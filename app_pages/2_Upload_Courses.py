"""PAGE 2 - Upload Courses: upload, name, process, inspect and correct course outlines."""

import html
import uuid

import pandas as pd
import streamlit as st

from assets.icons import icon
from models.assessment import ASSESSMENT_TYPE_VALUES, RecordOrigin
from src.ai_extractor import describe_flags
from src.ai_model import preprocess_text
from src.data_validator import validate_records
from src.pipeline import process_documents
from src.theme import PRIMARY
from src.ui import (ORIGINAL_PREFIX, empty_state, get_config, get_model,
                    get_records, load_saved_demo_results, mark_corrections, page_header, records_from_results,
                    section_title, set_records)
from src.utils import PROJECT_ROOT, file_fingerprint, guess_course_name

SAMPLE_DIR = PROJECT_ROOT / "data" / "sample"
INVALID_DIR = SAMPLE_DIR / "invalid"
SAVED_DEMO_RESULTS = SAMPLE_DIR / "processed_demo_assessments.csv"
DEMO_COURSE_NAMES = {
    "CS210_Data_Structures.pdf": "CS210 Data Structures",
    "MATH241_Linear_Algebra.pdf": "MATH241 Linear Algebra",
    "ARTI250_Intro_Machine_Learning.pdf": "ARTI250 Machine Learning",
    "PHYS102_General_Physics_II.docx": "PHYS102 Physics II",
    "ENGL205_Technical_Writing.pdf": "ENGL205 Technical Writing",
}
TEXT_PREVIEW_CHARACTERS = 6000
AI_VIEW_MIN_PROBABILITY = 0.2
BYTES_PER_KB = 1024

config = get_config()
st.session_state.setdefault("staged", {})
st.session_state.setdefault("uploader_key", 0)
st.session_state.setdefault("results", [])
st.session_state.setdefault("upload_messages", [])

page_header("Upload Courses", "Add your course outlines (PDF or Word), name each course, then let the AI "
                              "extract every assessment.", "upload")


def stage_file(name: str, content: bytes, course: str | None = None) -> str | None:
    """Add a file to the list of documents to process. Returns a message if it was not added."""
    staged = st.session_state["staged"]
    fingerprint = file_fingerprint(content) if content else uuid.uuid4().hex
    if fingerprint in staged:
        return f"'{name}' was already uploaded (same content as '{staged[fingerprint]['name']}'), so it was skipped."
    if len(staged) >= config["upload"]["max_files"]:
        return f"'{name}' was not added: the limit is {config['upload']['max_files']} documents at a time."
    staged[fingerprint] = {"name": name, "bytes": content, "course": course or guess_course_name(name),
                           "size": len(content)}
    return None


def run_processing() -> None:
    staged = st.session_state["staged"]
    model, model_message = get_model()
    if model is None:
        st.error(model_message)
        return
    files = [(item["name"], item["bytes"], item["course"]) for item in staged.values()]
    progress = st.progress(0.0, text="Starting ...")

    def report(position: int, total: int, file_name: str) -> None:
        progress.progress((position - 1) / total, text=f"Reading and analysing {file_name} ({position}/{total})")

    results = process_documents(files, config, model, progress=report)
    progress.progress(1.0, text="Done")
    st.session_state["results"] = results
    set_records(records_from_results(results), source="uploaded" if st.session_state.get("data_source") != "demo"
                else "demo")
    st.rerun()   # refresh the sidebar counters and the other tabs with the new records


tab_upload, tab_text, tab_review = st.tabs(["1. Upload and process", "2. Extracted text", "3. Review and correct"])

# ============================================================================== 1. upload
with tab_upload:
    left, right = st.columns([1, 1.25], gap="large")
    with left:
        section_title("Add outlines", "upload")
        uploaded = st.file_uploader(
            "Drop PDF or DOCX course outlines here", type=config["upload"]["allowed_extensions"],
            accept_multiple_files=True, key=f"uploader_{st.session_state['uploader_key']}",
            help=f"Up to {config['upload']['max_files']} files, {config['upload']['max_file_size_mb']} MB each. "
                 "Files are processed in memory and are not stored on disk.")
        if uploaded:
            messages = [stage_file(file.name, file.getvalue()) for file in uploaded]
            st.session_state["upload_messages"] = [message for message in messages if message]
            st.session_state["data_source"] = "uploaded"
            st.session_state["uploader_key"] += 1
            st.rerun()
        for message in st.session_state["upload_messages"]:
            st.warning(message, icon=":material/content_copy:")

        st.html('<p class="dr-muted" style="margin:10px 0 6px">No outlines at hand? Use the synthetic demo outlines '
                f'(five invented Fall 2026 courses in different formats).</p>')
        demo_col, broken_col = st.columns(2)
        if demo_col.button("Load demo outlines", icon=":material/auto_stories:", width="stretch"):
            for path in sorted(SAMPLE_DIR.glob("*.*")):
                if path.suffix.lower() in (".pdf", ".docx"):
                    stage_file(path.name, path.read_bytes(), DEMO_COURSE_NAMES.get(path.name))
            st.session_state["data_source"] = "demo"
            st.session_state["upload_messages"] = []
            st.rerun()
        if broken_col.button("Add problem files", icon=":material/bug_report:", width="stretch",
                             help="Empty, scanned, corrupted and renamed files, to show the validation messages."):
            for path in sorted(INVALID_DIR.glob("*.pdf")):
                stage_file(path.name, path.read_bytes(), "Validation test")
            st.rerun()
        if SAVED_DEMO_RESULTS.exists() and st.button(
                "Load previously processed demo results", icon=":material/history:", width="stretch",
                help="Works without the AI model: loads the saved results of the demo outlines."):
            loaded = load_saved_demo_results()
            st.success(f"Loaded {loaded} saved assessments. Open the Dashboard or the Calendar.")

    with right:
        staged = st.session_state["staged"]
        section_title("Documents to process", "file", f"{len(staged)} file(s)")
        if not staged:
            empty_state("upload", "Nothing uploaded yet", "Your files will appear here. Give each one a course "
                                                          "name, then press Process.")
        else:
            with st.container(border=True):
                for fingerprint, item in list(staged.items()):
                    icon_col, name_col, course_col, remove_col = st.columns([0.12, 0.45, 0.48, 0.12],
                                                                            vertical_alignment="center")
                    icon_col.html(f'<div class="dr-doc-icon">{icon("file-pdf", PRIMARY, 22)}</div>')
                    name_col.html(f'<div class="dr-row-title" style="word-break:break-all">{html.escape(item["name"])}'
                                  f'</div><div class="dr-row-sub">{item["size"] / BYTES_PER_KB:.0f} KB</div>')
                    item["course"] = course_col.text_input("Course name", value=item["course"],
                                                           key=f"course_{fingerprint}", label_visibility="collapsed",
                                                           placeholder="Course name")
                    if remove_col.button("", icon=":material/close:", key=f"remove_{fingerprint}",
                                         help=f"Remove {item['name']}"):
                        del staged[fingerprint]
                        st.rerun()
            process_col, clear_col = st.columns([2, 1])
            if process_col.button("Process all documents", type="primary", icon=":material/auto_awesome:",
                                  width="stretch"):
                run_processing()
            if clear_col.button("Clear list", icon=":material/delete_sweep:", width="stretch"):
                st.session_state["staged"] = {}
                st.rerun()

    results = st.session_state["results"]
    if results:
        section_title("Processing results", "check", "one card per document")
        columns = st.columns(min(3, len(results)))
        for index, result in enumerate(results):
            with columns[index % len(columns)]:
                if result.ok:
                    document = result.document
                    body = (f'{icon("check", "#0CA30C", 20)} <b>{html.escape(result.course)}</b>'
                            f'<div class="dr-row-sub" style="margin:4px 0 8px">{html.escape(result.file_name)}</div>'
                            f'<div class="dr-legend"><span>{document.page_count} page(s)</span>'
                            f'<span>{document.method}</span><span>{len(result.clean_units)} text units</span>'
                            f'<span><b>{len(result.records)}</b> assessments</span>'
                            f'<span>{result.duplicates_merged} duplicates merged</span></div>')
                    st.html(f'<div class="dr-card" style="margin-bottom:10px">{body}</div>')
                    for warning in result.warnings:
                        st.warning(warning, icon=":material/info:")
                else:
                    st.html(f'<div class="dr-card" style="margin-bottom:10px;border-color:#F3C4C4">'
                            f'{icon("x-circle", "#D03B3B", 20)} <b>{html.escape(result.file_name)}</b>'
                            f'<div class="dr-row-sub" style="margin-top:6px;color:#9E1F1F">'
                            f'{html.escape(result.message)}</div></div>')
        processed = sum(1 for result in results if result.ok)
        st.success(f"{processed} of {len(results)} document(s) processed. Check the extracted assessments in "
                   "'3. Review and correct', then open the Calendar.", icon=":material/task_alt:")

# ============================================================================== 2. text
with tab_text:
    good_results = [result for result in st.session_state["results"] if result.ok]
    if not good_results:
        empty_state("upload", "No processed documents", "Process at least one outline to see how its text "
                                                        "was extracted, cleaned and read by the AI.")
    else:
        names = [f"{result.course} - {result.file_name}" for result in good_results]
        choice = st.selectbox("Document", names)
        result = good_results[names.index(choice)]
        report = result.cleaning_report
        metric_cols = st.columns(5)
        metric_cols[0].metric("Text units before", report.get("units_before", 0))
        metric_cols[1].metric("Units after cleaning", report.get("units_after", 0))
        metric_cols[2].metric("Line breaks joined", report.get("line_breaks_joined", 0))
        metric_cols[3].metric("Dates standardised", report.get("dates_standardised", 0))
        metric_cols[4].metric("Headers/footers removed", report.get("repeated_lines_removed", 0))

        raw_col, clean_col = st.columns(2)
        with raw_col:
            section_title("Raw extracted text", "file", result.document.method)
            st.code(result.document.raw_text[:TEXT_PREVIEW_CHARACTERS], language=None, wrap_lines=True)
        with clean_col:
            section_title("Clean text units", "sparkle", "with detected section")
            clean_preview = "\n".join(f"[{unit.section}] {unit.text}" for unit in result.clean_units)
            st.code(clean_preview[:TEXT_PREVIEW_CHARACTERS], language=None, wrap_lines=True)

        section_title("How the AI read this document", "target",
                      "probability that each line describes an assessment")
        model, _message = get_model()
        if model is not None:
            inputs = [preprocess_text(unit.text, unit.section, unit.kind) for unit in result.clean_units]
            probabilities = model.detection_probabilities(inputs)
            ai_view = pd.DataFrame({"Line": [unit.text for unit in result.clean_units],
                                    "Section": [unit.section for unit in result.clean_units],
                                    "Probability": probabilities})
            ai_view = ai_view[ai_view["Probability"] >= AI_VIEW_MIN_PROBABILITY].sort_values("Probability",
                                                                                            ascending=False)
            threshold = config["extraction"]["detection_threshold"]
            ai_view["Used"] = ai_view["Probability"] >= threshold
            st.dataframe(ai_view, width="stretch", hide_index=True, column_config={
                "Probability": st.column_config.ProgressColumn("Assessment probability", min_value=0, max_value=1,
                                                               format="%.2f"),
                "Used": st.column_config.CheckboxColumn(f"Above threshold ({threshold})"),
                "Line": st.column_config.TextColumn(width="large")})

# ============================================================================== 3. review
with tab_review:
    if st.session_state.get("flash"):
        st.success(st.session_state.pop("flash"), icon=":material/check_circle:")
    records = get_records()
    if records.empty:
        empty_state("upload", "No assessments to review", "Process your outlines first. You can also add "
                                                           "assessments by hand after processing.")
    else:
        needs_review = records[records["needs_review"] & ~records["confirmed"]]
        info_col, legend_col = st.columns([1.4, 1])
        with info_col:
            if len(needs_review):
                st.warning(f"{len(needs_review)} record(s) need a quick check (low AI confidence or an ambiguous "
                           "value). Correct them if needed and tick 'Confirmed'.", icon=":material/rule:")
            else:
                st.success("No records are waiting for review.", icon=":material/verified:")
        with legend_col:
            st.html(f'<div class="dr-legend" style="padding-top:6px">'
                    f'<span>{icon("sparkle", "#4F46E5", 15)} AI extracted</span>'
                    f'<span>{icon("edit", "#EB6834", 15)} AI, corrected by user</span>'
                    f'<span>{icon("users", "#1BAF7A", 15)} Added manually</span></div>')
        if len(needs_review):
            with st.expander(f"Why these {len(needs_review)} records were flagged"):
                for _, row in needs_review.iterrows():
                    st.html(f'<div class="dr-row-title">{html.escape(str(row["course"]))} - '
                            f'{html.escape(str(row["item"]))}</div><div class="dr-row-sub" style="margin-bottom:8px">'
                            f'{html.escape(describe_flags(row["flags"]))} | evidence: '
                            f'"{html.escape(str(row["evidence"])[:160])}"</div>')

        courses = sorted(records["course"].unique())
        course_filter = st.selectbox("Show course", ["All courses"] + courses, key="review_course")
        visible = records if course_filter == "All courses" else records[records["course"] == course_filter]

        editor_frame = visible.copy()
        editor_frame["date"] = pd.to_datetime(editor_frame["date"], errors="coerce").dt.date
        editor_frame["flags_text"] = editor_frame["flags"].map(lambda flags: ", ".join(flags) if flags else "")
        editor_frame["week"] = pd.to_numeric(editor_frame["week"], errors="coerce").astype("Int64")
        shown = ["record_id", "course", "item", "type", "date", "week", "weight", "confirmed", "origin",
                 "confidence", "flags_text", "evidence"]
        edited = st.data_editor(
            editor_frame[shown], key=f"editor_{course_filter}", num_rows="dynamic", width="stretch",
            hide_index=True, height=min(620, 38 * (len(editor_frame) + 2)),
            column_config={
                "record_id": None,
                "course": st.column_config.SelectboxColumn("Course", options=courses, required=True),
                "item": st.column_config.TextColumn("Assessment", required=True, width="medium"),
                "type": st.column_config.SelectboxColumn("Type", options=ASSESSMENT_TYPE_VALUES, required=True),
                "date": st.column_config.DateColumn("Due date", format="DD MMM YYYY"),
                "week": st.column_config.NumberColumn("Week", min_value=1, max_value=60, step=1, format="%d"),
                "weight": st.column_config.NumberColumn("Weight %", min_value=0, max_value=100, step=0.5,
                                                        format="%.1f"),
                "confirmed": st.column_config.CheckboxColumn("Confirmed", default=False),
                "origin": st.column_config.TextColumn("Origin", disabled=True),
                "confidence": st.column_config.ProgressColumn("AI confidence", min_value=0, max_value=1,
                                                              format="%.2f"),
                "flags_text": st.column_config.TextColumn("Flags", disabled=True),
                "evidence": st.column_config.TextColumn("Source text (evidence)", disabled=True, width="large"),
            })
        st.html('<p class="dr-muted">Edit cells directly, add a row with the + at the bottom, or select rows '
                f'and press the bin icon to delete. Dates written only as a week stay without a day.</p>')

        if st.button("Save changes", type="primary", icon=":material/save:"):
            edited = edited.copy()
            new_rows = edited["record_id"].isna() | (edited["record_id"].astype(str).str.len() == 0)
            for index in edited[new_rows].index:
                edited.at[index, "record_id"] = uuid.uuid4().hex[:10]
            originals = records.set_index("record_id")
            merged_rows = []
            for _, row in edited.iterrows():
                if row["record_id"] in originals.index:
                    base = originals.loc[row["record_id"]].to_dict()
                else:
                    base = {"origin": RecordOrigin.MANUAL.value, "confidence": 1.0, "flags": [], "evidence": "",
                            "description": "", "source_file": "manual entry", "page": None, "needs_review": False,
                            "end_date": None, **{ORIGINAL_PREFIX + f: None for f in ("item", "type", "date", "week",
                                                                                      "weight")}}
                base.update({"record_id": row["record_id"], "course": row["course"], "item": row["item"],
                             "type": row["type"], "date": row["date"] if pd.notna(row["date"]) else None,
                             "week": int(row["week"]) if pd.notna(row["week"]) else None,
                             "weight": float(row["weight"]) if pd.notna(row["weight"]) else None,
                             "confirmed": bool(row["confirmed"])})
                if base["confirmed"]:
                    base["needs_review"] = False
                if base.get("end_date") is not None and pd.isna(base["end_date"]):
                    base["end_date"] = None
                merged_rows.append(base)

            to_validate = [{key: value for key, value in row.items() if not key.startswith(ORIGINAL_PREFIX)}
                           for row in merged_rows]
            for row in to_validate:
                for key in ("date", "end_date"):
                    if row.get(key) is not None and not isinstance(row[key], str):
                        row[key] = pd.Timestamp(row[key]).date()
                if row.get("page") is not None and pd.isna(row["page"]):
                    row["page"] = None
            _valid, problems = validate_records(to_validate)
            if problems:
                for problem in problems:
                    st.error(f"Not saved - {problem}", icon=":material/error:")
            else:
                kept = records[~records["record_id"].isin(visible["record_id"])]
                updated = pd.DataFrame(merged_rows)
                updated["date"] = pd.to_datetime(updated["date"], errors="coerce")
                updated["end_date"] = pd.to_datetime(updated["end_date"], errors="coerce")
                updated["week"] = pd.to_numeric(updated["week"], errors="coerce").astype("Int64")
                combined = pd.concat([kept, updated], ignore_index=True)
                set_records(mark_corrections(combined))
                st.session_state["flash"] = (f"Saved. {len(updated)} record(s) in this view, "
                           f"{(combined['origin'] == RecordOrigin.AI_CORRECTED.value).sum()} corrected, "
                                             f"{(combined['origin'] == RecordOrigin.MANUAL.value).sum()} added manually.")
                st.rerun()
