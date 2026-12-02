import re
import numpy as np
import pandas as pd
from .data import missing, numeric

OPS = (
    "Trim",
    "Lowercase",
    "Uppercase",
    "Title case",
    "Replace value",
    "Missing to mean",
    "Missing to median",
    "Missing to mode",
    "Missing to custom",
    "Forward fill",
    "Backward fill",
    "Drop missing rows",
    "Remove duplicates",
    "Convert numeric",
    "Convert date",
    "Convert string",
    "Convert category",
    "Convert boolean",
    "Rename",
    "Standardize names",
    "Drop columns",
    "Drop empty columns",
    "Drop constant columns",
    "Cap outliers",
    "Outliers to median",
    "Drop outlier rows",
)


def transform(df, action, cols, params):
    """Return a new frame, affected count, and inspection table. Never mutate input."""
    if action not in OPS or any(c not in df for c in cols):
        raise ValueError("Unknown operation or column.")
    d = df.copy()

    def result_rows(mask):
        return d.loc[~mask].copy(), int(mask.sum()), df.loc[mask].head(30)

    if action == "Remove duplicates":
        return result_rows(
            d.duplicated(subset=cols or None, keep=params.get("keep", "first"))
        )
    if action == "Drop missing rows":
        if not cols:
            raise ValueError("Select one or more columns.")
        return result_rows(d[cols].apply(missing).any(axis=1))
    if action in ("Drop columns", "Drop constant columns", "Drop empty columns"):
        targets = (
            cols
            if action == "Drop columns"
            else [
                c
                for c in d
                if (
                    missing(d[c]).all()
                    if action == "Drop empty columns"
                    else d[c][~missing(d[c])].nunique() == 1
                )
            ]
        )
        if len(targets) == len(d.columns):
            raise ValueError("Keep at least one column.")
        return d.drop(columns=targets), len(targets) * len(d), df[targets].head(30)
    if action in ("Rename", "Standardize names"):
        names = (
            [re.sub(r"\W+", "_", c.strip().lower()).strip("_") for c in d]
            if action == "Standardize names"
            else [params["value"].strip() if c in cols else c for c in d]
        )
        if len(set(names)) != len(names) or "" in names:
            raise ValueError("Names must be unique and nonblank.")
        prior = list(d)
        d.columns = names
        return (
            d,
            sum(a != b for a, b in zip(prior, names)),
            pd.DataFrame({"Before": prior, "After": names}),
        )
    if len(cols) != 1:
        raise ValueError("Select exactly one column.")
    c = cols[0]
    s = d[c]
    m = missing(s)
    if action in ("Trim", "Lowercase", "Uppercase", "Title case"):
        if not s.dropna().map(lambda x: isinstance(x, str)).all():
            raise ValueError("Choose a text column.")
        funcs = {
            "Trim": str.strip,
            "Lowercase": str.lower,
            "Uppercase": str.upper,
            "Title case": str.title,
        }
        new = s.map(lambda x: funcs[action](x) if isinstance(x, str) else x)
    elif action == "Replace value":
        new = s.mask(
            s.astype("string").eq(params["old"]).fillna(False),
            float(params["value"]) if numeric(s) else params["value"],
        )
    elif action in ("Missing to mean", "Missing to median"):
        if not numeric(s) or not s.notna().any():
            raise ValueError("Choose a populated numeric column.")
        new = s.astype(float).mask(
            m, s.mean() if action.endswith("mean") else s.median()
        )
    elif action == "Missing to custom":
        value = float(params["value"]) if numeric(s) else params["value"]
        if pd.api.types.is_bool_dtype(s):
            raise ValueError("Convert booleans to strings before custom fill.")
        new = s.astype(float if numeric(s) else object).mask(m, value)
    elif action == "Missing to mode":
        mode = s[~m].mode()
        if mode.empty:
            raise ValueError("No observed mode.")
        new = s.mask(m, mode.iloc[0])
    elif action in ("Forward fill", "Backward fill"):
        clean = s.mask(m)
        new = clean.ffill() if action == "Forward fill" else clean.bfill()
    elif action.startswith("Convert"):
        if action == "Convert numeric":
            from .semantics import parse_numbers, infer

            if infer(c, s)[0] in ("Identifier", "Phone") and not params.get(
                "allow_identifier"
            ):
                raise ValueError(
                    "Confirm identifier conversion to allow possible leading-zero loss."
                )
            new, status = parse_numbers(
                s,
                **{
                    k: params[k]
                    for k in ("locale", "words", "currency", "markers")
                    if k in params
                },
            )
            if (
                not params.get("markers")
                and params.get("guard_markers")
                and s.astype("string")
                .str.strip()
                .str.lower()
                .isin(["unknown", "n/a", "na", "null"])
                .any()
            ):
                raise ValueError(
                    "Approve missing-marker conversion or replace marker values first."
                )
        elif action == "Convert date":
            new = pd.to_datetime(
                s, format=params.get("format") or "%Y-%m-%d", errors="coerce"
            )
        elif action == "Convert boolean":
            new = (
                s.astype("string")
                .str.strip()
                .str.lower()
                .map(
                    {
                        "true": True,
                        "false": False,
                        "1": True,
                        "0": False,
                        "yes": True,
                        "no": False,
                    }
                )
                .astype("boolean")
            )
        else:
            new = s.astype("category" if action == "Convert category" else "string")
    else:
        if not numeric(s):
            raise ValueError("Choose a numeric column.")
        lo, hi = params["low"], params["high"]
        if not np.isfinite([lo, hi]).all() or lo > hi:
            raise ValueError("Enter finite, ordered thresholds.")
        flag = (s.lt(lo) | s.gt(hi)).fillna(False)
        if action == "Drop outlier rows":
            return result_rows(flag)
        new = (
            s.astype(float).clip(lo, hi)
            if action == "Cap outliers"
            else s.astype(float).mask(flag, s.median())
        )
    both = s.notna() & new.notna()
    changed = s.isna() ^ new.isna()
    changed.loc[both] = s[both].astype(object).ne(new[both].astype(object))
    if action.startswith("Convert") and s.dtype != new.dtype:
        changed = ~m
    d[c] = new
    preview = pd.DataFrame({"Before": s, "After": new})
    failed = ~m & new.isna()
    if action == "Convert numeric":
        preview["Outcome"] = status
        preview.attrs["outcomes"] = status.value_counts().to_dict()
    if action == "Convert numeric":
        failed = status.eq("Unparseable")
    preview["Conversion failed"] = failed
    preview.attrs["conversion_failures"] = int(failed.sum())
    return (
        d,
        int(changed.sum()),
        preview.loc[changed].sort_values("Conversion failed", ascending=False).head(30),
    )


OP_DESCRIPTIONS = dict(
    zip(
        OPS,
        [
            "Remove whitespace at the start and end of text.",
            "Convert text to lowercase.",
            "Convert text to uppercase.",
            "Capitalize each word.",
            "Replace one exact value with a supplied value.",
            "Fill missing cells with the arithmetic mean.",
            "Fill missing cells with the median.",
            "Fill missing cells with the most frequent observed value.",
            "Fill missing cells with your chosen value.",
            "Carry the previous observation forward in row order.",
            "Carry the next observation backward in row order.",
            "Remove records with missing values in any selected field.",
            "Remove repeated rows using a full-row or custom key.",
            "Parse values using the selected number format and review unsuccessful conversions.",
            "Parse dates with an explicit format.",
            "Store the column as text.",
            "Store distinct labels as categories.",
            "Map yes/no, true/false and 1/0 to boolean values.",
            "Give a field a unique name.",
            "Normalize field names to lowercase with underscores.",
            "Remove the selected fields.",
            "Remove fields without populated values.",
            "Remove fields with exactly one distinct populated value.",
            "Clip values to the chosen bounds.",
            "Replace outside-bound values with the column median.",
            "Remove rows whose value is outside the selected bounds.",
        ],
    )
)
