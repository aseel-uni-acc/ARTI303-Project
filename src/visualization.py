"""VISUALIZE stage: interactive Plotly charts for the dashboard and analytics pages (Member D).

Every function receives a pandas DataFrame and returns a Plotly figure, so the charts
can be tested without Streamlit and reused in other front ends.
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.theme import (GRID, INK, INK_MUTED, INK_SECONDARY, LEVEL_COLORS, SEQUENTIAL, SURFACE, TYPE_COLORS,
                       TYPE_ORDER, plotly_layout)
from src.workload_analyzer import GROUP_ORDER, LEVELS

LEVEL_INDEX = {level: index for index, level in enumerate(LEVELS)}
ONE_DAY = pd.Timedelta(days=1)


def _sequential_scale() -> list[list]:
    steps = len(SEQUENTIAL) - 1
    return [[index / steps, color] for index, color in enumerate(SEQUENTIAL)]


def _discrete_level_scale() -> list[list]:
    """Colour scale that maps 0,1,2,3 exactly to Low, Moderate, High, Critical."""
    scale = []
    for index, level in enumerate(LEVELS):
        scale += [[index / len(LEVELS), LEVEL_COLORS[level]], [(index + 1) / len(LEVELS), LEVEL_COLORS[level]]]
    return scale


def empty_figure(message: str, height: int = 260) -> go.Figure:
    figure = go.Figure()
    figure.add_annotation(text=message, showarrow=False, font=dict(color=INK_MUTED, size=13))
    figure.update_layout(**plotly_layout(height), xaxis=dict(visible=False), yaxis=dict(visible=False))
    return figure


def workload_heatmap(weekly: pd.DataFrame) -> go.Figure:
    """Top strip = workload level per week; below = number of assessments of each kind per week."""
    if weekly.empty or weekly["assessments"].sum() == 0:
        return empty_figure("No scheduled assessments yet")
    week_labels = [f"W{week}" for week in weekly["week"]]
    hover = [f"<b>Week {r.week}</b> ({r.date_range})<br>Assessments: {r.assessments}<br>Exams: {r.exams}"
             f"<br>Known weight: {r.known_weight:g}%<br>Score: {r.score:g}<br>Level: <b>{r.level}</b>"
             for r in weekly.itertuples()]

    figure = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.16, 0.84])
    figure.add_trace(go.Heatmap(
        z=[[LEVEL_INDEX[level] for level in weekly["level"]]], x=week_labels, y=["Workload"],
        zmin=0, zmax=len(LEVELS), colorscale=_discrete_level_scale(), showscale=False, xgap=3, ygap=3,
        text=[[level[0] for level in weekly["level"]]], texttemplate="%{text}",
        textfont=dict(color=SURFACE, size=11), hovertext=[hover], hoverinfo="text"), row=1, col=1)

    counts = weekly[GROUP_ORDER].T.values
    max_count = max(1, int(counts.max()))
    detail_hover = [[f"<b>Week {r.week}</b> ({r.date_range})<br>{group}: {getattr(r, group)}"
                     f"<br>All assessments: {r.assessments}<br>Level: {r.level}" for r in weekly.itertuples()]
                    for group in GROUP_ORDER]
    figure.add_trace(go.Heatmap(
        z=counts, x=week_labels, y=GROUP_ORDER, zmin=0, zmax=max_count, colorscale=_sequential_scale(),
        xgap=3, ygap=3, text=[[str(value) if value else "" for value in row] for row in counts],
        texttemplate="%{text}", textfont=dict(size=11), hovertext=detail_hover, hoverinfo="text",
        colorbar=dict(title=dict(text="Count", font=dict(size=11)), thickness=10, len=0.75, y=0.4,
                      tickfont=dict(color=INK_MUTED))), row=2, col=1)
    figure.update_layout(**plotly_layout(380))
    figure.update_yaxes(autorange="reversed", row=2, col=1, gridcolor=SURFACE)
    figure.update_yaxes(gridcolor=SURFACE, row=1, col=1)
    figure.update_xaxes(side="top", row=1, col=1, tickfont=dict(color=INK_SECONDARY))
    return figure


def course_week_heatmap(matrix: pd.DataFrame) -> go.Figure:
    """Rows = courses, columns = weeks: where each course's deadlines fall."""
    if matrix.empty or matrix.values.sum() == 0:
        return empty_figure("No scheduled assessments yet")
    week_labels = [f"W{week}" for week in matrix.columns]
    figure = go.Figure(go.Heatmap(
        z=matrix.values, x=week_labels, y=list(matrix.index), colorscale=_sequential_scale(), zmin=0,
        xgap=3, ygap=3, text=[[str(v) if v else "" for v in row] for row in matrix.values], texttemplate="%{text}",
        hovertemplate="<b>%{y}</b><br>%{x}: %{z} assessment(s)<extra></extra>",
        colorbar=dict(thickness=10, title=dict(text="Count", font=dict(size=11)), tickfont=dict(color=INK_MUTED))))
    figure.update_layout(**plotly_layout(max(220, 46 * len(matrix.index) + 80)))
    figure.update_yaxes(autorange="reversed", gridcolor=SURFACE)
    return figure


def day_heatmap(matrix: pd.DataFrame) -> go.Figure:
    """Weekday x week grid of exact-date deadlines (shows same-day clusters)."""
    if matrix.values.sum() == 0:
        return empty_figure("No assessments with exact dates yet")
    figure = go.Figure(go.Heatmap(
        z=matrix.values, x=[f"W{week}" for week in matrix.columns], y=list(matrix.index),
        colorscale=_sequential_scale(), zmin=0, xgap=4, ygap=4,
        text=[[str(v) if v else "" for v in row] for row in matrix.values], texttemplate="%{text}",
        hovertemplate="%{y}, %{x}: %{z} deadline(s)<extra></extra>", showscale=False))
    figure.update_layout(**plotly_layout(280))
    figure.update_yaxes(autorange="reversed", gridcolor=SURFACE)
    return figure


def weekly_score_bars(weekly: pd.DataFrame, thresholds: dict) -> go.Figure:
    """Workload score per week, coloured by level, with the configured thresholds as guide lines."""
    if weekly.empty or weekly["score"].sum() == 0:
        return empty_figure("No scheduled assessments yet")
    figure = go.Figure()
    for level in LEVELS:
        part = weekly[weekly["level"] == level]
        if part.empty:
            continue
        figure.add_trace(go.Bar(
            x=[f"W{week}" for week in part["week"]], y=part["score"], name=level,
            marker=dict(color=LEVEL_COLORS[level], cornerradius=4),
            customdata=part[["date_range", "assessments", "exams", "level"]].values,
            hovertemplate="<b>%{x}</b> (%{customdata[0]})<br>Score: %{y}<br>Assessments: %{customdata[1]}"
                          "<br>Exams: %{customdata[2]}<br>Level: %{customdata[3]}<extra></extra>"))
    for name in ("moderate", "high", "critical"):
        figure.add_hline(y=thresholds[name], line=dict(color=GRID, width=1, dash="dot"),
                         annotation_text=name.capitalize(), annotation_position="top left",
                         annotation_font=dict(size=10, color=INK_MUTED))
    figure.update_layout(**plotly_layout(320), barmode="overlay")
    figure.update_xaxes(categoryorder="array", categoryarray=[f"W{week}" for week in weekly["week"]], tickangle=0)
    return figure


def type_distribution(schedule: pd.DataFrame) -> go.Figure:
    """Number of assessments of each type (horizontal bars, one fixed colour per type)."""
    if schedule.empty:
        return empty_figure("No assessments yet")
    counts = schedule["type"].value_counts()
    ordered = [name for name in TYPE_ORDER if name in counts.index]
    ordered.sort(key=lambda name: counts[name])
    figure = go.Figure(go.Bar(
        x=[counts[name] for name in ordered], y=ordered, orientation="h",
        marker=dict(color=[TYPE_COLORS[name] for name in ordered], cornerradius=4),
        text=[counts[name] for name in ordered], textposition="outside", textfont=dict(color=INK_SECONDARY),
        hovertemplate="%{y}: %{x}<extra></extra>"))
    figure.update_layout(**plotly_layout(max(220, 34 * len(ordered) + 40)), showlegend=False)
    figure.update_xaxes(showgrid=True, gridcolor=GRID, showticklabels=False)
    figure.update_yaxes(gridcolor=SURFACE, tickfont=dict(color=INK_SECONDARY))
    return figure


def course_breakdown(schedule: pd.DataFrame) -> go.Figure:
    """Assessments per course, stacked by type."""
    if schedule.empty:
        return empty_figure("No assessments yet")
    table = pd.crosstab(schedule["course"], schedule["type"])
    figure = go.Figure()
    for name in TYPE_ORDER:
        if name in table.columns:
            figure.add_trace(go.Bar(
                y=table.index, x=table[name], name=name, orientation="h",
                marker=dict(color=TYPE_COLORS[name], line=dict(color=SURFACE, width=2)),
                hovertemplate="<b>%{y}</b><br>" + name + ": %{x}<extra></extra>"))
    side_legend = dict(orientation="v", x=1.02, y=1, xanchor="left", yanchor="top",
                       font=dict(size=11, color=INK_SECONDARY))
    figure.update_layout(**plotly_layout(max(260, 40 * len(table.index) + 90), legend=side_legend), barmode="stack")
    figure.update_yaxes(autorange="reversed", gridcolor=SURFACE, tickfont=dict(color=INK_SECONDARY))
    figure.update_xaxes(showgrid=True, gridcolor=GRID, title_text="Assessments")
    return figure


def weight_distribution(schedule: pd.DataFrame) -> go.Figure:
    """Each dot is one assessment with a known weight, grouped by type."""
    weighted = schedule.dropna(subset=["weight"]) if not schedule.empty else schedule
    if weighted.empty:
        return empty_figure("No weights found yet")
    figure = go.Figure()
    for name in TYPE_ORDER:
        part = weighted[weighted["type"] == name]
        if part.empty:
            continue
        figure.add_trace(go.Scatter(
            x=part["weight"], y=[name] * len(part), mode="markers", name=name, showlegend=False,
            marker=dict(size=11, color=TYPE_COLORS[name], line=dict(color=SURFACE, width=2), opacity=0.9),
            customdata=part[["course", "item"]].values,
            hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[0]}<br>Weight: %{x}%<extra></extra>"))
    figure.update_layout(**plotly_layout(max(240, 36 * weighted["type"].nunique() + 60)))
    figure.update_xaxes(title_text="Weight (% of course grade)", showgrid=True, gridcolor=GRID, ticksuffix="%")
    figure.update_yaxes(gridcolor=GRID, tickfont=dict(color=INK_SECONDARY))
    return figure


def deadline_timeline(schedule: pd.DataFrame, today: pd.Timestamp, semester_start: pd.Timestamp,
                      semester_end: pd.Timestamp) -> go.Figure:
    """Semester timeline: exact dates as markers, week-only items as light bars spanning the week."""
    if schedule.empty or schedule["week_start"].dropna().empty:
        return empty_figure("No scheduled assessments yet")
    figure = go.Figure()
    courses = sorted(schedule["course"].unique())
    week_only = schedule[schedule["date"].isna() & schedule["week_start"].notna()]
    for row in week_only.itertuples():
        figure.add_trace(go.Scatter(
            x=[row.week_start, row.week_end + ONE_DAY], y=[row.course, row.course], mode="lines",
            line=dict(color=TYPE_COLORS.get(row.type, INK_MUTED), width=10), opacity=0.35, showlegend=False,
            hovertemplate=f"<b>{row.item}</b><br>{row.course}<br>Week {row.week} (exact day not stated)"
                          f"<br>{row.type}<extra></extra>"))
    dated = schedule.dropna(subset=["date"])
    for name in TYPE_ORDER:
        part = dated[dated["type"] == name]
        if part.empty:
            continue
        figure.add_trace(go.Scatter(
            x=part["date"], y=part["course"], mode="markers", name=name,
            marker=dict(size=12, color=TYPE_COLORS[name], line=dict(color=SURFACE, width=2), symbol="circle"),
            customdata=part[["item", "week"]].values,
            hovertemplate="<b>%{customdata[0]}</b><br>%{y}<br>%{x|%a %d %b %Y} (Week %{customdata[1]})"
                          "<extra></extra>"))
    figure.add_vline(x=today, line=dict(color=INK, width=1.5, dash="dot"))
    figure.add_annotation(x=today, y=1.02, yref="paper", text="Today", showarrow=False,
                          font=dict(size=11, color=INK))
    figure.update_layout(**plotly_layout(max(260, 52 * len(courses) + 110)))
    figure.update_xaxes(range=[semester_start - ONE_DAY * 3, semester_end + ONE_DAY * 3], showgrid=True,
                        gridcolor=GRID, tickformat="%d %b")
    figure.update_yaxes(categoryorder="array", categoryarray=courses[::-1], gridcolor=GRID,
                        tickfont=dict(color=INK_SECONDARY))
    return figure
