"""Read-only interpretation shared by conversion previews and statistical checks."""

import re
import numpy as np
import pandas as pd
from .data import identifier, missing, numeric

WORDS = dict(
    zip(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(),
        map(str, range(21)),
    )
)
MARKERS = {"unknown", "n/a", "null", "na"}
NUMERIC = {"Integer", "Decimal", "Currency", "Numeric candidate"}
EMAIL = r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+"


def parse_numbers(s, *, locale="Plain", currency=False, words=False, markers=False):
    """Parse only approved syntax. The status series distinguishes known markers from failures."""
    text = s.astype("string").str.strip()
    blank = missing(s)
    approved = (
        text.str.lower().isin(MARKERS) if markers else pd.Series(False, index=s.index)
    )
    if currency:
        text = text.str.replace(r"^([+-]?)\s*[₹$€£]\s*", r"\1", regex=True)
    if words:
        text = text.mask(text.str.lower().isin(WORDS), text.str.lower().map(WORDS))
    if locale == "US":
        valid = text.str.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?").fillna(False)
        text = text.mask(valid, text.str.replace(",", "", regex=False))
    elif locale == "European":
        valid = text.str.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d+)?").fillna(
            False
        )
        text = (
            text.where(valid)
            .str.replace(".", "", regex=False)
            .str.replace(",", ".", regex=False)
        )
    elif locale != "Plain":
        raise ValueError("Unknown number format.")
    syntax = text.str.fullmatch(
        r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?"
    ).fillna(False)
    parsed = (
        pd.to_numeric(text.where(syntax), errors="coerce")
        .astype(float)
        .replace([np.inf, -np.inf], np.nan)
    )
    status = (
        pd.Series("Converted", index=s.index)
        .mask(parsed.isna(), "Unparseable")
        .mask(approved, "Approved marker")
        .mask(blank, "Already missing")
    )
    return parsed, status


def infer(c, s, threshold=0.8):
    v = s[~missing(s)].astype("string").str.strip()
    name = str(c).lower()

    def matches(regex):
        return float(v.str.fullmatch(regex).mean()) if len(v) else 0.0

    if (
        re.search(r"phone|mobile|telephone", name)
        or matches(r"\+\d[\d ()-]{7,18}") >= threshold
    ):
        return "Phone", "Phone header or international phone pattern"
    if identifier(c, s):
        return "Identifier", "Identifier header or leading-zero values"
    if "email" in name or matches(EMAIL) >= threshold:
        return "Email address", "Email header or address syntax"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "Timestamp", "Native datetime storage"
    if not len(v):
        return "Unassessed", "No populated observations"
    if (
        pd.api.types.is_bool_dtype(s)
        or v.str.lower().isin(["true", "false", "yes", "no"]).mean() >= threshold
    ):
        return "Boolean", "Boolean token coverage meets threshold"
    if matches(
        r"(?:\d{1,4}[-/]\d{1,2}[-/]\d{1,4})(?:[ T].+)?"
    ) >= threshold or re.search(r"(^|_)date($|_)|timestamp", name):
        return "Date candidate", "Date header or date-like values"
    if numeric(s):
        return (
            "Integer" if pd.api.types.is_integer_dtype(s) else "Decimal"
        ), "Native numeric storage"
    if v.str.match(r"^[+-]?[₹$€£]").mean() >= threshold:
        return "Currency", "Currency prefix coverage meets threshold"
    rate = parse_numbers(v)[0].notna().mean()
    if rate >= threshold:
        return (
            "Numeric candidate",
            f"{rate:.1%} of populated values parse as plain numbers",
        )
    if v.nunique() <= max(12, len(v) * 0.15):
        return "Categorical", "Values repeat across records"
    return "Free text", "No dominant structured pattern"


def detect(s, method="IQR", threshold=1.5, groups=None, minimum=4, currency=False):
    if threshold <= 0 or minimum < 2:
        raise ValueError("Use a positive threshold and at least two observations.")
    x, status = parse_numbers(s, currency=currency)
    group = pd.Series("All records", index=s.index) if groups is None else groups
    records = []
    detail = []
    for label, idx in _groups(group):
        values = x.loc[idx].dropna()
        reason = "Assessed"
        lo = hi = np.nan
        if len(values) < minimum:
            reason = "Too few valid observations"
        else:
            if method == "IQR":
                q1, q3 = values.quantile([0.25, 0.75])
                width = q3 - q1
                lo, hi = q1 - threshold * width, q3 + threshold * width
            elif method == "Z-score":
                center, scale = values.mean(), values.std(ddof=0)
                if scale:
                    lo, hi = center - threshold * scale, center + threshold * scale
                else:
                    reason = "Zero variance"
            elif method == "Modified Z-score":
                center = values.median()
                scale = (values - center).abs().median()
                if scale:
                    lo, hi = (
                        center - threshold * scale / 0.67448975,
                        center + threshold * scale / 0.67448975,
                    )
                else:
                    reason = "Zero median absolute deviation"
            else:
                raise ValueError("Unknown detection method.")
        flagged = values[(values < lo) | (values > hi)]
        records.extend(
            dict(
                row=i,
                value=v,
                group=label,
                lower=lo,
                upper=hi,
                reason="Below lower bound" if v < lo else "Above upper bound",
            )
            for i, v in flagged.items()
        )
        detail.append(
            dict(
                group=label,
                method=method,
                valid=len(values),
                excluded=int(status.loc[idx].eq("Unparseable").sum()),
                lower=lo,
                upper=hi,
                flagged=len(flagged),
                flagged_pct=100 * len(flagged) / len(values) if len(values) else np.nan,
                assessment=reason,
            )
        )
    return pd.DataFrame(
        records, columns=["row", "value", "group", "lower", "upper", "reason"]
    ), pd.DataFrame(detail)


def _groups(group):
    return (
        (k, v.index)
        for k, v in group.groupby(group, dropna=False, sort=False, observed=True)
    )
