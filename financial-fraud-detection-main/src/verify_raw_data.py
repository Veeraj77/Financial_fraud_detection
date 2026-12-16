"""Quick checks on the raw synthetic data (Phase 1).

Run:  .venv\\Scripts\\python src\\verify_raw_data.py
"""
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def main():
    tx = pd.read_csv(RAW_DIR / "raw_transactions.csv")
    cu = pd.read_csv(RAW_DIR / "raw_customers.csv")
    me = pd.read_csv(RAW_DIR / "raw_merchants.csv")

    print("== Row counts ==")
    print(f"transactions: {len(tx):,}\ncustomers:    {len(cu):,}\nmerchants:    {len(me):,}")

    print("\n== Fraud label distribution ==")
    vc = tx["fraud_label"].value_counts().sort_index()
    for label, n in vc.items():
        print(f"fraud_label={label}: {n:,} ({n / len(tx):.2%})")

    print("\n== Missing values (total per file) ==")
    for name, df in [("transactions", tx), ("customers", cu), ("merchants", me)]:
        print(f"{name}: {int(df.isna().sum().sum())}")

    print("\n== Duplicate IDs ==")
    print("transaction_id:", int(tx["transaction_id"].duplicated().sum()))
    print("customer_id:   ", int(cu["customer_id"].duplicated().sum()))
    print("merchant_id:   ", int(me["merchant_id"].duplicated().sum()))

    print("\n== Referential integrity (orphan keys) ==")
    print("unknown customer_id:", int((~tx["customer_id"].isin(cu["customer_id"])).sum()))
    print("unknown merchant_id:", int((~tx["merchant_id"].isin(me["merchant_id"])).sum()))

    print("\n== Basic distributions ==")
    print(tx["amount"].describe().round(2).to_string())
    print("\nFraud rate by hour group:")
    hour = pd.to_datetime(tx["timestamp"]).dt.hour
    print(tx.groupby(pd.cut(hour, [-1, 1, 4, 11, 17, 23],
                            labels=["00-01", "02-04", "05-11", "12-17", "18-23"]),
                     observed=True)["fraud_label"].mean().round(4).to_string())
    for col in ["channel", "payment_method", "transaction_status"]:
        print(f"\n{col} (count / fraud rate):")
        g = tx.groupby(col)["fraud_label"].agg(["count", "mean"]).round(4)
        print(g.to_string())
    print("\nDate range:", tx["timestamp"].min(), "->", tx["timestamp"].max())


if __name__ == "__main__":
    main()
