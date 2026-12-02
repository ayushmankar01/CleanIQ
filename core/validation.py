"""Domain assumptions are activated only by an explicit rule."""

import pandas as pd
from .data import missing
from .semantics import EMAIL, parse_numbers


def check(s, kind, params):
    present = ~missing(s)
    t = s.astype("string").str.strip()
    assessed = present.copy()
    if kind == "Required":
        assessed[:] = True
        bad = ~present
    elif kind == "Email format":
        bad = ~t.str.fullmatch(EMAIL, na=False)
    elif kind == "Phone format":
        digits = t.str.replace(r"[ ()+-]", "", regex=True)
        bad = ~(
            t.str.fullmatch(r"\+?[0-9 ()-]+", na=False)
            & digits.str.fullmatch(
                r"[0-9]{"
                + str(params.get("min_digits", 7))
                + ","
                + str(params.get("max_digits", 15))
                + "}",
                na=False,
            )
        )
    elif kind in ("Non-negative", "Range"):
        x, _ = parse_numbers(s, currency=True)
        assessed &= x.notna()
        bad = (
            x.lt(0)
            if kind == "Non-negative"
            else ~x.between(params["min"], params["max"])
        )
    elif kind == "Allowed categories":
        bad = ~t.isin(params["values"])
    elif kind == "Valid date":
        bad = pd.to_datetime(
            t, format="mixed", errors="coerce", dayfirst=params.get("dayfirst", False)
        ).isna()
    elif kind == "Unique identifier":
        bad = t.duplicated(keep=False)
    else:
        raise ValueError("Unknown validation rule")
    return assessed, (assessed & bad).fillna(False)


def suggestions(name, semantic):
    result = {
        "Email address": ["Email format"],
        "Phone": ["Phone format"],
        "Identifier": ["Unique identifier"],
        "Date candidate": ["Valid date"],
    }.get(semantic, []).copy()
    if any(k in name.lower() for k in ("price", "quantity", "revenue", "amount")):
        result.append("Non-negative")
    if "rating" in name.lower():
        result.append("Range")
    return result


def validate(df, table, rules):
    active = [
        (c, "Email format", {})
        for c in df
        if table.at[c, "semantic"] == "Email address"
    ]
    active += [r for r in rules if r[0] in df and r not in active]
    findings = []
    failures = {}
    eligible = {}
    for col, kind, p in active:
        tested, failed = check(df[col], kind, p)
        # Required-field failures are already counted under completeness.
        if kind != "Required":
            eligible[col] = eligible.get(col, False) | tested
            failures[col] = failures.get(col, False) | failed
        findings.append(
            dict(
                column=col,
                rule=kind,
                assessed=int(tested.sum()),
                flagged=int(failed.sum()),
                rows=df.index[failed].tolist(),
            )
        )
    return (
        findings,
        sum(int(x.sum()) for x in eligible.values()),
        sum(int(x.sum()) for x in failures.values()),
    )
