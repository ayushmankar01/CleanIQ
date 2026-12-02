from pathlib import Path
from datetime import datetime, timezone
from html import escape
import io
import json
import os
import uuid
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from core.data import read_data, profile, numeric, bounds, missing
from core.clean import transform, OPS, OP_DESCRIPTIONS
from core.advice import candidates, payload, generate, summarize
from core.workspace import assess
from views import components as ui
from views import dashboard
from views import workbench as wb
from views.inspect import show_profile
from core.report import render, display
from core.export import csv_bytes, workbook

load_dotenv()
st.set_page_config(page_title="CleanIQ — AI Data Cleaning Assistant", page_icon=str(ui.ASSETS / "favicon.png"), layout="wide")
st.markdown(
    "<style>"
    + (Path(__file__).parent / "assets/workspace.css").read_text(encoding="utf-8")
    + "</style>",
    unsafe_allow_html=True,
)
st.html("<script>" + (ui.ASSETS / "motion.js").read_text(encoding="utf-8") + "</script>", unsafe_allow_javascript=True)
S = st.session_state
pages = [
    "Overview",
    "Upload Dataset",
    "Data Profiling",
    "AI Recommendations",
    "Data Cleaning",
    "Results & Comparison",
    "Export Data",
    "About CleanIQ",
]


def go(page):
    S.next_page = page
    st.rerun()


def loaded(df, name, size):
    for key in list(S):
        if key != "nav":
            del S[key]
    S.update(
        original=df,
        working=df.copy(),
        filename=name,
        size=size,
        history=[],
        undo=[],
        plan=[],
        revision=0,
        rules=[],
        threshold=0.8,
        operation_count=0,
    )
    go("Data Profiling")


def invalidate():
    S.revision += 1
    for key in [
        "cached_profile",
        "preview_records",
        "ready_excel",
        "advice",
        "source",
        "preview",
        "dismissed",
        "skipped",
        "ai_summary",
    ]:
        S.pop(key, None)
    S.plan = []


def log(op, cols, params, source, count, before, after, status):
    S.history = (
        S.history
        + [
            dict(
                id=uuid.uuid4().hex[:12],
                timestamp=datetime.now(timezone.utc).isoformat(),
                operation=op,
                columns=cols,
                parameters=params,
                source=source,
                affected=count,
                before=list(before),
                after=list(after),
                status=status,
            )
        ]
    )[-500:]


def stats():
    if "cached_profile" not in S:
        S.cached_profile = assess(S.working, S.rules, S.threshold)
    return S.cached_profile[:3]


def metrics(vals):
    labels = {
        "Score": "Quality score",
        "Missing": "Missing cells",
        "Outliers": "Outlier flags",
        "Validation": "Validation flags",
    }
    ui.summary(
        [
            (
                labels.get(k, k),
                "—"
                if vals[k] is None
                else f"{vals[k]:,.2f}"
                if k == "Score"
                else f"{vals[k]:,}",
            )
            for k in (
                "Score",
                "Rows",
                "Columns",
                "Missing",
                "Duplicates",
                "Outliers",
                "Validation",
            )
        ]
    )


def add(op, cols, params, source):
    S.plan.append((op, cols, params, source))
    S.pop("preview", None)


def overview():
    if "working" not in S:
        ui.hero()
        with st.container(horizontal=True, key="welcome_actions"):
            if st.button(
                "Upload a dataset", type="primary", icon=":material/upload_file:"
            ):
                go("Upload Dataset")
            if st.button("Load sample dataset", icon=":material/dataset:"):
                path = Path(__file__).parent / "data/sample_dirty_sales.csv"
                loaded(
                    read_data(path.read_bytes(), path.name),
                    path.name,
                    path.stat().st_size,
                )
        ui.workflow()
        st.caption(
            "Files are processed in this session. Gemini receives selected metadata only after you review and approve it."
        )
        return
    t, m, parts = stats()
    dashboard.overview(S, m, parts, candidates(t, m), go)


def upload():
    st.caption(
        f"CSV or XLSX · Up to {st.get_option('server.maxUploadSize')} MB · Processed in session memory"
    )
    file = st.file_uploader("Choose a dataset", type=["csv", "xlsx"])
    if not file:
        if st.button("Load sample dataset"):
            path = Path(__file__).parent / "data/sample_dirty_sales.csv"
            loaded(
                read_data(path.read_bytes(), path.name), path.name, path.stat().st_size
            )
        return
    blob = file.getvalue()
    st.caption(f"{file.name} · {len(blob):,} bytes")
    try:
        sheet = 0
        delim = None
        if file.name.lower().endswith(".xlsx"):
            from zipfile import ZipFile

            with ZipFile(io.BytesIO(blob)) as z:
                if sum(f.file_size for f in z.infolist()) > 150 * 1024**2:
                    raise ValueError("Workbook exceeds expanded size limit.")
            with pd.ExcelFile(io.BytesIO(blob)) as book:
                sheet = st.selectbox("Worksheet", book.sheet_names)
        else:
            delim = st.selectbox("Delimiter", ["Auto", ",", ";", "Tab", "|"])
            delim = {"Auto": None, "Tab": "\t"}.get(delim, delim)
        with st.spinner("Reading your dataset…"):
            df = read_data(
                blob,
                file.name,
                delim,
                sheet,
                int(st.get_option("server.maxUploadSize")),
            )
        st.dataframe(df.head(20))
        nums = sum(numeric(s) for _, s in df.items())
        dates = len(df.select_dtypes(include="datetime").columns)
        st.caption(
            f"{len(df):,} rows · {len(df.columns)} columns · {nums} numerical · {dates} datetime · {len(df.columns) - nums - dates} other · {df.memory_usage(deep=True).sum():,} bytes in memory"
        )
        if st.button(
            "Use this dataset"
            if "working" not in S
            else "Replace current dataset and history",
            type="primary",
        ):
            loaded(df, file.name, len(blob))
    except ValueError as exc:
        st.error(str(exc)[:240])
    except Exception:
        st.error(
            "Could not open this file. Check the format, delimiter, size, and worksheet."
        )


def profiling():
    stats()

    def refresh():
        S.pop("baseline", None)
        invalidate()
        st.rerun()

    show_profile(S, S.cached_profile, metrics, ui.chart, refresh)


def secret(name):
    if os.getenv(name):
        return os.environ[name]
    try:
        return st.secrets.get(name, "")
    except FileNotFoundError:
        return ""


def recommendations():
    t, m, _ = stats()
    opts = candidates(t, m)
    status_line = st.empty()
    with st.container(border=True, key="assistant_panel"):
        assistant, setup = st.columns([1.25, 1])
        with assistant:
            wb.heading("Gemini assistant", connection_status(), "brand")
            st.caption("Prioritize measured findings with optional AI review.")
            assistant_activity = st.empty()
        with setup.popover(
            "Generate with AI", icon=":material/auto_awesome:", type="primary"
        ):
            st.caption("Review the metadata and approve sharing before generating.")
            context = st.text_input(
                "Optional context to share with Gemini",
                max_chars=500,
                placeholder="e.g. One row represents one sales order",
            )
            meta = payload(t, m, opts, context)
            with st.expander("Review exactly what will be sent to Google"):
                st.json(meta)
            consent = st.checkbox(
                "I reviewed the metadata and context and approve sending them to Gemini."
            )
            if st.button("Generate AI recommendations", disabled=not consent):
                S.dismissed = []
                S.skipped = []
                try:
                    key, model = secret("GEMINI_API_KEY"), secret("GEMINI_MODEL")
                    if not key or not model:
                        raise ValueError()
                    with wb.activity("Reviewing profile…", assistant_activity):
                        S.advice = generate(key, model, meta, opts)
                    S.motion_generation = S.get("motion_generation", 0) + 1
                    S.source = "Gemini"
                    S.gemini_status = "success"
                except Exception:
                    S.advice = opts
                    S.source = "Rule-based"
                    S.gemini_status = "failed"
                    st.warning(
                        "Gemini is unavailable, unconfigured, or returned an invalid response. Showing rule-based recommendations."
                    )
    source = S.get("source", "Rule-based")
    available = [
        o
        for o in S.get("advice", opts)
        if o.recommendation_id not in S.get("dismissed", [])
        and not wb.same_proposal(o, S.plan)
    ]
    with status_line.container():
        ui.summary(
            [
                ("Available", len(available)),
                ("High priority", sum(o.priority == "High" for o in available)),
                ("In plan", sum(item[3] != "Manual" for item in S.plan)),
                ("Dismissed", len(S.get("skipped", []))),
            ]
        )
    with st.container(horizontal=True):
        if st.button(
            f"Open cleaning plan ({len(S.plan)})", icon=":material/playlist_add_check:"
        ):
            go("Data Cleaning")
    st.subheader("Recommendation queue")
    with st.expander(
        "Filter recommendations and restore dismissed items", icon=":material/tune:"
    ):
        a, b, c = st.columns(3)
        priority_filter = a.multiselect("Priority", ["High", "Medium", "Low"])
        issue_filter = b.multiselect(
            "Issue type", sorted({o.issue_type for o in available})
        )
        source_filter = c.selectbox("Source", ["All", "Rule-based", "Gemini"])
        if st.button("Restore dismissed recommendations"):
            S.dismissed = []
            S.skipped = []
            st.rerun()
    visible = [
        o
        for o in available
        if (not priority_filter or o.priority in priority_filter)
        and (not issue_filter or o.issue_type in issue_filter)
        and source_filter in ("All", source)
    ]
    if visible and st.button("Add all filtered to plan"):
        for o in visible:
            add(
                o.recommended_action,
                [o.column_name] if o.column_name else [],
                o.parameters.copy(),
                source,
            )
        S.feedback = f"Added {len(visible)} operations to your cleaning plan."
        S.dismissed = S.get("dismissed", []) + [o.recommendation_id for o in visible]
        st.rerun()
    for priority in ("High", "Medium", "Low"):
        group = [
            o
            for o in visible
            if o.priority == priority
            and o.recommendation_id not in S.get("dismissed", [])
        ]
        if group:
            st.subheader(priority + " priority")
        for o in group:
            with st.container(border=True, key=f"proposal_{o.recommendation_id}_{S.get('motion_generation', 0)}"):
                tone = {"Remove duplicates": "duplicate", "Trim": "info"}.get(
                    o.recommended_action, "missing"
                )
                wb.heading(
                    wb.NAMES.get(o.recommended_action, o.recommended_action),
                    f"{o.column_name or 'Entire dataset'}  ·  {o.affected_records_estimate:,} estimated records",
                    tone,
                )
                ui.risk_badges(priority, o.risk_level, source)
                st.write(o.explanation)
                params = o.parameters.copy()
                with st.expander("Evidence and settings"):
                    st.write(o.issue_description)
                    if "keep" in params:
                        params["keep"] = st.selectbox(
                            "Keep occurrence",
                            ["first", "last"],
                            key=o.recommendation_id + "keep",
                        )
                with st.container(horizontal=True):
                    accept = st.button(
                        "Add to plan", key="a" + o.recommendation_id, type="primary"
                    )
                    reject = st.button("Dismiss", key="d" + o.recommendation_id)
                if accept or reject:
                    if accept:
                        S.feedback = f"Added {o.recommended_action} to your plan."
                        add(
                            o.recommended_action,
                            [o.column_name] if o.column_name else [],
                            params,
                            source,
                        )
                    else:
                        S.skipped = list(
                            dict.fromkeys(S.get("skipped", []) + [o.recommendation_id])
                        )
                        S.feedback = (
                            "Suggestion dismissed. Restore it from the filters menu."
                        )
                    S.dismissed = S.get("dismissed", []) + [o.recommendation_id]
                    st.rerun()
    if opts and not visible:
        st.info("No recommendations match the current filters or dismissal state.")
    if not opts:
        st.info("No supported cleaning recommendations for this profile.")


def cleaning():
    d = S.working
    st.caption(
        "Retain outliers and missing values by leaving them out of the plan. Operations run in list order."
    )
    wb.stages(S.plan, "preview" in S, S.operation_count)
    builder, plan = st.columns([1, 1.2], gap="medium")
    with builder.container(border=True):
        st.subheader("Operation builder")
        group = st.pills(
            "Operation category",
            list(wb.GROUPS),
            selection_mode="single",
            help="Choose a category to narrow the operation list. Clear the selection to search all operations.",
        )
        op = st.selectbox("Operation", wb.GROUPS.get(group, OPS))
        cols = []
        if op in ("Remove duplicates", "Drop missing rows", "Drop columns"):
            cols = st.multiselect("Target columns", d.columns)
        elif op not in (
            "Standardize names",
            "Drop empty columns",
            "Drop constant columns",
        ):
            cols = [st.selectbox("Target column", d.columns)]
        params = {}
        st.caption(OP_DESCRIPTIONS[op])
        if op == "Convert numeric":
            params["locale"] = st.selectbox(
                "Number format",
                ["Plain", "US", "European"],
                help="Plain accepts decimal points. US accepts comma grouping. European uses decimal commas and grouped periods.",
            )
            params["words"] = st.checkbox(
                "Translate English number words (zero–twenty)"
            )
            params["currency"] = st.checkbox("Strip a leading currency symbol")
            params["markers"] = st.checkbox("Map unknown, N/A, NA and null to missing")
            params["guard_markers"] = True
            params["allow_identifier"] = st.checkbox(
                "Allow loss of identifier formatting"
            )
            st.caption(
                "Unparseable populated values become missing only after preview and confirmation."
            )
        if op == "Replace value":
            params["old"] = st.text_input("Exact current value")
        if op in ("Replace value", "Rename", "Missing to custom"):
            params["value"] = st.text_input("New value or name")
        if op == "Remove duplicates":
            params["keep"] = st.selectbox("Keep", ["first", "last"])
        if op == "Convert date":
            params["format"] = st.text_input("Date format", value="%Y-%m-%d")
        if op in ("Cap outliers", "Outliers to median", "Drop outlier rows"):
            lo, hi = bounds(d[cols[0]]) if numeric(d[cols[0]]) else (0, 1)
            params["low"] = st.number_input(
                "Lower threshold", value=float(lo) if pd.notna(lo) else 0.0
            )
            params["high"] = st.number_input(
                "Upper threshold", value=float(hi) if pd.notna(hi) else 1.0
            )
        if st.button("Add manual operation"):
            add(op, cols, params, "Manual")
            st.toast(f"Added {op} to the plan.", icon=":material/check:")
    with plan.container(border=True):
        st.subheader(f"Cleaning plan · {len(S.plan)}")
        if not S.plan:
            st.caption(
                "Add an operation from the builder or accept a recommendation to start a plan."
            )
        if S.plan:
            for i, (action, names, p, src) in enumerate(S.plan):
                a, b, c, e = st.columns([6, 1, 1, 1])
                with a:
                    wb.heading(
                        f"{i + 1:02}  {wb.NAMES.get(action, action)}",
                        f"{src} · {', '.join(names) or 'Entire dataset'}",
                        "info" if src == "Manual" else "brand",
                    )
                if p:
                    a.caption(
                        " · ".join(f"{k.replace('_', ' ')} = {v}" for k, v in p.items())
                    )
                for control, label, delta in [(b, "↑", -1), (c, "↓", 1), (e, "×", 0)]:
                    if control.button(
                        label,
                        key=f"plan-{i}-{label}",
                        help={
                            "↑": "Move earlier",
                            "↓": "Move later",
                            "×": "Remove operation",
                        }[label],
                        disabled=not 0 <= i + delta < len(S.plan),
                    ):
                        S.feedback = "Operation reordered." if delta else "Operation removed."
                        if delta:
                            S.plan[i], S.plan[i + delta] = S.plan[i + delta], S.plan[i]
                        else:
                            S.plan.pop(i)
                        S.pop("preview", None)
                        st.rerun()
            if st.button("Clear plan"):
                S.plan = []
                S.pop("preview", None)
                st.rerun()
    if S.plan:
        st.subheader("Review changes")
        if st.button("Preview selected operations", type="primary"):
            work = d
            previews = []
            touched = set()
            try:
                for action, names, p, src in S.plan:
                    after, count, example = transform(work, action, names, p)
                    if len(after) != len(work):
                        touched.update(work.index.difference(after.index))
                    elif len(after.columns) != len(work.columns):
                        touched.update(work.index)
                    elif (
                        count
                        and len(names) == 1
                        and action not in ("Rename", "Standardize names")
                    ):
                        before_values = work[names[0]]
                        after_values = after[names[0]]
                        if (
                            action.startswith("Convert")
                            and before_values.dtype != after_values.dtype
                        ):
                            modified = ~missing(before_values)
                        else:
                            both = before_values.notna() & after_values.notna()
                            modified = before_values.isna() ^ after_values.isna()
                            modified.loc[both] = (
                                before_values[both]
                                .astype(object)
                                .ne(after_values[both].astype(object))
                            )
                        touched.update(work.index[modified])
                    previews.append((action, count, example, work.shape, after.shape))
                    work = after
                S.preview = (S.revision, previews)
                S.preview_records = len(touched)
                S.feedback = "Preview ready. Review it before applying."
                st.rerun()
            except (ValueError, TypeError, KeyError, MemoryError, OverflowError) as exc:
                log(action, names, p, src, 0, d.shape, d.shape, "Failed preview")
                st.error(
                    f"Plan could not run. Check columns, types and parameters. {str(exc)[:120]}"
                )
        if "preview" in S and S.preview[0] == S.revision:
            steps = S.preview[1]
            ui.summary(
                [
                    ("Affected records", S.preview_records),
                    ("Row change", steps[-1][4][0] - steps[0][3][0]),
                    ("Column change", steps[-1][4][1] - steps[0][3][1]),
                    (
                        "Conversion failures",
                        sum(
                            step[2].attrs.get("conversion_failures", 0)
                            for step in steps
                        ),
                    ),
                ]
            )
            st.caption(
                "Each affected record is counted once across the plan. Renaming a field alone does not change its records."
            )
            for action, n, example, before, after in steps:
                st.write(f"{action} · {n:,} affected · {before} → {after}")
                if example.attrs.get("conversion_failures"):
                    st.warning(
                        f"{example.attrs['conversion_failures']:,} populated values could not be converted. Review the proposed missing values below."
                    )
                if example.attrs.get("outcomes"):
                    st.caption(
                        " · ".join(
                            f"{k}: {v}" for k, v in example.attrs["outcomes"].items()
                        )
                    )
                if action == "Trim":

                    def visible_whitespace(value):
                        if not isinstance(value, str):
                            return value
                        return (
                            value.replace(" ", "\u2423")
                            .replace("\t", "\u21e5")
                            .replace("\r", "\u240d")
                            .replace("\n", "\u21b5")
                        )

                    display_example = example.copy(deep=True)
                    display_example = display_example.map(visible_whitespace)
                    st.caption(
                        "Whitespace markers (preview only): "
                        "\u2423 Space | \u21e5 Tab | "
                        "\u240d Carriage return | \u21b5 Newline"
                    )
                    st.dataframe(display_example)
                else:
                    st.dataframe(example)
                if before[0] and after[0] < 0.9 * before[0]:
                    st.warning("This step removes more than 10% of the current rows.")
            confirmed = st.checkbox(
                "I reviewed the affected records, conversion failures and any data loss.",
                key=f"ok-{S.revision}-{hash(str(S.plan))}",
            )
            if st.button(
                "Apply selected operations", disabled=not confirmed, type="primary"
            ):
                work = d
                snapshots = []
                records = []
                with wb.activity("Applying selected operations…"):
                    for action, names, p, src in S.plan:
                        after, n, _ = transform(work, action, names, p)
                        snapshots = (snapshots + [work])[-3:]
                        records.append(
                            (action, names, p, src, n, work.shape, after.shape, "Applied")
                        )
                        work = after
                S.undo = (S.undo + snapshots)[-3:]
                S.working = work
                for row in records:
                    log(*row)
                S.operation_count += len(records)
                S.feedback = (
                    f"Applied {len(records)} operations. Results are ready to compare."
                )
                invalidate()
                st.rerun()
    if st.button("Undo last operation", disabled=not S.undo):
        prev = S.undo.pop()
        log("Undo", [], {}, "Manual", None, d.shape, prev.shape, "Applied")
        S.working = prev
        S.operation_count = max(0, S.operation_count - 1)
        invalidate()
        st.rerun()
    reset = st.checkbox("Confirm restore to original")
    if st.button("Reset to original", disabled=not reset, key="reset_original"):
        log("Reset", [], {}, "Manual", None, d.shape, S.original.shape, "Applied")
        S.working = S.original.copy()
        S.undo = []
        S.operation_count = 0
        invalidate()
        st.rerun()
    if S.history:
        st.dataframe(
            pd.DataFrame(S.history)[
                ["timestamp", "operation", "source", "affected", "status"]
            ],
            hide_index=True,
        )


def comparisons():
    if "baseline" not in S:
        S.baseline = assess(S.original, S.rules, S.threshold)
    orig, base, comp, _ = S.baseline
    now, final, parts = stats()
    pair = pd.DataFrame({"Original": base, "Cleaned": final})
    pair["Change"] = pair.Cleaned - pair.Original
    pair["Change %"] = pair.Change.div(pair.Original.where(pair.Original.ne(0))) * 100
    return (
        orig,
        now,
        pair,
        comp.merge(parts, on="dimension", suffixes=("_original", "_cleaned")),
    )


def compare():
    orig, now, pair, comp = comparisons()
    score = pair.loc["Score"]
    ui.summary(
        [
            ("Original score", display(score.Original)),
            ("Current score", display(score.Cleaned)),
            ("Point change", display(score.Change)),
            ("Operations applied", S.operation_count),
        ]
    )
    if pair.at["Duplicates", "Change"] < 0:
        st.html('<small class="motion-verified">✓ Fewer exact duplicate rows in the current result.</small>')
    st.caption(
        "Assessment coverage · original "
        + str(int(comp.loc[comp.assessed_original.gt(0), "base_weight_original"].sum()))
        + "% / current "
        + str(int(comp.loc[comp.assessed_cleaned.gt(0), "base_weight_cleaned"].sum()))
        + "%"
    )
    if not S.operation_count:
        st.info("The current result has no applied cleaning operations.")
    ui.summary(
        [
            (
                name,
                display(
                    -pair.at[key, "Change"]
                    if key in ("Rows", "Duplicates")
                    else pair.at[key, "Cleaned"]
                    if key in ("Missing", "Validation")
                    else pair.at[key, "Change"]
                ),
            )
            for name, key in [
                ("Rows removed", "Rows"),
                ("Duplicates removed", "Duplicates"),
                ("Missing cells remaining", "Missing"),
                ("Outlier change", "Outliers"),
                ("Validation flags remaining", "Validation"),
            ]
        ]
    )
    with st.container(horizontal=True):
        if st.button("Export current result", type="primary"):
            go("Export Data")
        if st.button("Continue cleaning"):
            go("Data Cleaning")
    st.subheader("Before and after")
    for panel, label in zip(st.columns(3), ("Missing", "Duplicates", "Score")):
        with panel:
            ui.chart(
                px.bar(
                    pair.loc[[label], ["Original", "Cleaned"]],
                    barmode="group",
                    title=label + " comparison",
                )
            )
    ui.chart(
        px.bar(
            comp,
            x="dimension",
            y=["score_original", "score_cleaned"],
            barmode="group",
            title="Quality dimensions",
        )
    )
    with st.expander("Measurement table, score contributions and outlier attribution"):
        st.subheader("Measured outcomes")
        st.dataframe(pair.map(lambda value: "0" if display(value) == "-0" else display(value)))

        for _, r in comp.iterrows():
            before = (
                r.score_original * r.weight_pct_original / 100
                if pd.notna(r.score_original)
                else 0
            )
            after = (
                r.score_cleaned * r.weight_pct_cleaned / 100
                if pd.notna(r.score_cleaned)
                else 0
            )
            if abs(after - before) >= 0.005:
                st.caption(
                    f"{r.dimension}: {after - before:+.2f} weighted score points (pass rate and assessment coverage)."
                )
        from core.workspace import outlier_changes

        changes = outlier_changes(S.original, S.working, orig, now)
        if len(changes):
            st.write("Outlier changes on retained row indices")
            st.dataframe(changes, hide_index=True)
        st.caption(
            "Parsing coverage, edited measurements and recalculated distribution bounds can each change the flag count. Added or renamed fields have no matched original field."
        )

        st.write(
            f"Rows removed: {int(-pair.loc['Rows', 'Change'])} · Net columns removed: {int(-pair.loc['Columns', 'Change'])} · Applied operations in current result: {S.operation_count}"
        )
    for title, frame in [
        ("Original preview", S.original),
        ("Cleaned preview", S.working),
    ]:
        st.subheader(title)
        st.dataframe(frame.head(30))

    if S.history:
        with st.expander("Operation history"):
            st.dataframe(
                pd.DataFrame(S.history)[
                    ["timestamp", "operation", "source", "affected", "status"]
                ],
                hide_index=True,
            )


def export():
    stem = Path(S.filename).stem
    original, now, pair, dimensions = comparisons()
    history = pd.DataFrame(S.history)
    summary = (
        f"Rule-based summary for {S.filename}\n\n{S.operation_count} operations in the current result. Rows: {len(S.original)} → {len(S.working)}. Columns: {len(S.original.columns)} → {len(S.working.columns)}.\n\n"
        + pair.to_string()
    )
    modified = not S.original.equals(S.working)
    wb.heading(
        S.filename,
        "Modified dataset" if modified else "Matches original dataset",
        "info",
    )
    ui.summary(
        [
            ("Rows", len(S.working)),
            ("Columns", len(S.working.columns)),
            ("Operations applied", S.operation_count),
            ("Quality score", display(pair.at["Score", "Cleaned"])),
        ]
    )
    st.subheader("Dataset files")
    csv_panel, excel_panel = st.columns(2)
    with csv_panel.container(border=True, key="delivery_csv"):
        wb.heading("Cleaned dataset", "CSV · Delimited text", "info")
        st.caption("Formula-like text is escaped for spreadsheet use.")
        st.download_button("Cleaned CSV", csv_bytes(S.working), f"cleaned_{stem}.csv")
    with excel_panel.container(border=True, key="delivery_excel"):
        wb.heading("Excel workbook", "XLSX · Typed worksheet", "success")
        st.caption("Keep numeric types and literal text in Excel.")
        if st.button("Prepare Excel workbook"):
            try:
                with wb.activity("Preparing workbook…"):
                    S.ready_excel = workbook(S.working)
            except (ValueError, MemoryError, TypeError):
                st.error(
                    "This result exceeds Excel limits or contains unsupported values. Use the CSV export."
                )
        if "ready_excel" in S:
            st.success("Workbook ready to download.")
            st.download_button("Download XLSX", S.ready_excel, f"cleaned_{stem}.xlsx")
    st.subheader("Reports and audit trail")
    with st.expander("Optional Gemini cleaning summary"):
        facts = [
            f"{name}: {row.Original:g} before, {row.Cleaned:g} after."
            for name, row in pair.dropna(subset=["Original", "Cleaned"]).iterrows()
        ]
        facts.append(f"{S.operation_count} operations in the current result.")
        st.json(facts)
        st.caption(
            "Generate sends only these aggregate findings to Google to prioritize the summary."
        )
        if st.button("Share findings and generate summary"):
            try:
                key, model = secret("GEMINI_API_KEY"), secret("GEMINI_MODEL")
                if not key or not model:
                    raise ValueError()
                with st.spinner("Preparing your Gemini summary…"):
                    S.ai_summary = summarize(key, model, facts)
                S.gemini_status = "success"
            except Exception:
                S.pop("ai_summary", None)
                S.gemini_status = "failed"
                st.warning(
                    "Gemini summary unavailable. The rule-based summary is ready."
                )
    summary = S.get("ai_summary", summary)
    with wb.activity("Preparing quality report…"):
        report = render(
            S.filename,
            pair,
            dimensions,
            now,
            S.cached_profile[3],
            S.history,
            S.operation_count,
        )
    files = [
        (
            "Quality report",
            "HTML · Offline, printable assessment",
            "validation",
            "HTML quality report",
            report,
            "data_quality_report.html",
        ),
        (
            "Cleaning summary",
            "TXT · Summary of this result",
            "brand",
            "Cleaning summary",
            summary,
            "cleaning_summary.txt",
        ),
        (
            "Operation history",
            "CSV · Review events in a spreadsheet",
            "category",
            "History CSV",
            csv_bytes(history),
            "cleaning_history.csv",
        ),
        (
            "Structured history",
            "JSON · Detailed operation parameters",
            "muted",
            "History JSON",
            json.dumps(S.history, indent=2),
            "cleaning_history.json",
        ),
    ]
    for offset in (0, 2):
        for panel, (title, detail, tone, label, data, name) in zip(
            st.columns(2), files[offset : offset + 2]
        ):
            with panel.container(border=True, key="delivery_" + name.split(".")[-1] + "_" + tone):
                wb.heading(title, detail, tone)
                if name == "data_quality_report.html":
                    st.html('<small class="motion-ready" role="status">Report ready to download.</small>')
                st.download_button(label, data, name, icon=":material/download:")


if "next_page" in S:
    S.nav = S.pop("next_page")


def connection_status():
    if not (secret("GEMINI_API_KEY") and secret("GEMINI_MODEL")):
        return "Gemini unconfigured"
    return {
        "success": "Gemini · last request succeeded",
        "failed": "Gemini · last request failed",
    }.get(S.get("gemini_status"), "Gemini configured · unverified")


with st.sidebar:
    ui.brand()
    page = st.radio("Workspace", pages, key="nav", label_visibility="collapsed")
    ui.dataset(
        S.get("filename", "No dataset loaded"),
        f"{len(S.working):,} rows × {len(S.working.columns)} columns"
        if "working" in S
        else "Ready for an upload",
    )
    st.caption(connection_status() + " / " + S.get("source", "Rule-based") + " mode")
if page != "Data Profiling":
    S.pop("inspect_focus", None)
ui.context(ui.GROUPS[pages.index(page)], page)
if "feedback" in S:
    st.toast(S.pop("feedback"), icon=":material/check_circle:")
if page != "Overview":
    st.title(page)
    st.caption(ui.DESCRIPTIONS[page])
if page == "Overview":
    overview()
elif page == "Upload Dataset":
    upload()
elif page == "About CleanIQ":
    ui.brand(show_version=True)
    st.subheader("AI recommends. Python executes. You decide.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Inside the workspace**")
        st.write(
            "Streamlit runs your session. Pandas and NumPy profile each field, while Plotly lets you inspect the evidence. Preview all 26 cleaning operations before applying them."
        )
        st.markdown("**Scope and limits**")
        st.write(
            "Statistical flags need business interpretation. Undo retains the last three operations. Download your work before closing the session."
        )
    with right:
        st.markdown("**Privacy and optional AI**")
        st.write(
            "Local rules work without credentials. Gemini receives reviewed metadata only after approval. Pydantic checks its structured responses before any suggestion enters your plan."
        )
        st.markdown("**Enable Gemini**")
        st.write(
            "Set GEMINI_API_KEY and GEMINI_MODEL in .env or Streamlit secrets. The sidebar shows the outcome of the last request."
        )
elif "working" not in S:
    st.info("Load a CSV, Excel workbook, or the built-in sample to begin.")
    if st.button("Choose dataset"):
        go("Overview")
else:
    {
        "Data Profiling": profiling,
        "AI Recommendations": recommendations,
        "Data Cleaning": cleaning,
        "Results & Comparison": compare,
        "Export Data": export,
    }[page]()
