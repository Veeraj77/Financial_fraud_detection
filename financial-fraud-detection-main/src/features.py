"""Leakage-safe feature engineering (Phase 4).

Every feature for a transaction uses only that transaction's own fields and
information from EARLIER transactions. fraud_label is never used to build a
feature, and transaction_status is excluded from the model features.

Run:  .venv\\Scripts\\python src\\features.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, REPORT = ROOT / "data" / "processed", ROOT / "reports" / "feature_dictionary.md"

FEATURE_COLS = [
    "amount", "log_amount", "hour_of_day", "is_night_hours",
    "customer_tx_count_1h", "customer_tx_count_24h",
    "customer_avg_amount_hist", "amount_to_avg_ratio",
    "is_location_mismatch", "is_high_risk_merchant", "device_is_unknown",
]
ID_COLS = ["transaction_id", "timestamp", "customer_id", "merchant_id", "fraud_label"]


def prior_counts(times, window):
    """For each row: number of EARLIER rows of the same customer within `window`.

    `times` must be sorted ascending (int64 ns) within one customer.
    The current row is excluded because only rows before position i are counted.
    """
    start = np.searchsorted(times, times - window, side="left")
    return np.arange(len(times)) - start


def add_features(tx, customers, merchants):
    tx = tx.sort_values(["timestamp", "transaction_id"], kind="stable").reset_index(drop=True)
    tx = tx.merge(customers[["customer_id", "country"]].rename(columns={"country": "customer_country"}),
                  on="customer_id", how="left")
    tx = tx.merge(merchants[["merchant_id", "merchant_risk_level"]], on="merchant_id", how="left")

    tx["log_amount"] = np.log1p(tx["amount"])
    tx["hour_of_day"] = tx["timestamp"].dt.hour
    tx["is_night_hours"] = tx["hour_of_day"].isin([2, 3, 4]).astype(int)

    # Per-customer history, computed in chronological order
    one_hour = pd.Timedelta("1h").value  # nanoseconds
    one_day = pd.Timedelta("24h").value
    ts_ns = tx["timestamp"].astype("datetime64[ns]").astype("int64").to_numpy()

    c1 = np.zeros(len(tx), dtype=int)
    c24 = np.zeros(len(tx), dtype=int)
    for _, idx in tx.groupby("customer_id").indices.items():
        t = ts_ns[idx]  # idx is already in chronological order
        c1[idx] = prior_counts(t, one_hour)
        c24[idx] = prior_counts(t, one_day)
    tx["customer_tx_count_1h"], tx["customer_tx_count_24h"] = c1, c24

    # Expanding mean of this customer's PREVIOUS amounts (current row excluded)
    g = tx.groupby("customer_id")["amount"]
    prior_sum = g.cumsum() - tx["amount"]
    prior_n = g.cumcount()
    hist = prior_sum / prior_n.replace(0, np.nan)
    # First-ever transaction of a customer: no history, so use its own amount (ratio = ~1)
    tx["customer_avg_amount_hist"] = hist.fillna(tx["amount"])
    tx["amount_to_avg_ratio"] = tx["amount"] / (tx["customer_avg_amount_hist"] + 1.0)

    tx["is_location_mismatch"] = ((tx["location"] != "UNKNOWN") & (tx["location"] != tx["customer_country"])).astype(int)
    tx["is_high_risk_merchant"] = (tx["merchant_risk_level"] == "High").astype(int)
    tx["device_is_unknown"] = (tx["device_id"] == "UNKNOWN").astype(int)
    return tx


def main():
    tx = pd.read_csv(PROC / "clean_transactions.csv", parse_dates=["timestamp"])
    cu = pd.read_csv(PROC / "clean_customers.csv")
    me = pd.read_csv(PROC / "clean_merchants.csv")
    out = add_features(tx, cu, me)[ID_COLS + FEATURE_COLS]
    out.to_csv(PROC / "featured_transactions.csv", index=False)
    write_dictionary()
    print(f"Saved featured_transactions.csv: {out.shape[0]:,} rows, {out.shape[1]} columns")
    print(out[FEATURE_COLS].describe().T[["mean", "min", "max"]].round(3).to_string())
    print("Missing values:", int(out.isna().sum().sum()))


def write_dictionary():
    REPORT.write_text("""# Feature Dictionary

*Synthetic data. Features are computed by `src/features.py` and saved to `data/processed/featured_transactions.csv`.*

Rows are sorted by `timestamp` (ties by `transaction_id`) before any feature is built.

## Features
| Feature | Definition | Uses history? |
|---|---|---|
| `amount` | Transaction amount (USD-equivalent) | No |
| `log_amount` | `log(1 + amount)` | No |
| `hour_of_day` | Hour (0-23) of `timestamp` | No |
| `is_night_hours` | 1 if hour is 2, 3 or 4, else 0 | No |
| `customer_tx_count_1h` | Number of this customer's transactions in the 60 minutes before this one (current row excluded) | Yes, past only |
| `customer_tx_count_24h` | Same, for the preceding 24 hours | Yes, past only |
| `customer_avg_amount_hist` | Mean amount of this customer's earlier transactions (expanding mean, current row excluded). For a customer's first transaction there is no history, so its own amount is used (ratio ~ 1) | Yes, past only |
| `amount_to_avg_ratio` | `amount / (customer_avg_amount_hist + 1.0)` | Yes, past only |
| `is_location_mismatch` | 1 if `location` differs from the customer's home `country`; 0 if the same or `location` is `UNKNOWN` | No |
| `is_high_risk_merchant` | 1 if `merchant_risk_level` is High | No |
| `device_is_unknown` | 1 if `device_id` is `UNKNOWN` (missing in the source) | No |

## Leakage safeguards
- **`fraud_label` is not used to build any feature.** It is kept in the file only as the target for evaluation.
- **`transaction_status` is excluded.** Declined/Reversed may be decided after or because of the fraud outcome, so it would leak the target.
- **No future information.** Rolling counts and the expanding mean only look at earlier rows of the same customer. No full-dataset aggregates (for example a customer's overall average) are used.
- **No label-based aggregates** such as merchant fraud rate. Those need labels from earlier periods only and are not part of this phase.
- `merchant_risk_level` and customer `country` are static attributes known before the transaction.

## Known limitations
- The first transactions in the dataset (January 2025) have little or no history, so history features are less informative there.
- `is_location_mismatch` treats a missing location as "no mismatch", so missing data cannot trigger it.
- The data is synthetic, so how well these features work says nothing about real-world performance.
""", encoding="utf-8")


if __name__ == "__main__":
    main()
