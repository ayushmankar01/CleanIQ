"""Presentation helpers for the review, preparation and delivery workspaces."""

from html import escape
import re
from contextlib import contextmanager
import streamlit as st
from views.dashboard import icon

GROUPS = {
    "Missing values": (
        "Missing to mean",
        "Missing to median",
        "Missing to mode",
        "Missing to custom",
        "Forward fill",
        "Backward fill",
        "Drop missing rows",
    ),
    "Duplicates": ("Remove duplicates",),
    "Text cleaning": ("Trim", "Lowercase", "Uppercase", "Title case", "Replace value"),
    "Data types": (
        "Convert numeric",
        "Convert date",
        "Convert string",
        "Convert category",
        "Convert boolean",
    ),
    "Outliers": ("Cap outliers", "Outliers to median", "Drop outlier rows"),
    "Columns": (
        "Rename",
        "Standardize names",
        "Drop columns",
        "Drop empty columns",
        "Drop constant columns",
    ),
}
NAMES = {
    "Trim": "Trim extra spaces",
    "Remove duplicates": "Remove duplicate records",
    "Missing to median": "Fill missing values with the median",
    "Missing to mode": "Fill missing values with the most common value",
}


def heading(title, detail, tone):
    st.html(
        f'<div class="wb-heading">{icon(tone)}<div><strong>{escape(str(title))}</strong><small>{escape(str(detail))}</small></div></div>'
    )


def stages(plan, preview, applied):
    active = 3 if applied and not plan else 2 if preview else 1 if plan else 0
    steps = ("Build plan", "Preview changes", "Confirm & apply")
    st.html(
        '<div class="wb-stages">'
        + "".join(
            f'<div class="{"current" if i == active else "done" if i < active else ""}"><b>{i + 1:02}</b>{label}</div>'
            for i, label in enumerate(steps)
        )
        + "</div>"
    )


def same_proposal(o, plan):
    return any(
        source != "Manual"
        and action == o.recommended_action
        and cols == ([o.column_name] if o.column_name else [])
        for action, cols, params, source in plan
    )


def presented_once(key, value):
    """Animate a changed value once; navigation and widget reruns retain state."""
    cache = st.session_state.setdefault("presentation_values", {})
    old = cache.get(key)
    cache[key] = value
    return old


def change_count(label, value):
    text = str(value)
    if not re.fullmatch(r"-?[\d,]+(?:\.\d+)?%?", text):
        return f"<strong>{escape(text)}</strong>"
    if text.startswith("-") and float(text.rstrip("%").replace(",", "")) == 0:
        text = "0%" if text.endswith("%") else "0"
    key = f"count:{st.session_state.get('nav')}:{label}"
    previous = presented_once(key, text)
    start = "0" if previous is None else previous
    return (f'<strong class="motion-number" data-start="{start}" data-target="{text}">'
            f'<span>{text}</span></strong>')

@contextmanager
def activity(message, slot=None):
    indicator = slot if slot is not None else st.empty()
    indicator.html(f'<div role="status" class="motion-activity">{escape(message)}</div>')
    try:
        yield
    finally:
        indicator.empty()
