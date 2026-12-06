"""Shared look and feel for Modules 6, 12 and 13 (Harneet)."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

# One palette across the three pages. Works on light and dark themes.
COLORS = {
    "primary": "#4C78A8",
    "secondary": "#F58518",
    "good": "#54A24B",
    "bad": "#E45756",
    "muted": "#9D9D9D",
    "accent": "#B279A2",
    "teal": "#72B7B2",
}
SEQUENCE = [COLORS[k] for k in ("primary", "secondary", "teal", "accent", "good", "bad")]


def money(x: float, decimals: int = 2) -> str:
    return f"${x:,.{decimals}f}"


def page_header(title: str, module: str, tagline: str) -> None:
    st.title(title)
    st.caption(f"{module} | Owner: Harneet")
    st.markdown(f"##### {tagline}")


def kpi_row(items: list[tuple]) -> None:
    """items: (label, value, delta, help, delta_color, sparkline) tuples; trailing fields optional.

    delta_color "off" marks a neutral note, shown grey and without an arrow.
    """
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        label, value, *rest = item
        delta = rest[0] if len(rest) > 0 else None
        help_ = rest[1] if len(rest) > 1 else None
        delta_color = rest[2] if len(rest) > 2 else "normal"
        spark = rest[3] if len(rest) > 3 else None
        col.metric(
            label, value, delta, help=help_, delta_color=delta_color, border=True,
            delta_arrow="off" if delta_color == "off" else "auto",
            chart_data=spark, chart_type="area",
        )


def insights(title: str, bullets: list[str], kind: str = "info") -> None:
    """A highlighted box of auto-generated findings."""
    body = f"**{title}**\n\n" + "\n".join(f"- {b}" for b in bullets)
    {"info": st.info, "success": st.success, "warning": st.warning}[kind](body, icon=":material/lightbulb:")


def style(fig: go.Figure, height: int = 380, y_title: str | None = None,
          x_title: str | None = None, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=60, b=10),
        title=dict(x=0, xanchor="left", y=0.98, yanchor="top", font=dict(size=16)),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1) if legend else None,
        showlegend=legend,
        hovermode="x unified",
    )
    if y_title is not None:
        fig.update_yaxes(title_text=y_title)
    if x_title is not None:
        fig.update_xaxes(title_text=x_title)
    return fig


def chart(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})
