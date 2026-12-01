"""Colours and typography shared by the charts and the Streamlit pages.

The categorical colours follow a colour-blind-checked palette in a fixed order; the
workload levels use separate status colours and are always shown with a text label,
so colour never carries meaning on its own.
"""

FONT_FAMILY = "Inter, 'Segoe UI', system-ui, -apple-system, sans-serif"

# Brand
PRIMARY = "#4F46E5"          # indigo accent (buttons, highlights)
PRIMARY_SOFT = "#EEF0FF"
NAVY = "#111A3A"             # sidebar / headings
INK = "#0F172A"
INK_SECONDARY = "#475569"
INK_MUTED = "#8A8F9C"
SURFACE = "#FFFFFF"
PAGE = "#F5F6FB"
GRID = "#E6E7EE"
BORDER = "#E3E5EE"

# One fixed colour per assessment type (same everywhere: calendar, charts, badges).
TYPE_COLORS = {
    "Quiz": "#2A78D6",
    "Assignment": "#EB6834",
    "Project": "#1BAF7A",
    "Midterm Exam": "#EDA100",
    "Presentation": "#E87BA4",
    "Lab Assessment": "#008300",
    "Practical Exam": "#6250D6",
    "Final Exam": "#E34948",
    "Coursework": "#8A8F9C",
    "Other": "#B5B4AD",
}
TYPE_ORDER = list(TYPE_COLORS)
# Text colour that stays readable inside each type colour.
TYPE_TEXT = {name: ("#0B0B0B" if name in ("Midterm Exam", "Other") else "#FFFFFF") for name in TYPE_COLORS}

LEVEL_COLORS = {"Low": "#0CA30C", "Moderate": "#FAB219", "High": "#EC835A", "Critical": "#D03B3B"}
LEVEL_SOFT = {"Low": "#E7F6E7", "Moderate": "#FFF4DA", "High": "#FDEBE3", "Critical": "#FBE3E3"}
LEVEL_TEXT = {"Low": "#0B6B0B", "Moderate": "#7A5200", "High": "#9A3F17", "Critical": "#9E1F1F"}

# Sequential blue ramp (light -> dark) for counts in heatmaps; the first step is "nothing".
SEQUENTIAL = ["#F3F6FB", "#CDE2FB", "#9EC5F4", "#6DA7EC", "#3987E5", "#256ABF", "#184F95", "#0D366B"]


def plotly_layout(height: int = 360, **overrides) -> dict:
    """Common Plotly layout: white surface, recessive grid, readable fonts."""
    layout = dict(
        height=height,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT_FAMILY, size=12, color=INK_SECONDARY),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=BORDER, font=dict(family=FONT_FAMILY, size=12, color=INK)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title_text="",
                    font=dict(size=11, color=INK_SECONDARY)),
        xaxis=dict(showgrid=False, linecolor=GRID, tickfont=dict(color=INK_MUTED), zeroline=False),
        yaxis=dict(gridcolor=GRID, gridwidth=1, linecolor=GRID, tickfont=dict(color=INK_MUTED), zeroline=False),
        bargap=0.35,
    )
    layout.update(overrides)
    return layout
