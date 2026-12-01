"""PAGE 3 - Academic Calendar: every course in one colour-coded calendar."""

import html

import pandas as pd
import streamlit as st

from src.ai_extractor import describe_flags
from src.calendar_view import month_view, week_view
from src.ui import (analysis, card_container, empty_state, get_today, page_header, section_title, type_badge,
                    type_legend)

data = analysis()
schedule, semester, today, config = data["schedule"], data["semester"], get_today(), data["config"]
upcoming_days = config["dashboard"]["upcoming_days"]

page_header("Academic Calendar", "All courses together. Colours show the assessment type; dashed items "
                                 "have a week but no exact day.", "calendar")

if schedule.empty:
    empty_state("calendar", "Your calendar is empty", "Upload and process course outlines to fill the calendar.")
    st.stop()

# ----------------------------------------------------------------------------------- filters
filter_cols = st.columns([1.4, 1.4, 0.9, 1.1])
courses = sorted(schedule["course"].unique())
types = [name for name in schedule["type"].unique()]
selected_courses = filter_cols[0].multiselect("Courses", courses, default=courses, placeholder="All courses")
selected_types = filter_cols[1].multiselect("Assessment types", sorted(types), default=sorted(types),
                                            placeholder="All types")
view = filter_cols[2].radio("View", ["Month", "Week", "List"], horizontal=True)

filtered = schedule[schedule["course"].isin(selected_courses or courses) &
                    schedule["type"].isin(selected_types or types)]

semester_months = pd.period_range(pd.Timestamp(semester.start_date), pd.Timestamp(semester.end_date), freq="M")
month_labels = [f"{period.strftime('%B %Y')}" for period in semester_months]
current_period = pd.Timestamp(today).to_period("M")
default_month = list(semester_months).index(current_period) if current_period in semester_months else 0

if view == "Month":
    month_choice = filter_cols[3].selectbox("Month", month_labels, index=default_month)
    period = semester_months[month_labels.index(month_choice)]
    st.html(type_legend(sorted(filtered["type"].unique())) +
            '<div class="dr-legend" style="margin:6px 0 10px"><span><span class="dr-dot" style="background:#fff;'
            'outline:2px solid #E34948"></span>Two or more on one day</span><span><span class="dr-dot" '
            'style="background:#fff;outline:2px solid #0F172A"></span>Due in the next '
            f'{upcoming_days} days</span><span><span class="dr-dot" style="background:#fff;border:1.5px dashed '
            '#64748B"></span>Week only (day not stated)</span></div>')
    st.html(month_view(filtered, period.year, period.month, today, semester, upcoming_days))
elif view == "Week":
    current_week = semester.week_of(today) or 1
    week_options = [f"Week {week} ({semester.week_range(week)[0]:%d %b} - {semester.week_range(week)[1]:%d %b})"
                    for week in range(1, semester.total_weeks + 1)]
    week_choice = filter_cols[3].selectbox("Week", week_options, index=min(current_week, semester.total_weeks) - 1)
    chosen_week = week_options.index(week_choice) + 1
    st.html(type_legend(sorted(filtered["type"].unique())))
    st.html(week_view(filtered, chosen_week, today, semester))
else:
    listing = filtered.sort_values(["week", "date"], na_position="last")
    st.dataframe(
        listing[["course", "item", "type", "date", "end_date", "week", "weight", "date_precision", "origin"]],
        width="stretch", hide_index=True,
        column_config={"date": st.column_config.DateColumn("Due date", format="ddd DD MMM YYYY"),
                       "end_date": st.column_config.DateColumn("Until", format="DD MMM"),
                       "weight": st.column_config.NumberColumn("Weight", format="%.1f%%"),
                       "week": st.column_config.NumberColumn("Week", format="%d")})

# ----------------------------------------------------------------------------------- busy days + details
same_day = [warning for warning in data["warnings"] if warning["kind"] == "same_day"]
left, right = st.columns([1, 1.2], gap="large")
with left:
    section_title("Days with more than one assessment", "layers")
    with card_container():
        if not same_day:
            st.html('<p class="dr-muted">No two assessments share the same day.</p>')
        for warning in same_day:
            st.html(f'<div class="dr-list-row"><div style="flex:1"><div class="dr-row-title">Week {warning["week"]}'
                    f'</div><div class="dr-row-sub">{html.escape(warning["message"].split(": ", 1)[-1])}</div>'
                    f'</div></div>')
    unscheduled = filtered[filtered["week"].isna()]
    section_title("Not on the calendar", "info", "no date or week in the outline")
    with card_container():
        if unscheduled.empty:
            st.html('<p class="dr-muted">Every filtered assessment has a date or a week.</p>')
        else:
            st.html("".join(f'<div class="dr-list-row"><div style="flex:1"><div class="dr-row-title">'
                            f'{html.escape(str(row.item))}</div><div class="dr-row-sub">{html.escape(str(row.course))}'
                            f'</div></div>{type_badge(row.type)}</div>' for row in unscheduled.itertuples()))
            st.caption("You can add a date or week in Upload Courses, tab 3.")

with right:
    section_title("Assessment details", "target")
    with card_container():
        options = filtered.sort_values(["course", "item"])
        labels = [f"{row.course} - {row.item}" for row in options.itertuples()]
        if labels:
            choice = st.selectbox("Choose an assessment", labels, label_visibility="collapsed")
            row = options.iloc[labels.index(choice)]
            if pd.notna(row["date"]):
                when = f"{row['date']:%A %d %B %Y}"
                if pd.notna(row["end_date"]):
                    when += f" to {row['end_date']:%A %d %B %Y}"
                days_left = (row["date"].date() - today).days
                when += f" ({days_left} days from today)" if days_left >= 0 else " (past)"
            elif pd.notna(row["week"]):
                when = (f"Week {int(row['week'])}: {row['week_start']:%d %b} - {row['week_end']:%d %b} "
                        f"(exact day not stated)")
            else:
                when = "Not stated in the outline"
            weight = f"{row['weight']:g}%" if pd.notna(row["weight"]) else "Not stated"
            flags = describe_flags(row["flags"]) if row["flags"] else "None"
            st.html(f"""<div style="display:flex;justify-content:space-between;align-items:center">
<div class="dr-row-title" style="font-size:1.05rem">{html.escape(str(row['item']))}</div>{type_badge(row['type'])}</div>
<table style="width:100%;font-size:0.86rem;margin-top:10px;border-collapse:collapse">
<tr><td class="dr-muted" style="padding:4px 0;width:120px">Course</td><td>{html.escape(str(row['course']))}</td></tr>
<tr><td class="dr-muted" style="padding:4px 0">When</td><td>{html.escape(when)}</td></tr>
<tr><td class="dr-muted" style="padding:4px 0">Weight</td><td>{weight}</td></tr>
<tr><td class="dr-muted" style="padding:4px 0">Precision</td><td>{html.escape(str(row['date_precision']))}</td></tr>
<tr><td class="dr-muted" style="padding:4px 0">Origin</td><td>{html.escape(str(row['origin']))}</td></tr>
<tr><td class="dr-muted" style="padding:4px 0">AI confidence</td><td>{row['confidence']:.2f}</td></tr>
<tr><td class="dr-muted" style="padding:4px 0">Flags</td><td>{html.escape(flags)}</td></tr>
<tr><td class="dr-muted" style="padding:4px 0;vertical-align:top">Source text</td>
<td style="font-style:italic">"{html.escape(str(row['evidence'])[:300])}"</td></tr></table>""")
