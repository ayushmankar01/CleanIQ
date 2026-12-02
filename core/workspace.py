"""Extend the original profiler; keep its public interface for existing callers."""

import pandas as pd
from .data import profile, missing
from .semantics import infer, NUMERIC, detect, parse_numbers
from .validation import validate


def assess(df, rules=(), threshold=0.8):
    t, m, _ = profile(df)
    tested = failed = 0
    format_failed = 0
    for c, s in df.items():
        sem, why = infer(c, s, threshold)
        t.loc[c, ["semantic", "inference"]] = [sem, why]
        if sem not in ("Integer", "Decimal", "Timestamp", "Boolean"):
            values = s[~missing(s)].astype("string")
            labels = values.str.strip()
            bad_format = values.ne(labels)
            if sem == "Categorical" and len(labels):
                counts = (
                    pd.DataFrame({"fold": labels.str.casefold(), "label": labels})
                    .value_counts()
                    .rename("n")
                    .reset_index()
                )
                canonical = (
                    counts.sort_values(["n", "label"], ascending=[False, True])
                    .drop_duplicates("fold")
                    .set_index("fold")
                    .label
                )
                bad_format |= labels.ne(labels.str.casefold().map(canonical))
            format_failed += int(bad_format.sum())
        if sem in NUMERIC:
            flags, groups = detect(s, currency=sem == "Currency")
            t.at[c, "outliers"] = len(flags)
            t.at[c, "valid_numeric"] = groups.valid.sum() if len(groups) else 0
            t.at[c, "excluded_numeric"] = groups.excluded.sum() if len(groups) else 0
            if len(groups):
                t.loc[c, ["lower", "upper", "outlier_pct"]] = groups.iloc[0][
                    ["lower", "upper", "flagged_pct"]
                ].values
            if sem in ("Numeric candidate", "Currency"):
                tested += int((~missing(s)).sum())
                failed += int(t.at[c, "excluded_numeric"])
        else:
            t.at[c, "outliers"] = 0
            t.loc[c, ["lower", "upper", "outlier_pct"]] = float("nan")
    findings, nvalid, bad = validate(df, t, rules)
    # Each eligible column-cell is counted once per dimension.
    text = t[~t.semantic.isin(["Integer", "Decimal", "Timestamp", "Boolean"])]
    fmt = int(text.non_null.sum())
    dimensions = [
        ("Completeness", 40, df.size, m["Missing"]),
        ("Uniqueness", 30, len(df), m["Duplicates"]),
        ("Consistency", 15, fmt, format_failed),
        ("Validity", 10, nvalid, bad),
        ("Type conformity", 5, tested, failed),
    ]
    parts = pd.DataFrame(
        dimensions, columns=["dimension", "base_weight", "assessed", "failed"]
    )
    available = parts.assessed.gt(0)
    coverage = int(parts.loc[available, "base_weight"].sum())
    parts["weight_pct"] = parts.base_weight.where(available, 0) * 100 / (coverage or 1)
    parts["score"] = (1 - parts.failed / parts.assessed.where(available)) * 100
    m.update(
        Outliers=int(t.outliers.sum()),
        Validation=sum(f["flagged"] for f in findings),
        Score=float((parts.score * parts.weight_pct / 100).sum()) if coverage else None,
    )
    return t, m, parts, findings


def outlier_changes(original, current, before, after):
    """Classify newly flagged surviving rows using comparable parsed values and bounds."""
    summary = []
    for c in before.index.intersection(after.index):
        if after.at[c, "semantic"] not in NUMERIC:
            continue
        old = parse_numbers(
            original[c], currency=before.at[c, "semantic"] == "Currency"
        )[0].reindex(current.index)
        new = parse_numbers(current[c], currency=after.at[c, "semantic"] == "Currency")[
            0
        ]
        lo, hi = after.loc[c, ["lower", "upper"]]
        was = old.lt(before.at[c, "lower"]) | old.gt(before.at[c, "upper"])
        added = (new.lt(lo) | new.gt(hi)) & ~was
        newly = added & (
            old.isna()
            | (before.at[c, "semantic"] not in NUMERIC)
            | pd.isna(before.at[c, "lower"])
        )
        edited = added & ~newly & new.ne(old)
        summary.append(
            dict(
                column=c,
                newly_detectable=int(newly.sum()),
                changed_value=int(edited.sum()),
                changed_bounds=int((added & ~newly & ~edited).sum()),
            )
        )
    return pd.DataFrame(summary)
