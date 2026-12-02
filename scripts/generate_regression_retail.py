"""Reproducible fixture. Source row indices below refer to the pre-duplicate frame."""

from pathlib import Path
import numpy as np
import pandas as pd


def generate():
    rng = np.random.default_rng(318)
    n = 500
    category = rng.choice(["Stationery", "Electronics", "Clothing"], n)
    typical = np.select(
        [category == "Stationery", category == "Clothing"], [120, 1100], default=12000
    )
    prices = np.round(typical * rng.uniform(0.8, 1.2, n), 2)
    df = pd.DataFrame(
        {
            "Order_ID": [f"R{i:04d}" for i in range(n)],
            "Order_Date": ["2025-06-15"] * n,
            "Email": [f"customer{i}@example.test" for i in range(n)],
            "City": rng.choice(["Pune", "Bengaluru", "Mumbai"], n),
            "Category": category,
            "Quantity": rng.integers(1, 9, n).astype(str),
            "Unit_Price": prices.astype(str),
            "Payment_Method": rng.choice(["Card", "UPI"], n),
            "Product": rng.choice(["Standard", "Deluxe"], n),
            "Customer_Rating": rng.integers(1, 6, n),
        }
    )
    df.loc[0:4, "Unit_Price"] = "9999999"
    df.loc[5:9, "Unit_Price"] = "unknown"
    df.loc[10:14, "Quantity"] = "three"
    df.loc[15:19, "Quantity"] = "-2"
    df.loc[20:24, "Unit_Price"] = "-20"
    df.loc[25:34, "Email"] = "invalid address"
    df.loc[35:74, "City"] = None
    df.loc[75:84, "Order_Date"] = "15/06/2025"
    df.loc[85:94, "Payment_Method"] = " card "
    df.loc[95:99, "Category"] = "stationery"
    return pd.concat([df, df.tail(15)], ignore_index=True)


if __name__ == "__main__":
    generate().to_csv(
        Path(__file__).resolve().parents[1] / "data/regression_retail.csv", index=False
    )
