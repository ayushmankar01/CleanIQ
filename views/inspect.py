import pandas as pd
import plotly.express as px
import streamlit as st
from core.semantics import NUMERIC, detect, parse_numbers
from core.validation import suggestions


def show_profile(s, result, metrics, chart, refresh):
    d = s.working
    t, m, parts, findings = result
    metrics(m)
    focus = s.get("inspect_focus")
    if focus in ("Missing", "Duplicates"):
        with st.expander("Affected records · " + focus.lower(), expanded=True):
            from core.data import missing

            mask = (
                d.apply(missing).any(axis=1)
                if focus == "Missing"
                else d.duplicated(keep=False)
            )
            st.caption(
                "Showing up to 50 records; duplicate groups include the first occurrence."
            )
            st.dataframe(d.loc[mask].head(50))
    overview, records, rules, scoring = st.tabs(
        ["Profile", "Inspect outliers", "Validation", "Score breakdown"],
        default={"Validation": "Validation", "Outliers": "Inspect outliers"}.get(
            focus, "Profile"
        ),
    )
    with overview:
        st.subheader("Field diagnostics")
        show = st.toggle("Include columns with zero findings")
        a, b = st.columns(2)
        for panel, key, title in [
            (a, "missing", "Missing cells"),
            (b, "outliers", "Potential outliers"),
        ]:
            subset = t if show else t[t[key] > 0]
            with panel:
                if len(subset):
                    chart(
                        px.bar(
                            subset.sort_values(key),
                            x=key,
                            y=subset.sort_values(key).index,
                            orientation="h",
                            title=title,
                            text_auto=True,
                        ),
                        tone="missing" if key == "missing" else "outlier",
                    )
                else:
                    st.info(f"{title} · 0 findings")
        x, y = st.columns(2)
        with x:
            counts = (
                t["semantic"]
                .value_counts()
                .rename_axis("Field type")
                .reset_index(name="Columns")
            )
            chart(
                px.pie(
                    counts,
                    names="Field type",
                    values="Columns",
                    hole=0.62,
                    title="Inferred field types",
                )
            )
        with y:
            chart(
                px.bar(
                    parts.dropna(subset=["score"]),
                    x="score",
                    y="dimension",
                    orientation="h",
                    range_x=[0, 100],
                    title="Assessed dimensions",
                ),
                tone="validation",
            )
        st.subheader("Column profile")
        st.dataframe(
            t[
                [
                    "semantic",
                    "dtype",
                    "inference",
                    "missing",
                    "unique",
                    "outliers",
                    "issues",
                ]
            ].rename(
                columns={
                    "semantic": "Semantic type",
                    "dtype": "Storage type",
                    "inference": "Evidence",
                }
            ),
            width="stretch",
        )
        with st.expander("Detection settings and technical details"):
            threshold = st.slider(
                "Minimum matching share", 0.5, 1.0, float(s.threshold), 0.05
            )
            if st.button("Update inference threshold"):
                s.threshold = threshold
                refresh()
            st.dataframe(t)
        c = st.selectbox("Inspect column", d.columns)
        if t.at[c, "semantic"] in NUMERIC:
            x = parse_numbers(d[c], currency=t.at[c, "semantic"] == "Currency")[
                0
            ].dropna()
            st.dataframe(x.describe().to_frame(c).T)
            chart(
                px.histogram(
                    x.to_frame(c), x=c, title="Distribution of parsed observations"
                )
            )
        else:
            st.dataframe(d[c].value_counts(dropna=False).head(30).to_frame("Frequency"))
        with st.expander("Dataset and duplicate previews"):
            st.dataframe(d.head(30))
            subset = st.multiselect(
                "Duplicate key (empty uses the full row)", d.columns
            )
            st.dataframe(d[d.duplicated(subset=subset or None, keep=False)].head(50))
    with records:
        a, b, c = st.columns(3)
        cols = t.index[t.semantic.isin(NUMERIC)].tolist()
        if st.checkbox("Include other fields, including identifiers"):
            cols = list(d)
        if cols:
            field = a.selectbox("Measurement", cols)
            method = b.selectbox(
                "Detection method", ["IQR", "Z-score", "Modified Z-score"]
            )
            group = c.selectbox(
                "Group by",
                [None, *d.columns],
                format_func=lambda x: "Global" if x is None else x,
            )
            a, b = st.columns(2)
            threshold = a.number_input(
                "Threshold",
                min_value=0.01,
                value={"IQR": 1.5, "Z-score": 3.0, "Modified Z-score": 3.5}[method],
                key="th" + method,
            )
            minimum = b.number_input("Minimum valid group size", min_value=2, value=4)
            flags, summary = detect(
                d[field],
                method,
                threshold,
                None if group is None else d[group],
                minimum,
                t.at[field, "semantic"] == "Currency",
            )
            st.caption(
                "These inspector settings apply to this view. Workspace KPIs and comparisons use global IQR at 1.5 with at least four valid values."
            )
            st.dataframe(summary, hide_index=True)
            if len(flags):
                ids = t.index[t.semantic == "Identifier"].tolist()
                flagged = d.loc[
                    flags.row, ids + [field] if field not in ids else ids
                ].copy()
                st.dataframe(
                    flagged.join(flags.set_index("row")[["lower", "upper", "reason"]])
                )
            else:
                st.info("No observations flagged under these settings.")
            parsed = parse_numbers(
                d[field], currency=t.at[field, "semantic"] == "Currency"
            )[0]
            chart(
                px.box(
                    parsed.dropna().to_frame(field),
                    y=field,
                    title="Measurement distribution",
                ),
                tone="outlier",
            )
        else:
            st.info(
                "No numeric candidates. Select other fields for explicit inspection."
            )
    with rules:
        st.caption(
            "Email checks assess syntax only. Confirm business assumptions before scoring them. Returns and refunds may legitimately be negative."
        )
        col = st.selectbox("Validation field", list(d))
        proposed = suggestions(col, t.at[col, "semantic"])
        kinds = list(
            dict.fromkeys(
                proposed
                + [
                    "Required",
                    "Email format",
                    "Phone format",
                    "Non-negative",
                    "Range",
                    "Allowed categories",
                    "Valid date",
                    "Unique identifier",
                ]
            )
        )
        kind = st.selectbox("Rule", kinds, key=f"rule-{col}")
        if proposed:
            st.caption("Suggested for this field · " + ", ".join(proposed))
        p = {}
        if kind == "Range":
            p["min"] = st.number_input("Minimum", value=1.0)
            p["max"] = st.number_input("Maximum", value=5.0)
        if kind == "Allowed categories":
            p["values"] = [
                v.strip()
                for v in st.text_input("Allowed labels, separated by commas").split(",")
                if v.strip()
            ]
        if kind == "Phone format":
            p["min_digits"] = st.number_input("Minimum digits", 3, 20, 7)
            p["max_digits"] = st.number_input("Maximum digits", 3, 20, 15)
        if kind == "Valid date":
            p["dayfirst"] = st.checkbox("Interpret ambiguous dates as day first")
        if st.button("Confirm rule"):
            if (
                p.get("min", 0) > p.get("max", 0)
                or p.get("min_digits", 0) > p.get("max_digits", 0)
                or p.get("values") == []
            ):
                st.error("Check the limits or supply at least one label.")
            else:
                s.rules = [r for r in s.rules if r[:2] != (col, kind)] + [
                    (col, kind, p)
                ]
                refresh()
        if s.rules:
            rem = st.selectbox(
                "Confirmed rule to remove",
                range(len(s.rules)),
                format_func=lambda i: " · ".join(s.rules[i][:2]),
            )
            if st.button("Remove rule"):
                s.rules.pop(rem)
                refresh()
        for f in findings:
            with st.expander(
                f"{f['column']} · {f['rule']} · {f['flagged']} flagged / {f['assessed']} assessed"
            ):
                st.write(
                    "Inspect the flagged values and confirm the source or correct them in the cleaning workspace."
                )
                st.dataframe(d.loc[f["rows"], [f["column"]]].head(100))
        if not findings:
            st.info("Confirm a validation rule to begin.")
    with scoring:
        coverage = parts.loc[parts.assessed.gt(0), "base_weight"].sum()
        st.metric("Assessment coverage", f"{coverage}%")
        st.dataframe(parts.round(2), hide_index=True)
        st.caption(
            "Each dimension earns 100 × (1 − failures / assessed). Unassessed dimensions receive zero effective weight. Coverage is the sum of assessed base weights. Outliers are tracked separately. This heuristic measures dataset checks, not application accuracy."
        )
