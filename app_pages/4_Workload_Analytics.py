"""PAGE 4 - Workload Analytics: heatmaps, weekly intensity, busiest weeks, conflicts and warnings."""

import html

import streamlit as st

from src.theme import LEVEL_COLORS
from src.ui import (alert, analysis, card_container, empty_state, kpi_card, level_badge, page_header,
                    section_title)
from src.visualization import course_week_heatmap, day_heatmap, weekly_score_bars, workload_heatmap
from src.workload_analyzer import DISCLAIMER, LEVELS, course_week_matrix, day_matrix

PLOT_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}
TOP_WEEKS = 5

data = analysis()
schedule, weekly, semester, config, kpis = (data["schedule"], data["weekly"], data["semester"], data["config"],
                                            data["kpis"])
settings = config["workload"]

page_header("Workload Analytics", "Where your deadlines pile up, week by week.", "chart")

if schedule.empty:
    empty_state("chart", "No workload to analyse yet", "Process course outlines to see the weekly heatmap.")
    st.stop()

level_counts = weekly["level"].value_counts()
cards = [("Scheduled assessments", int(weekly["assessments"].sum()), "list", "#2A78D6",
          f"{kpis['unscheduled']} without date or week"),
         ("Busiest week", kpis["busiest_week_label"], "flame", "#D03B3B", kpis["busiest_week_detail"]),
         ("Critical weeks", int(level_counts.get("Critical", 0)), "alert", LEVEL_COLORS["Critical"],
          f"score {settings['levels']['critical']} or more"),
         ("High weeks", int(level_counts.get("High", 0)), "trend", LEVEL_COLORS["High"],
          f"score {settings['levels']['high']} or more"),
         ("Same-day clashes", sum(1 for w in data["warnings"] if w["kind"] == "same_day"), "layers", "#4F46E5",
          "days with 2+ assessments")]
for column, (label, value, icon_name, color, note) in zip(st.columns(len(cards)), cards):
    column.html(kpi_card(label, value, icon_name, color, note))

section_title("Weekly workload heatmap", "grid", "top row = workload level, cells = number of assessments")
with card_container():
    st.plotly_chart(workload_heatmap(weekly), width="stretch", config=PLOT_CONFIG)
    st.html('<div class="dr-legend">' + "".join(level_badge(level) for level in LEVELS) +
            f'<span class="dr-muted">L / M / H / C in the top row. Hover any cell for the week\'s dates, counts and '
            f'known weight.</span></div>')

with st.expander("How the workload score is calculated", icon=":material/calculate:"):
    st.markdown(f"""
**Score of a week** = number of assessments
+ **{settings['exam_extra_points']:g}** extra point for every midterm, final or practical exam
+ **{settings['same_day_extra_points']:g}** extra point for every additional assessment on a day that already has one.

| Level | Score |
|---|---|
| Low | below {settings['levels']['moderate']:g} |
| Moderate | {settings['levels']['moderate']:g} to below {settings['levels']['high']:g} |
| High | {settings['levels']['high']:g} to below {settings['levels']['critical']:g} |
| Critical | {settings['levels']['critical']:g} or more |

Assessments with an exact date are counted in the week of that date; assessments with only a week number are
counted in that week. All numbers can be changed in **Export & Settings**. {DISCLAIMER}
""")

left, right = st.columns([1.25, 1], gap="large")
with left:
    section_title("Workload score per week", "trend")
    with card_container():
        st.plotly_chart(weekly_score_bars(weekly, settings["levels"]), width="stretch", config=PLOT_CONFIG)
with right:
    section_title("Busiest weeks", "flame")
    with card_container():
        top = weekly[weekly["assessments"] > 0].sort_values(["score", "week"], ascending=[False, True]).head(TOP_WEEKS)
        rows = []
        for row in top.itertuples():
            rows.append(f"""<div class="dr-list-row"><div class="dr-date-box"><b>W{row.week}</b><span>{row.score:g}
</span></div><div style="flex:1;min-width:0"><div class="dr-row-title">{html.escape(row.date_range)}</div>
<div class="dr-row-sub">{row.assessments} assessments, {row.exams} exams, {row.courses} courses, known weight
{row.known_weight:g}%</div></div>{level_badge(row.level)}</div>""")
        st.html("".join(rows))

section_title("Workload warnings and deadline conflicts", "alert")
with card_container():
    if not data["warnings"]:
        st.html(alert("No high-workload weeks or same-day clashes were found.", "Info"))
    else:
        st.html("".join(alert(warning["message"], warning["level"]) for warning in data["warnings"]))
    st.caption(DISCLAIMER)

left, right = st.columns(2, gap="large")
with left:
    section_title("Courses by week", "book", "which course causes each busy week")
    with card_container():
        st.plotly_chart(course_week_heatmap(course_week_matrix(schedule, semester)), width="stretch",
                        config=PLOT_CONFIG)
with right:
    section_title("Deadlines by weekday", "calendar", "exact dates only")
    with card_container():
        st.plotly_chart(day_heatmap(day_matrix(schedule, semester)), width="stretch", config=PLOT_CONFIG)

with st.expander("Weekly summary table", icon=":material/table_view:"):
    st.dataframe(weekly[["week", "date_range", "assessments", "Quizzes", "Assignments", "Projects", "Exams", "Labs",
                         "Presentations", "Other", "same_day_extra", "known_weight", "score", "level", "items"]],
                 width="stretch", hide_index=True,
                 column_config={"known_weight": st.column_config.NumberColumn("Known weight", format="%.1f%%"),
                                "same_day_extra": "Same-day extra", "items": st.column_config.TextColumn(width="large")})
