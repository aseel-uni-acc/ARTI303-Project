"""PAGE 1 - Dashboard: semester overview, KPIs, upcoming deadlines, alerts and charts."""

import html

import pandas as pd
import streamlit as st

from assets.icons import icon, svg_image
from assets.illustrations import HERO
from src.ui import (alert, analysis, card_container, empty_state, get_today, kpi_card, page_header, section_title,
                    type_badge)
from src.visualization import course_breakdown, deadline_timeline, type_distribution, weight_distribution
from src.workload_analyzer import upcoming_assessments

PLOT_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}
MAX_UPCOMING_ROWS = 7
MAX_ALERTS = 5

data = analysis()
kpis, schedule, semester, today = data["kpis"], data["schedule"], data["semester"], get_today()

page_header("Dashboard", "Your semester at a glance: every deadline from every course outline.", "grid")

week = kpis["current_week"]
week_text = f"Week {week} of {semester.total_weeks}" if week and week <= semester.total_weeks else "Outside semester"
st.html(f"""<div class="dr-hero"><div>
<h2>Welcome back</h2>
<p>Deadline Radar reads your course outlines, finds every quiz, assignment and exam, and shows the weeks
where deadlines pile up - so a crunch week never takes you by surprise.</p>
<span class="dr-chip">{icon('calendar', '#FFFFFF', 15)} {html.escape(data['config']['semester']['name'])}</span>
<span class="dr-chip">{icon('clock', '#FFFFFF', 15)} {week_text}</span>
<span class="dr-chip">{icon('target', '#FFFFFF', 15)} Today: {today:%a %d %b %Y}</span>
</div><div class="dr-hero-art">{svg_image(HERO, "340px", "210px")}</div></div>""")

if schedule.empty:
    st.write("")
    empty_state("upload", "No course outlines yet",
                "Upload the PDF or Word outlines of your courses, or load the synthetic demo outlines, "
                "to see your unified calendar and workload.")
    left, middle, right = st.columns([1.2, 1, 1.2])
    with middle:
        if st.button("Upload course outlines", type="primary", width="stretch", icon=":material/upload:"):
            st.switch_page("app_pages/2_Upload_Courses.py")
    st.stop()

# ----------------------------------------------------------------------------------- KPIs
section_title("Semester overview", "layers")
st.html(f'<p class="dr-summary">{html.escape(data["summary"])}</p>')
cards = [
    ("Courses", kpis["courses"], "book", "#4F46E5", "uploaded outlines"),
    ("Assessments", kpis["assessments"], "list", "#2A78D6", f"{kpis['unscheduled']} without date or week"),
    ("Upcoming", kpis["upcoming"], "clock", "#1BAF7A", f"next {data['config']['dashboard']['upcoming_days']} days"),
    ("Due this week", kpis["this_week"], "calendar", "#EB6834", f"Week {week}" if week else ""),
    ("Examinations", kpis["exams"], "exam", "#E34948", "midterm, final, practical"),
    ("Busiest week", kpis["busiest_week_label"].replace("Week ", "W"), "flame", "#D03B3B",
     kpis["busiest_week_detail"]),
    ("Busy weeks", kpis["high_weeks"], "alert", "#EDA100", "High or Critical"),
]
columns = st.columns(len(cards))
for column, (label, value, icon_name, color, note) in zip(columns, cards):
    column.html(kpi_card(label, value, icon_name, color, note))

# ----------------------------------------------------------------------------------- upcoming + alerts
left, right = st.columns([1.15, 1])
with left:
    section_title("Upcoming deadlines", "clock", f"next {data['config']['dashboard']['upcoming_days']} days")
    upcoming = upcoming_assessments(schedule, today, data["config"]["dashboard"]["upcoming_days"])
    with card_container():
        if upcoming.empty:
            st.html('<p class="dr-muted" style="padding:8px 2px">No deadlines in this period. '
                    'Change "today" in Export &amp; Settings to preview another part of the semester.</p>')
        else:
            rows = []
            for _, row in upcoming.head(MAX_UPCOMING_ROWS).iterrows():
                if pd.notna(row["date"]):
                    day, month = f"{row['date']:%d}", f"{row['date']:%b}"
                    when = f"{row['date']:%A %d %B}"
                else:
                    day, month = f"W{int(row['week'])}", "week"
                    when = f"During Week {int(row['week'])} ({row['week_start']:%d %b} - {row['week_end']:%d %b})"
                weight = f" &middot; {row['weight']:g}%" if pd.notna(row["weight"]) else ""
                rows.append(f"""<div class="dr-list-row"><div class="dr-date-box"><b>{day}</b><span>{month}</span></div>
<div style="flex:1;min-width:0"><div class="dr-row-title">{html.escape(str(row['item']))}</div>
<div class="dr-row-sub">{html.escape(str(row['course']))} &middot; {when}{weight}</div></div>
{type_badge(row['type'])}</div>""")
            st.html("".join(rows))
with right:
    section_title("Workload alerts", "alert")
    with card_container():
        if not data["warnings"]:
            st.html(alert("No high-workload weeks or same-day clashes were found.", "Info"))
        else:
            upcoming_first = sorted(data["warnings"], key=lambda w: ((w["week"] or 0) < (week or 0), w["week"] or 0))
            st.html("".join(alert(w["message"], w["level"]) for w in upcoming_first[:MAX_ALERTS]))
            if len(data["warnings"]) > MAX_ALERTS:
                st.html(f'<p class="dr-muted">{len(data["warnings"]) - MAX_ALERTS} more in Workload Analytics.</p>')
        st.html('<p class="dr-muted" style="margin-top:4px">Indicators based on the extracted deadlines, '
                'not predictions of academic performance.</p>')

# ----------------------------------------------------------------------------------- charts
section_title("Semester timeline", "trend", "dots = exact dates, light bars = week only")
with card_container():
    figure = deadline_timeline(schedule, pd.Timestamp(today), pd.Timestamp(semester.start_date),
                               pd.Timestamp(semester.end_date))
    st.plotly_chart(figure, width="stretch", config=PLOT_CONFIG)

left, right = st.columns(2)
with left:
    section_title("Assessments by type", "chart")
    with card_container():
        st.plotly_chart(type_distribution(schedule), width="stretch", config=PLOT_CONFIG)
with right:
    section_title("Assessments by course", "book")
    with card_container():
        st.plotly_chart(course_breakdown(schedule), width="stretch", config=PLOT_CONFIG)

section_title("Weight distribution", "target", "each dot is one assessment with a known weight")
with card_container():
    st.plotly_chart(weight_distribution(schedule), width="stretch", config=PLOT_CONFIG)
