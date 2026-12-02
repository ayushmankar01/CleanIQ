from pathlib import Path
import numpy as np
import pandas as pd


def generate():
    rng = np.random.default_rng(42)
    n = 980
    product = rng.choice(["Desk lamp", "Notebook", "Headphones"], n)
    price = np.select(
        [product == "Desk lamp", product == "Notebook"], [45.0, 4.5], default=85.0
    )
    price[:4] = 1200
    product = product.astype(object)
    product[:4] = "Studio monitor set"
    qty = rng.integers(1, 6, n)
    dates = pd.date_range("2025-01-01", periods=n, freq="h")
    frame = pd.DataFrame(
        dict(
            Order_ID=[f"{i:06}" for i in range(n)],
            Customer_ID=rng.integers(1000, 1500, n),
            Order_Date=dates.strftime("%Y-%m-%d"),
            Product=product,
            Category=np.where(product == "Notebook", "Stationery", "Electronics"),
            Quantity=qty.astype(str),
            Unit_Price=price,
            Revenue=qty * price,
            Payment_Method=rng.choice(["UPI", "Card", "Cash"], n),
            City=rng.choice(["Pune", "Mumbai", "Nagpur"], n),
            Customer_Rating=rng.integers(1, 6, n),
        )
    )
    frame.loc[20:39, "City"] = None
    frame.loc[40:59, "City"] = " pune "
    frame.loc[60:69, "Category"] = "electrnics"
    frame.loc[70:79, "Payment_Method"] = "unknown"
    frame.loc[80:89, "Quantity"] = "pending"
    frame.loc[90:99, "Order_Date"] = dates[90:100].strftime("%d/%m/%Y")
    return pd.concat([frame, frame.tail(20)], ignore_index=True)


if __name__ == "__main__":
    generate().to_csv(
        Path(__file__).resolve().parents[1] / "data/sample_dirty_sales.csv", index=False
    )
