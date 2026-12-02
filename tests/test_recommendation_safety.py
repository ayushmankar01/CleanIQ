import pandas as pd

from core.advice import candidates


def test_safe_imputation_recommendations():
    fields = [
        ("Email", "object", "Email address"),
        ("Phone", "object", "Phone"),
        ("Customer_Name", "object", "Categorical"),
        ("Customer_ID", "object", "Identifier"),
        ("Quantity", "object", "Numeric candidate"),
        ("City", "object", "Categorical"),
        ("Amount", "float64", "Decimal"),
        ("Notes", "object", "Free text"),
        ("Order_Date", "object", "Date candidate"),
    ]

    table = pd.DataFrame([
        {
            "column": name,
            "dtype": dtype,
            "semantic": semantic,
            "missing": 5,
            "non_null": 95,
            "whitespace": 0,
            "issues": "",
        }
        for name, dtype, semantic in fields
    ]).set_index("column")

    options = candidates(table, {"Duplicates": 0})

    actions = {
        (option.column_name, option.recommended_action)
        for option in options
    }

    assert actions == {
        ("City", "Missing to mode"),
        ("Amount", "Missing to median"),
    }


def test_missing_semantic_information():
    table = pd.DataFrame([{
        "column": "Unknown_Field",
        "dtype": "object",
        "missing": 5,
        "non_null": 95,
        "whitespace": 0,
        "issues": "",
    }]).set_index("column")

    assert candidates(table, {"Duplicates": 0}) == []
