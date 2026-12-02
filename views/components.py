"""Local visual primitives. User-controlled labels enter HTML through escape()."""

from html import escape
from views.dashboard import tiles, COLORS
from pathlib import Path
import streamlit as st

ASSETS = Path(__file__).resolve().parents[1] / "assets"
GROUPS = (
    "Workspace",
    "Workspace",
    "Analyze",
    "Analyze",
    "Prepare",
    "Prepare",
    "Output",
    "Product",
)
DESCRIPTIONS = {
    "Upload Dataset": "Open a CSV or Excel workbook to start a session.",
    "Data Profiling": "Inspect field types, distributions and the evidence behind each finding.",
    "AI Recommendations": "Review suggested changes and choose what belongs in your plan.",
    "Data Cleaning": "Build a plan, inspect its effects, and approve the changes.",
    "Results & Comparison": "Compare your current dataset with the original upload.",
    "Export Data": "Download your prepared data, review history and quality report.",
    "About CleanIQ": "An intelligent workspace to inspect, refine and validate your data.",
}


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


def brand(show_version=False):
    mark = (ASSETS / "mark.svg").read_text(encoding="utf-8")
    version = "<span>V2</span>" if show_version else ""
    html(f'<div class="iq-brand">{mark}<strong>cleaniq.</strong>{version}</div>')


def context(group, page):
    html(
        f'<div class="iq-path">CleanIQ <i>/</i> {escape(group)} <i>/</i> <b>{escape(page)}</b></div>'
    )


def hero():
    illustration = (ASSETS / "refinement.svg").read_text(encoding="utf-8")
    html(
        f'<div class="iq-hero"><div class="iq-copy"><small>DATA QUALITY WORKSPACE</small><h1>Better data.<br><em>Better decisions.</em></h1><p>From messy datasets to analysis-ready data.</p></div><div class="iq-art" aria-hidden="true">{illustration}</div></div>'
    )


def workflow():
    steps = [
        (
            "01",
            "Inspect your data",
            "Find missing values, mixed types and unusual records.",
        ),
        (
            "02",
            "Review and refine",
            "Preview each operation before it changes your data.",
        ),
        (
            "03",
            "Compare and export",
            "Measure the difference and download an audit trail.",
        ),
    ]
    html(
        '<div class="iq-steps">'
        + "".join(
            f"<section><small>{n} /</small><h3>{title}</h3><p>{desc}</p></section>"
            for n, title, desc in steps
        )
        + "</div>"
    )


def summary(items):
    tiles(items)


def risk_badges(priority, risk, source):
    color = COLORS[
        "duplicate" if risk == "High" else "missing" if risk == "Medium" else "info"
    ]
    st.html(
        f'<div class="cd-badges"><span>{escape(priority)} priority</span><span style="color:{color}">{escape(risk)} risk</span><span>{escape(source)}</span></div>'
    )


def dataset(name, detail):
    safe = escape(name, quote=True)
    html(
        f'<div class="iq-file"><small>SESSION DATASET</small><strong title="{safe}">{safe}</strong><span>{escape(detail)}</span></div>'
    )


def chart(fig, tone="info"):
    palette = [
        COLORS[k]
        for k in (
            "info",
            "brand",
            "validation",
            "category",
            "missing",
            "outlier",
            "success",
            "duplicate",
        )
    ] + ["#93C5FD", "#E6BFA5", "#BEC9A5", "#C1B9CA"]
    height = 250
    for i, tr in enumerate(fig.data):
        if tr.type == "pie":
            tr.marker.colors = [
                palette[j % len(palette)] for j in range(len(tr.labels))
            ]
        else:
            tr.marker.color = (
                (
                    "#92929C"
                    if tr.name in ("Original", "score_original")
                    else COLORS["brand"]
                )
                if len(fig.data) > 1
                else COLORS[tone]
            )
            if tr.type == "bar" and tr.orientation == "h":
                height = min(390, 114 + 28 * len(tr.y))
    fig.update_layout(
        transition=dict(duration=0),
        template="plotly_dark",
        height=height,
        margin=dict(l=10, r=12, t=38, b=18),
        paper_bgcolor="#141416",
        plot_bgcolor="#141416",
        bargap=0.48,
        font=dict(family="Arial, sans-serif", size=12, color="#c9c9ce"),
        title_font_size=15,
        hoverlabel=dict(bgcolor="#27272a", font_color="#fafafa"),
        legend_title_text="",
    )
    fig.update_xaxes(title=None, gridcolor="#27272a", zerolinecolor="#3f3f46")
    fig.update_yaxes(title=None, gridcolor="#27272a", zerolinecolor="#3f3f46")
    st.plotly_chart(fig, width="stretch", theme=None)
