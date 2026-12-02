import io
import json
from pathlib import Path
import pandas as pd
import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest
from core.data import read_data, profile
from core.clean import transform
from core.advice import candidates, payload, validate_selection
from core.export import csv_bytes, workbook

ROOT = Path(__file__).resolve().parents[1]


def sample():
    return read_data((ROOT / "data/sample_dirty_sales.csv").read_bytes(), "sales.csv")


def test_sample():
    d = sample()
    t, m, _ = profile(d)
    assert (len(d), m["Duplicates"], m["Missing"], t.at["City", "whitespace"]) == (
        1000,
        20,
        20,
        20,
    )
    assert d.Order_ID.iloc[0] == "000000"
    assert t.at["Order_ID", "outliers"] == 0


@pytest.mark.parametrize(
    "blob", [b"", b"a,b\n", b"a,a\n1,2", b"a,b\n1,2,3", b"a,\n1,2"]
)
def test_bad_csv(blob):
    with pytest.raises(ValueError):
        read_data(blob, "x.csv")


def test_delimited():
    d = read_data("City;Postal\nMünchen;00123".encode("cp1252"), "x.csv")
    assert d.iloc[0].tolist() == ["München", "00123"]


def test_excel():
    d = pd.DataFrame({"Name": ["=2+2", "abc"], "Amount": [-3, 2]})
    blob = workbook(d)
    assert load_workbook(io.BytesIO(blob)).active["A2"].data_type == "s"
    assert read_data(blob, "x.xlsx").iloc[0].tolist() == ["=2+2", -3]
    assert "'=2+2,-3" in csv_bytes(d).decode("utf-8-sig")


@pytest.mark.parametrize(
    "op,params",
    [
        ("Trim", {}),
        ("Lowercase", {}),
        ("Uppercase", {}),
        ("Title case", {}),
        ("Replace value", {"old": "AA", "value": "B"}),
        ("Missing to mode", {}),
        ("Missing to custom", {"value": "B"}),
        ("Forward fill", {}),
        ("Backward fill", {}),
        ("Drop missing rows", {}),
        ("Convert category", {}),
        ("Convert string", {}),
        ("Convert boolean", {}),
        ("Convert date", {}),
        ("Convert numeric", {}),
        ("Rename", {"value": "new"}),
        ("Drop columns", {}),
        ("Remove duplicates", {"keep": "last"}),
        ("Standardize names", {}),
        ("Drop empty columns", {}),
        ("Drop constant columns", {}),
    ],
)
def test_operations(op, params):
    df = pd.DataFrame(
        {"Label": [" AA", "AA", None, "Yes", "AA"], "Value": [1, 1, 2, 3, 1]}
    )
    old = df.copy()
    new, n, _ = transform(df, op, ["Label"], params)
    pd.testing.assert_frame_equal(old, df)
    assert n >= 0 and isinstance(new, pd.DataFrame)


@pytest.mark.parametrize(
    "op",
    [
        "Missing to mean",
        "Missing to median",
        "Cap outliers",
        "Outliers to median",
        "Drop outlier rows",
    ],
)
def test_numeric(op):
    d = pd.DataFrame({"v": [1, 1, None, 500]})
    out, n, _ = transform(d, op, ["v"], {"low": 0, "high": 4})
    assert n == 1
    assert out.v.max() <= 4 if "outlier" in op.lower() else out.v.isna().sum() == 0


def test_scores():
    d = pd.DataFrame({"x": [1, 1, 10, 1000]})
    _, m, parts = profile(d, ("x", 0, 15))
    assert m["Score"] == pytest.approx((40 + 30 * 0.75 + 10 * 0.75) / 80 * 100)
    assert parts.weight_pct.sum() == pytest.approx(100)
    assert profile(d.iloc[:0])[1]["Score"] is None


def test_recommendations():
    t, m, _ = profile(sample())
    opts = candidates(t, m)
    assert "Customer_ID" not in json.dumps(payload(t, m, opts, ""))
    meta = payload(t, m, opts, "")
    candidate = meta["candidates"][0]

    def response(item):
        return json.dumps({"recommendations": [item]})

    assert (
        validate_selection(response(candidate), opts, meta)[0].recommended_action
        == "Remove duplicates"
    )
    for bad in [
        "oops",
        '{"recommendations":[]}',
        *[
            response(dict(candidate, **patch))
            for patch in [
                {"column_name": "FAKE"},
                {"recommended_action": "execute"},
                {"parameters": {"keep": "all"}},
                {"affected_records_estimate": 20000},
                {"recommendation_id": "FAKE"},
            ]
        ],
    ]:
        with pytest.raises(ValueError):
            validate_selection(bad, opts, meta)


def test_session():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()

    def click(label):
        next(b for b in at.button if b.label == label).click().run()
        assert not at.exception

    def nav(page):
        at.radio(key="nav").set_value(page).run()
        assert not at.exception

    click("Load sample dataset")
    nav("AI Recommendations")
    click("Add to plan")
    nav("Data Cleaning")
    click("Preview selected operations")
    next(c for c in at.checkbox if c.label.startswith("I reviewed")).check().run()
    click("Apply selected operations")
    assert len(at.session_state["working"]) == 980
    nav("Results & Comparison")
    nav("Export Data")
    click("Prepare Excel workbook")
    nav("Data Cleaning")
    click("Undo last operation")
    assert len(at.session_state["working"]) == 1000


def test_invalid_conversion_and_all_null():
    d = pd.DataFrame({"x": ["1", "bad"], "empty": [None, None], "constant": [1, 1]})
    new, n, preview = transform(d, "Convert numeric", ["x"], {})
    assert (
        n == 2 and new.x.isna().sum() == 1 and preview["Conversion failed"].sum() == 1
    )
    assert "Empty column" in profile(d)[0].at["empty", "issues"]
    assert list(transform(d, "Drop constant columns", [], {})[0]) == ["x", "empty"]


def test_fallback_and_reset(monkeypatch):
    from unittest.mock import patch

    monkeypatch.setenv("GEMINI_API_KEY", "mock-only")
    monkeypatch.setenv("GEMINI_MODEL", "mock-only")
    with patch("core.advice.generate", side_effect=TimeoutError):
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()

        def click(label):
            next(b for b in at.button if b.label == label).click().run()
            assert not at.exception

        click("Load sample dataset")
        at.radio(key="nav").set_value("AI Recommendations").run()
        at.checkbox[0].check().run()
        click("Generate AI recommendations")
        assert at.warning and at.session_state["source"] == "Rule-based"
        click("Dismiss")
        click("Add to plan")
        at.radio(key="nav").set_value("Data Cleaning").run()
        click("Preview selected operations")
        next(c for c in at.checkbox if c.label.startswith("I reviewed")).check().run()
        click("Apply selected operations")
        next(
            c for c in at.checkbox if c.label.startswith("Confirm restore")
        ).check().run()
        click("Reset to original")
        pd.testing.assert_frame_equal(
            at.session_state["working"], at.session_state["original"]
        )


def test_sdk_request_roundtrip(monkeypatch):
    """Run the installed Google SDK against a synthetic HTTP response."""
    import httpx
    from google import genai
    from core.advice import generate

    for key in list(__import__("os").environ):
        if key.lower() in {"all_proxy", "http_proxy", "https_proxy"}:
            monkeypatch.delenv(key)
    table, metrics, _ = profile(sample())
    options = candidates(table, metrics)
    meta = payload(table, metrics, options, "")

    def respond(request):
        body = json.loads(request.content)
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        chosen = meta["candidates"][0]
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "role": "model",
                            "parts": [
                                {"text": json.dumps({"recommendations": [chosen]})}
                            ],
                        },
                        "finishReason": "STOP",
                    }
                ]
            },
        )

    actual = genai.Client

    def mock_client(api_key, http_options):
        http_options.client_args = {
            "transport": httpx.MockTransport(respond),
            "trust_env": False,
        }
        return actual(api_key=api_key, http_options=http_options)

    monkeypatch.setattr(genai, "Client", mock_client)
    assert generate("mock", "test-model", meta, options)[0] == options[0]


def test_summary_order(monkeypatch):
    from core import advice

    facts = ["20 duplicate rows before cleaning.", "0 duplicate rows after cleaning."]
    monkeypatch.setattr(advice, "structured_request", lambda *args: '{"order":[1,0]}')
    assert advice.summarize("mock", "model", facts).endswith(facts[0])
    monkeypatch.setattr(advice, "structured_request", lambda *args: '{"order":[1,1]}')
    with pytest.raises(ValueError):
        advice.summarize("mock", "model", facts)
