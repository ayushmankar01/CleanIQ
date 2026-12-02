from pathlib import Path
import pandas as pd
import pytest
from core.data import read_data
from core.semantics import infer, parse_numbers, detect
from core.clean import transform
from core.validation import check
from core.workspace import assess, outlier_changes
from core.report import render
from scripts.generate_regression_retail import generate


@pytest.mark.parametrize(
    "field,values,semantic",
    [
        ("Quantity", ["1", "2", "3", "4", "three"], "Numeric candidate"),
        ("Unit_Price", ["₹30", "₹5"], "Currency"),
        ("Serial", ["0001", "0002"], "Identifier"),
        ("Email", ["bad", "x@y.test"], "Email address"),
        ("Mobile", ["9876543210"], "Phone"),
        ("Time", ["2026-12-01T09:10:00"], "Date candidate"),
        ("Active", ["yes", "no"], "Boolean"),
        ("City", ["Pune"] * 10, "Categorical"),
    ],
)
def test_semantics(field, values, semantic):
    assert infer(field, pd.Series(values))[0] == semantic


@pytest.mark.parametrize(
    "value,options,expected",
    [
        ("1,500", {}, None),
        ("1,500", {"locale": "US"}, 1500),
        ("1,50", {"locale": "US"}, None),
        ("1.500,50", {"locale": "European"}, 1500.50),
        ("₹500", {}, None),
        ("₹500", {"currency": True}, 500),
        (" 250 ", {}, 250),
        ("three", {"words": True}, 3),
        ("five", {"words": True}, 5),
        ("-0.25", {}, -0.25),
    ],
)
def test_parser(value, options, expected):
    parsed, _ = parse_numbers(pd.Series([value]), **options)
    assert pd.isna(parsed.iloc[0]) if expected is None else parsed.iloc[0] == expected


def test_conversion_preview():
    df = pd.DataFrame({"Quantity": ["three", "unknown", "4", "oops", None]})
    with pytest.raises(ValueError):
        transform(df, "Convert numeric", ["Quantity"], {"guard_markers": True})
    out, _, sample = transform(
        df, "Convert numeric", ["Quantity"], {"words": True, "markers": True}
    )
    assert out.Quantity.iloc[0] == 3 and out.Quantity.isna().sum() == 3
    assert sample.attrs["outcomes"] == {
        "Converted": 2,
        "Approved marker": 1,
        "Unparseable": 1,
        "Already missing": 1,
    }
    assert df.iloc[0, 0] == "three"
    with pytest.raises(ValueError):
        transform(pd.DataFrame({"Code": ["001"]}), "Convert numeric", ["Code"], {})


@pytest.mark.parametrize(
    "method,k", [("IQR", 1.5), ("Z-score", 3), ("Modified Z-score", 3.5)]
)
def test_grouped(method, k):
    s = pd.Series([*range(20), 1000, *range(100, 120), "bad"])
    groups = pd.Series(["A"] * 21 + ["B"] * 21)
    flags, detail = detect(s, method, k, groups)
    assert flags.row.tolist() == [20]
    assert detail.valid.sum() == 41 and detail.excluded.sum() == 1


@pytest.mark.parametrize(
    "method,k", [("IQR", 1.5), ("Z-score", 3), ("Modified Z-score", 3.5)]
)
def test_insufficient_variation(method, k):
    flags, detail = detect(
        pd.Series([1, 1, 1, 1, None, 3]), method, k, pd.Series(["a"] * 4 + [None, None])
    )
    assert flags.empty and len(detail) == 2
    assert "Too few valid observations" in detail.assessment.values


@pytest.mark.parametrize(
    "kind,values,params,bad",
    [
        ("Email format", ["a@b.co", "a@b", None], {}, [1]),
        ("Non-negative", ["-2", "3", "three", None], {}, [0]),
        ("Range", [1, 2, 6, None], {"min": 1, "max": 5}, [2]),
        ("Required", [" ", None, "ok"], {}, [0, 1]),
        (
            "Phone format",
            ["+91 1234567890", "123"],
            {"min_digits": 10, "max_digits": 12},
            [1],
        ),
        ("Allowed categories", ["Card", "Cash", None], {"values": ["Cash"]}, [0]),
        ("Valid date", ["2025-05-04", "31/02/2025", None], {}, [1]),
        ("Unique identifier", ["001", "001", "002", None], {}, [0, 1]),
    ],
)
def test_rules(kind, values, params, bad):
    _, mask = check(pd.Series(values), kind, params)
    assert mask.index[mask].tolist() == bad


def test_fixture():
    path = Path(__file__).resolve().parents[1] / "data/regression_retail.csv"
    assert generate().to_csv(index=False).splitlines() == path.read_text(encoding="utf-8").splitlines()
    df = read_data(path.read_bytes(), path.name)
    before = df.copy()
    rules = [("Unit_Price", "Non-negative", {}), ("Quantity", "Non-negative", {})]
    t, m, p, f = assess(df, rules)
    assert (m["Rows"], m["Duplicates"], m["Missing"], m["Validation"]) == (
        515,
        15,
        40,
        20,
    )
    flagged, _ = detect(df.Unit_Price)
    assert set(df.loc[flagged.row, "Order_ID"]) >= set(f"R{i:04d}" for i in range(5))
    assert t.at["Unit_Price", "outliers"] == len(flagged)
    assert [v["flagged"] for v in f] == [10, 5, 5]
    pd.testing.assert_frame_equal(df, before)
    assert assess(df.drop_duplicates(), rules)[1]["Rows"] == 500


def test_weights_and_coverage():
    df = pd.DataFrame({"x": ["1", "2", "3", "4", "bad"]})
    _, m, p, _ = assess(df)
    assert p.set_index("dimension").at["Type conformity", "score"] == 80
    assert p.set_index("dimension").at["Validity", "weight_pct"] == 0
    assert m["Score"] == pytest.approx((40 * 100 + 30 * 100 + 15 * 100 + 5 * 80) / 90)
    assert assess(pd.DataFrame({"v": [None, None]}))[1]["Score"] == pytest.approx(
        (0 + 30 * 50) / 70
    )
    duplicate = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    assert assess(duplicate)[1]["Score"] < m["Score"]


def test_report_escaping():
    df = pd.DataFrame({"<script>": ["SECRET_RAW", None]})
    t, m, p, f = assess(df)
    pair = pd.DataFrame({"Original": m, "Cleaned": m, "Change": 0.0})
    html = render("<img onerror=x>", pair, p, t, f, [], 0)
    assert "&lt;img" in html and "&lt;script&gt;" in html and "<script>" not in html
    assert "SECRET_RAW" not in html and "@media print" in html and ">NaN<" not in html


def test_detectability_change():
    a = pd.DataFrame({"x": ["bad", "bad", "1", "1", "50"]})
    b = pd.DataFrame({"x": [1, 1, 1, 1, 50]})
    changes = outlier_changes(a, b, assess(a)[0], assess(b)[0])
    assert changes.iloc[0].newly_detectable == 1


def test_reviewed_session_and_audit():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=25
    )
    at = app.run()

    def button(name):
        return next(b for b in at.button if b.label == name)

    def click(name):
        button(name).click().run()
        assert not at.exception

    click("Load sample dataset")
    first = at.session_state["original"].copy()
    at.radio(key="nav").set_value("Data Cleaning").run()
    next(x for x in at.selectbox if x.label == "Operation").set_value(
        "Remove duplicates"
    ).run()
    click("Add manual operation")
    click("Preview selected operations")
    assert button("Apply selected operations").disabled
    next(x for x in at.checkbox if x.label.startswith("I reviewed")).check().run()
    click("Apply selected operations")
    state = at.session_state
    assert (
        state["history"][-1]["affected"] == 20
        and state["history"][-1]["source"] == "Manual"
    )
    assert not state["plan"] and "preview" not in state
    pd.testing.assert_frame_equal(first, state["original"])
    click("Undo last operation")
    assert at.session_state["history"][-1]["operation"] == "Undo"
    pd.testing.assert_frame_equal(first, at.session_state["working"])
    fresh = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
    assert "working" not in fresh.session_state
