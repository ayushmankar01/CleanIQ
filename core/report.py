from html import escape
from datetime import datetime, timezone
import pandas as pd

from pathlib import Path
from string import Template


def display(value):
    if pd.isna(value):
        return "N/A"
    if isinstance(value, (float, int)):
        return (
            f"{value:,.2f}".rstrip("0").rstrip(".")
            if isinstance(value, float)
            else f"{value:,}"
        )
    return str(value)


def render(filename, pair, dimensions, table, findings, history, operations):
    def section(title, df):
        body = (
            df.to_html(
                index=False, escape=True, border=0, na_rep="N/A", float_format=display
            )
            if len(df)
            else "<p>No findings recorded.</p>"
        )
        return f"<section><h2>{title}</h2>{body}</section>"

    badges = "".join(
        f"<div class=card>{escape(k)}<b>{escape(display(pair.at[k, 'Cleaned']))}</b></div>"
        for k in ("Rows", "Columns", "Missing", "Duplicates", "Score")
    )
    audit = pd.DataFrame(
        [
            {
                k: r[k]
                for k in ("timestamp", "operation", "source", "affected", "status")
            }
            for r in history
        ]
    )
    validation = pd.DataFrame(
        [{k: v for k, v in f.items() if k != "rows"} for f in findings]
    )
    loss = int(-pair.loc["Rows", "Change"])
    text = ""
    # Keep raw labels, replacement literals, row IDs and user-entered parameters out of the default report.
    text += section("Before and after", pair.rename_axis("Metric").reset_index())
    fields = [
        col
        for col in (
            "dimension",
            "score_original",
            "score_cleaned",
            "weight_pct_cleaned",
            "assessed_cleaned",
            "failed_cleaned",
        )
        if col in dimensions
    ]
    text += section(
        "Quality dimensions",
        dimensions[fields].rename(
            columns={
                "dimension": "Dimension",
                "score_original": "Before",
                "score_cleaned": "After",
                "weight_pct_cleaned": "Effective weight (%)",
                "assessed_cleaned": "Assessed",
                "failed_cleaned": "Failures",
            }
        ),
    )
    text += section(
        "Column findings",
        table[["semantic", "dtype", "missing", "markers", "whitespace"]]
        .rename_axis("Column")
        .reset_index(),
    )
    text += section("Validation findings", validation)
    text += section(
        "Outlier analysis · global IQR",
        table.loc[
            table.valid_numeric.notna(),
            ["valid_numeric", "excluded_numeric", "lower", "upper", "outliers"],
        ]
        .rename_axis("Column")
        .reset_index()
        if "valid_numeric" in table
        else pd.DataFrame(),
    )
    text += section("Cleaning operations and audit history", audit)
    text += "<section><h2>Remaining issues and next steps</h2><ul>"
    for k, msg in [
        ("Missing", "Review missing fields before imputation."),
        ("Validation", "Review failed rules with the data owner."),
        ("Duplicates", "Inspect repeated rows before removal."),
        ("Outliers", "Compare flagged values within relevant business groups."),
    ]:
        if pair.at[k, "Cleaned"]:
            text += f"<li>{msg}</li>"
    text += "</ul></section><section><h2>Methodology and limits</h2><p>Scores use weighted pass rates among assessed dimensions only. Global IQR flags values outside Q1 − 1.5 × IQR and Q3 + 1.5 × IQR. Parsing coverage, group composition and changed values can affect counts. Statistical flags do not establish invalidity. History retains up to 500 events.</p></section>"

    template = Template(
        (
            Path(__file__).resolve().parents[1] / "templates/quality-report.html"
        ).read_text(encoding="utf-8")
    )
    return template.substitute(
        filename=escape(filename),
        generated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        operations=int(operations),
        loss=loss,
        badges=badges,
        content=text,
    )
