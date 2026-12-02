import csv
import io
import re
from collections import Counter
from difflib import get_close_matches
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import pandas as pd


def identifier(name, series):
    return (
        bool(
            re.search(
                r"(^|[^a-z])(id|code|zip|postal|phone|mobile|telephone|account|sku)([^a-z]|$)|Id$",
                str(name),
                re.I,
            )
        )
        or series.dropna().astype(str).str.strip().str.fullmatch(r"0\d+").any()
    )


def read_data(blob, name, delimiter=None, sheet=0, limit=50):
    if not blob or len(blob) > limit * 1024**2:
        raise ValueError("File is empty or exceeds the upload limit.")
    suffix = Path(name).suffix.lower()
    if suffix == ".csv":
        try:
            content = blob.decode("utf-8-sig")
        except UnicodeDecodeError:
            content = blob.decode("cp1252")
        if delimiter is None:
            try:
                delimiter = (
                    csv.Sniffer().sniff(content[:16384], delimiters=",;\t|").delimiter
                )
            except csv.Error:
                delimiter = ","
        reader = csv.reader(io.StringIO(content), delimiter=delimiter, strict=True)
        headers = next(reader, [])
        for i, row in enumerate(reader, 2):
            if row and len(row) != len(headers):
                raise ValueError(
                    f"Row {i} has an unexpected number of fields. Check the delimiter."
                )
        frame = pd.read_csv(
            io.StringIO(content), sep=delimiter, dtype=str, keep_default_na=False
        )
    elif suffix == ".xlsx":
        with ZipFile(io.BytesIO(blob)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 150 * 1024**2:
                raise ValueError("Workbook expands beyond the processing limit.")
        raw = pd.read_excel(
            io.BytesIO(blob), sheet_name=sheet, header=None, keep_default_na=False
        )
        if raw.empty:
            raise ValueError("Empty worksheet.")
        headers = [str(x) for x in raw.iloc[0]]
        frame = raw.iloc[1:].copy().reset_index(drop=True)
    else:
        raise ValueError("Choose CSV or XLSX.")
    duplicates = [h for h, c in Counter(headers).items() if c > 1]
    if duplicates or any(not h.strip() for h in headers):
        raise ValueError(
            f"Supply unique, nonblank headers. Repeated names: {duplicates}"
        )
    frame.columns = headers
    if frame.empty:
        raise ValueError("The dataset needs at least one data row.")
    for col in frame:
        s = frame[col].replace("", np.nan)
        num = pd.to_numeric(s, errors="coerce")
        if (
            not identifier(col, s)
            and s.notna().any()
            and num.notna().equals(s.notna())
            and not pd.api.types.is_datetime64_any_dtype(s)
        ):
            s = num
        frame[col] = s
    return frame


def missing(s):
    return s.isna() | s.astype("string").str.strip().eq("").fillna(False)


def numeric(s):
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def bounds(s):
    values = s.replace([np.inf, -np.inf], np.nan).dropna()
    if len(values) < 4:
        return np.nan, np.nan
    q1, q3 = values.quantile([0.25, 0.75])
    return q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)


def profile(df, rule=None):
    rows = []
    format_bad = format_total = 0
    for c, s in df.items():
        m = missing(s)
        values = s[~m]
        t = values.astype("string")
        trimmed = t.str.strip()
        ids = identifier(c, s)
        issues = []
        low, high = bounds(values) if numeric(s) and not ids else (np.nan, np.nan)
        out = int(((s < low) | (s > high)).sum()) if pd.notna(low) else 0
        spaces = int(t.ne(trimmed).sum())
        is_text = not numeric(s) and not pd.api.types.is_datetime64_any_dtype(s)
        if is_text:
            format_total += len(values)
            format_bad += spaces
        markers = int(trimmed.str.lower().isin(["n/a", "null", "unknown", "na"]).sum())
        if spaces:
            issues.append("Whitespace")
        if markers:
            issues.append("Review missing markers")
        if values.empty:
            issues.append("Empty column")
        elif values.nunique() == 1:
            issues.append("Constant")
        if m.any():
            issues.append("Missing")
        if out:
            issues.append("Review IQR flags")
        if ids:
            issues.append("Identifier-like")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", c):
            issues.append("Review column name")
        if is_text and len(values):
            ratio = pd.to_numeric(trimmed, errors="coerce").notna().mean()
            if not ids and ratio >= 0.8:
                issues.append(
                    "Numeric candidate" if ratio == 1 else "Mixed numeric/text"
                )
            if trimmed.nunique() > trimmed.str.casefold().nunique():
                issues.append("Case variants")
            if len(t) > 20 and t.nunique() / len(t) > 0.8:
                issues.append("High cardinality")
            if trimmed.str.match(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}$").mean() > 0.8:
                issues.append("Date candidate")
                if trimmed.str.replace(r"\d+", "D", regex=True).nunique() > 1:
                    issues.append("Mixed date formats")
            labels = trimmed.str.casefold().unique()
            if 1 < len(labels) <= 50 and not ids:
                for idx, label in enumerate(labels):
                    match = get_close_matches(
                        label, labels[idx + 1 :], n=1, cutoff=0.82
                    )
                    if match:
                        issues.append(f"Review spelling: {label} / {match[0]}")
                        break
        rows.append(
            dict(
                column=c,
                dtype=str(s.dtype),
                non_null=len(values),
                missing=int(m.sum()),
                missing_pct=100 * m.mean() if len(s) else 0,
                unique=values.nunique(),
                outliers=out,
                outlier_pct=100 * out / len(s) if len(s) else 0,
                lower=low,
                upper=high,
                whitespace=spaces,
                markers=markers,
                issues=", ".join(issues),
            )
        )
    table = pd.DataFrame(rows).set_index("column")
    dup = int(df.duplicated().sum())
    count = int(table.missing.sum())
    scores = {
        "Completeness": 1 - count / df.size if df.size else None,
        "Uniqueness": 1 - dup / len(df) if len(df) else None,
        "Format consistency": 1 - format_bad / format_total if format_total else None,
        "Validity": None,
    }
    if rule and rule[0] in df and numeric(df[rule[0]]):
        v = df[rule[0]].dropna()
        if len(v):
            scores["Validity"] = float(v.between(rule[1], rule[2]).mean())
    weights = dict(zip(scores, [40, 30, 20, 10]))
    total = sum(weights[k] for k, v in scores.items() if v is not None)
    weights = {
        k: (weights[k] / total if v is not None else 0) for k, v in scores.items()
    }
    score = (
        sum(v * weights[k] * 100 for k, v in scores.items() if v is not None)
        if total
        else None
    )
    metrics = dict(
        Rows=len(df),
        Columns=len(df.columns),
        Missing=count,
        Duplicates=dup,
        Outliers=int(table.outliers.sum()),
        Score=score,
    )
    return (
        table,
        metrics,
        pd.DataFrame(
            {
                "dimension": scores.keys(),
                "score": [None if v is None else 100 * v for v in scores.values()],
                "weight_pct": [100 * w for w in weights.values()],
            }
        ),
    )
