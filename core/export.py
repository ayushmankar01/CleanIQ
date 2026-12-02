import io
import re
import pandas as pd


def protect(value):
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n"))
        or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


def csv_bytes(df):
    safe = df.map(protect)
    safe.columns = [protect(c) for c in df]
    return safe.to_csv(index=False).encode("utf-8-sig")


def workbook(df):
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Cleaned")
        for row in writer.sheets["Cleaned"]:
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"
    return out.getvalue()
