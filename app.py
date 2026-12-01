"""Deadline Radar - Streamlit entry point.

Run with:
    streamlit run app.py

This file only sets up the page, the theme and the navigation. Each page lives in
the pages/ folder and all processing logic lives in src/.
"""

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ui import (get_config, get_records, inject_styles, load_saved_demo_results, logo_path,  # noqa: E402
                    sidebar_status)

st.set_page_config(
    page_title="Deadline Radar",
    page_icon=str(PROJECT_ROOT / "assets" / "logo.png"),
    layout="wide",
    initial_sidebar_state="expanded",
)

get_config()
inject_styles()
# Opening the app with ?demo=1 loads the saved demo results (useful for a quick demo).
if st.query_params.get("demo") == "1" and get_records().empty:
    load_saved_demo_results()
st.logo(str(logo_path()), size="large", icon_image=str(PROJECT_ROOT / "assets" / "logo.png"))

pages = [
    st.Page("app_pages/1_Dashboard.py", title="Dashboard", icon=":material/space_dashboard:", default=True),
    st.Page("app_pages/2_Upload_Courses.py", title="Upload Courses", icon=":material/upload_file:"),
    st.Page("app_pages/3_Academic_Calendar.py", title="Academic Calendar", icon=":material/calendar_month:"),
    st.Page("app_pages/4_Workload_Analytics.py", title="Workload Analytics", icon=":material/monitoring:"),
    st.Page("app_pages/5_Export_Settings.py", title="Export & Settings", icon=":material/tune:"),
]
navigation = st.navigation(pages, position="sidebar")
sidebar_status()
navigation.run()
