"""Read-only presentation of the current profile and plan."""

from html import escape
import math
from urllib.parse import quote
import streamlit as st

COLORS = dict(
    brand="#8B5CF6",
    info="#38BDF8",
    success="#34D399",
    missing="#FBBF24",
    duplicate="#F87171",
    outlier="#C084FC",
    validation="#2DD4BF",
    category="#F472B6",
    muted="#A1A1AA",
)
PATHS = {
    "brand": "M12 3l8 4v5c0 4-3 7-8 9-5-2-8-5-8-9V7z M8 12l3 3 5-6",
    "info": "M4 5h16v14H4z M4 10h16 M9 10v9",
    "success": "M3 12l6 6L21 6",
    "missing": "M12 3 2 21h20z M12 9v5m0 3v.2",
    "duplicate": "M9 9h11v12H9z M6 16H3V3h12v3",
    "outlier": "M3 18l5-7 4 3 6-10 M16 4h4v4",
    "validation": "M12 3l8 4v5c0 5-4 7-8 9-4-2-8-4-8-9V7z M9 12l2 2 4-4",
    "category": "M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z",
    "muted": "M4 18h16 M6 15V9m6 6V4m6 11v-5",
}
ISSUES = (
    ("Missing", "Missing cells", "missing"),
    ("Duplicates", "Duplicate rows", "duplicate"),
    ("Outliers", "Outlier flags", "outlier"),
    ("Validation", "Validation flags", "validation"),
)
DIMENSIONS = {
    "Completeness": "missing",
    "Uniqueness": "duplicate",
    "Validity": "validation",
    "Consistency": "info",
    "Type conformity": "category",
}


def icon(tone):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="none" stroke="{COLORS[tone]}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" d="{PATHS[tone]}"/></svg>'
    return f'<span class="cd-icon" aria-hidden="true" style="--tone:{COLORS[tone]};--glyph:url(data:image/svg+xml,{quote(svg, safe="")})"></span>'


def tone_for(label):
    text = label.lower()
    for fragment, tone in [
        ("missing", "missing"),
        ("duplicate", "duplicate"),
        ("outlier", "outlier"),
        ("valid", "validation"),
        ("original", "muted"),
        ("score", "brand"),
        ("operation", "category"),
    ]:
        if fragment in text:
            return tone
    return "info"


def tiles(items):
    from views.workbench import change_count

    cards = []
    for label, value in items:
        content = change_count(label, value)
        cards.append(
            f'<div class="cd-tile">{icon(tone_for(label))}<span><small>{escape(str(label))}</small>{content}</span></div>'
        )
    st.html('<div class="cd-tiles">' + "".join(cards) + "</div>")


def quality(score, parts):
    observed = score is not None and math.isfinite(score)
    value = max(0, min(100, score)) if observed else 0
    coverage = parts.loc[parts.assessed.gt(0), "base_weight"].sum()
    from views.workbench import presented_once, change_count

    old = presented_once("score_ring", value)
    previous = 0 if old is None else old
    ring_class = "wb-gauge-change" if previous != value else ""
    number = change_count("Overview quality", f"{score:.1f}" if observed else "—")
    gauge = f'<div class="cd-gauge {ring_class}" style="--angle:{value * 3.6}deg;--previous:{previous * 3.6}deg;--target:{value * 3.6}deg"><div><b>{number}</b><small>/ 100</small></div></div>'
    bars = []
    for row in parts.itertuples():
        tested = row.assessed > 0
        val = max(0, min(100, row.score)) if tested else 0
        label = f"{row.score:.1f}%" if tested else "Unassessed"
        old_bar = presented_once("dimension:" + row.dimension, val)
        old_bar = 0 if old_bar is None else old_bar
        bar_class = "wb-bar-change" if old_bar != val else ""
        bars.append(
            f'<div class="cd-bar {bar_class}" style="--previous:{old_bar}%;--target:{val}%"><div>{escape(row.dimension)}<b>{label}</b></div><span><i style="width:{val}%;background:{COLORS[DIMENSIONS.get(row.dimension, "brand")]}"></i></span></div>'
        )
    st.html(
        '<section class="cd-quality"><h3>Dataset quality</h3><div class="cd-quality-body">'
        + gauge
        + '<div class="cd-bars">'
        + "".join(bars)
        + "</div></div>"
        + f"<footer>Assessment coverage <strong>{coverage:g}%</strong></footer></section>"
    )


def progress(state):
    applied = bool(state.operation_count)
    preview = "preview" in state
    steps = [
        ("Profile", "Complete", "success"),
        (
            "Cleaning plan",
            "Ready" if state.plan else "Applied" if applied else "Optional",
            "brand" if state.plan else "success" if applied else "muted",
        ),
        (
            "Preview",
            "Reviewed"
            if applied and not state.plan
            else "Generated"
            if preview
            else "Pending"
            if state.plan
            else "—",
            "success" if preview or applied and not state.plan else "muted",
        ),
        (
            "Export",
            "Workbook ready" if "ready_excel" in state else "Available",
            "success" if "ready_excel" in state else "info",
        ),
    ]
    st.html(
        '<div class="cd-flow">'
        + "".join(
            f'<div><i style="background:{COLORS[tone]}"></i><span>{label}</span><small>{status}</small></div>'
            for label, status, tone in steps
        )
        + "</div>"
    )


def overview(state, metrics, parts, options, go):
    from views.workbench import change_count

    st.title("Dataset overview")
    st.caption(
        f"{state.filename}  ·  {metrics['Rows']:,} rows  ·  {metrics['Columns']:,} columns  ·  {state.operation_count} applied operations"
    )
    left, right = st.columns([1.15, 1], gap="medium")
    with left:
        quality(metrics["Score"], parts)
    with right:
        st.subheader("Findings to inspect")
        for start in (0, 2):
            for panel, (key, label, tone) in zip(
                st.columns(2), ISSUES[start : start + 2]
            ):
                with panel.container(border=True, key="issue_" + tone):
                    st.html(
                        f'<div class="cd-issue">{icon(tone)}{change_count(label, f"{metrics[key]:,}")}</div>'
                    )
                    if st.button(
                        label,
                        icon=":material/arrow_outward:",
                        key="inspect_" + key,
                        help=f"Inspect {label.lower()}",
                    ):
                        state.inspect_focus = key
                        go("Data Profiling")
                    if key == "Validation" and not state.cached_profile[3]:
                        st.caption("No active checks")
    progress(state)
    available = [
        o
        for o in state.get("advice", options)
        if o.recommendation_id not in state.get("dismissed", [])
    ]
    if state.plan:
        label = "Review cleaning plan"
        destination = "Data Cleaning"
        detail = f"{len(state.plan)} planned operations. Inspect the proposed changes before applying them."
    elif state.operation_count:
        label = "Compare results"
        destination = "Results & Comparison"
        detail = "See how the applied changes affected quality and row counts."
    elif available:
        label = "Review recommendations"
        destination = "AI Recommendations"
        first = min(
            available,
            key=lambda item: {"High": 0, "Medium": 1, "Low": 2}.get(item.priority, 3),
        )
        scope = f" in {first.column_name}" if first.column_name else ""
        detail = f"{first.recommended_action}{scope} · {first.affected_records_estimate:,} estimated records. Review the evidence and risk before adding this suggestion to your plan."
    elif any(metrics[k] for k, _, _ in ISSUES):
        label = "Inspect findings"
        destination = "Data Profiling"
        detail = (
            "Some findings need your judgment. Inspect the evidence before editing."
        )
    else:
        label = "Open exports"
        destination = "Export Data"
        detail = "The current checks found no issues. Review or download your dataset."
    with st.container(border=True, key="next_action"):
        st.subheader("Recommended next step")
        st.write(detail)
        with st.container(horizontal=True):
            if st.button(label, type="primary", icon=":material/arrow_forward:"):
                go(destination)
            if st.button("Change dataset"):
                go("Upload Dataset")
