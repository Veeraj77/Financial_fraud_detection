"""Generate a SYNTHETIC financial transactions dataset (Phase 1).

All data is fake. Fraud patterns are INTENTIONALLY INJECTED by this script:
  1. high_amount : amount above the 99th percentile of legitimate amounts
  2. burst       : 4-8 rapid transactions within minutes (velocity)
  3. risk_night  : high-risk merchant between 02:00 and 04:59
  4. geo         : transaction country differs from customer's home country,
                   on an unfamiliar device
Legitimate traffic also contains some night activity, high-risk merchants and
travel, so no single pattern perfectly separates fraud from non-fraud.

Note: `amount` is a USD-equivalent value; `currency` is the billing currency.

Run:  .venv\\Scripts\\python src\\generate_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_CUSTOMERS = 1500
N_MERCHANTS = 300
N_TRANSACTIONS = 75_000
FRAUD_RATE = 0.022  # target ~2.2% (inside the 1.5%-3.0% requirement)
START = pd.Timestamp("2025-01-01")
N_DAYS = 181  # 2025-01-01 .. 2025-06-30

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

COUNTRIES = ["US", "UK", "CA", "DE", "FR", "IN", "AU", "SG"]
COUNTRY_P = [0.40, 0.12, 0.08, 0.10, 0.08, 0.10, 0.07, 0.05]
CURRENCY = {"US": "USD", "UK": "GBP", "CA": "CAD", "DE": "EUR",
            "FR": "EUR", "IN": "INR", "AU": "AUD", "SG": "SGD"}
INCOME = ["Low", "Lower-Middle", "Middle", "Upper-Middle", "High"]
INCOME_P = [0.20, 0.25, 0.30, 0.17, 0.08]
INCOME_SPEND = {"Low": 0.6, "Lower-Middle": 0.8, "Middle": 1.0,
                "Upper-Middle": 1.3, "High": 1.8}

# category: (merchant share, median amount)
CATEGORIES = {
    "Grocery": (0.18, 45), "Restaurants": (0.16, 30), "Fuel": (0.08, 50),
    "Online Retail": (0.14, 80), "Electronics": (0.07, 250),
    "Travel": (0.07, 400), "Utilities": (0.08, 90),
    "Entertainment": (0.09, 25), "Healthcare": (0.08, 120),
    "Jewelry & Luxury": (0.05, 600),
}
RISK_LEVELS = ["Low", "Medium", "High"]
RISK_P = [0.70, 0.22, 0.08]

HOUR_W = np.array([1, 1, 1, 1, 1, 2, 4, 6, 8, 9, 10, 11,
                   12, 11, 10, 10, 10, 11, 11, 9, 7, 5, 3, 2], dtype=float)
HOUR_P = HOUR_W / HOUR_W.sum()


def make_customers(rng):
    ids = [f"C{i:05d}" for i in range(1, N_CUSTOMERS + 1)]
    return pd.DataFrame({
        "customer_id": ids,
        "age": np.clip(rng.normal(40, 13, N_CUSTOMERS), 18, 85).astype(int),
        "account_age_days": np.clip(rng.exponential(900, N_CUSTOMERS) + 30,
                                    30, 5000).astype(int),
        "country": rng.choice(COUNTRIES, N_CUSTOMERS, p=COUNTRY_P),
        "income_band": rng.choice(INCOME, N_CUSTOMERS, p=INCOME_P),
    })


def make_merchants(rng):
    cats = list(CATEGORIES)
    shares = np.array([CATEGORIES[c][0] for c in cats])
    return pd.DataFrame({
        "merchant_id": [f"M{i:04d}" for i in range(1, N_MERCHANTS + 1)],
        "merchant_category": rng.choice(cats, N_MERCHANTS, p=shares / shares.sum()),
        "country": rng.choice(COUNTRIES, N_MERCHANTS, p=COUNTRY_P),
        "merchant_risk_level": rng.choice(RISK_LEVELS, N_MERCHANTS, p=RISK_P),
    })


def random_timestamps(rng, n, hours=None):
    """Random timestamps; hour follows HOUR_P unless `hours` is given."""
    days = rng.integers(0, N_DAYS, n)
    if hours is None:
        hours = rng.choice(24, n, p=HOUR_P)
    secs = rng.integers(0, 3600, n)
    return START + pd.to_timedelta(days, "D") + pd.to_timedelta(hours, "h") \
        + pd.to_timedelta(secs, "s")


def legit_amount(rng, cust_rows, merch_rows):
    """Lognormal amount around the merchant category's median."""
    median = merch_rows["merchant_category"].map(
        {c: v[1] for c, v in CATEGORIES.items()}).to_numpy()
    spend = cust_rows["income_band"].map(INCOME_SPEND).to_numpy()
    return np.round(rng.lognormal(np.log(median * spend), 0.6), 2)


def build_base(rng, n, customers, merchants, cust_w, merch_w, hours=None):
    """Legitimate-looking transactions (before fraud modifications)."""
    ci = rng.choice(len(customers), n, p=cust_w)
    mi = rng.choice(len(merchants), n, p=merch_w)
    c, m = customers.iloc[ci].reset_index(drop=True), merchants.iloc[mi].reset_index(drop=True)

    # Home location, with 3% legitimate travel abroad
    location = c["country"].to_numpy().copy()
    travel = rng.random(n) < 0.03
    location[travel] = rng.choice(COUNTRIES, travel.sum())

    # Each customer owns 2 devices; 2% of legit usage is on a new device
    dev = [f"D{cid[1:]}-{k}" for cid, k in zip(c["customer_id"], rng.integers(1, 3, n))]
    new_dev = rng.random(n) < 0.02
    dev = np.where(new_dev, [f"DX{x:05d}" for x in rng.integers(1, 3000, n)], dev)

    ttype = rng.choice(["Purchase", "Bill Payment", "Cash Withdrawal", "Refund"],
                       n, p=[0.85, 0.08, 0.04, 0.03])
    channel = np.where(ttype == "Cash Withdrawal", "ATM",
                       rng.choice(["Online", "In-Store", "Mobile App"], n, p=[0.40, 0.40, 0.20]))
    return pd.DataFrame({
        "timestamp": random_timestamps(rng, n, hours),
        "customer_id": c["customer_id"],
        "merchant_id": m["merchant_id"],
        "amount": legit_amount(rng, c, m),
        "currency": np.where(rng.random(n) < 0.85, "USD", c["country"].map(CURRENCY)),
        "payment_method": rng.choice(["Credit Card", "Debit Card", "Digital Wallet", "Bank Transfer"],
                                     n, p=[0.45, 0.35, 0.12, 0.08]),
        "transaction_type": ttype,
        "channel": channel,
        "location": location,
        "device_id": dev,
        "transaction_status": rng.choice(["Approved", "Declined", "Reversed"], n, p=[0.94, 0.045, 0.015]),
        "fraud_label": 0,
        "_home": c["country"].to_numpy(),
    })


def make_fraud(rng, customers, merchants, cust_w, merch_w, high_amt, n_fraud):
    """Inject fraud patterns. Returns exactly n_fraud rows."""
    # Fraud targets newer accounts a bit more often
    fraud_cust_w = cust_w * np.where(customers["account_age_days"] < 365, 2.0, 1.0)
    fraud_cust_w = fraud_cust_w / fraud_cust_w.sum()
    high_risk_w = merch_w * (merchants["merchant_risk_level"] == "High").to_numpy()
    high_risk_w = high_risk_w / high_risk_w.sum()
    fraud_devices = [f"DX{x:05d}" for x in range(9001, 9201)]  # shared fraud-ring devices

    share = {"high_amount": 0.25, "burst": 0.25, "risk_night": 0.25, "geo": 0.25}
    parts = []

    # 1. high amount
    n = int(n_fraud * share["high_amount"])
    d = build_base(rng, n, customers, merchants, fraud_cust_w, merch_w)
    d["amount"] = np.round(high_amt * rng.uniform(1.1, 3.0, n), 2)
    d["channel"] = rng.choice(["Online", "Mobile App"], n)
    parts.append(d)

    # 2. bursts: 4-8 rapid transactions, same customer and device
    target, rows = int(n_fraud * share["burst"]), []
    while sum(len(r) for r in rows) < target:
        k = int(rng.integers(4, 9))
        b = build_base(rng, 1, customers, merchants, fraud_cust_w, merch_w)
        b = pd.concat([b] * k, ignore_index=True)
        gaps = rng.integers(15, 150, k).cumsum()
        b["timestamp"] = b["timestamp"] + pd.to_timedelta(gaps, "s")
        b["amount"] = np.round(rng.uniform(20, 400, k), 2)
        b["merchant_id"] = merchants["merchant_id"].iloc[rng.choice(len(merchants), k, p=merch_w)].to_numpy()
        b["channel"] = "Online"
        b["device_id"] = rng.choice(fraud_devices)
        rows.append(b)
    parts.append(pd.concat(rows, ignore_index=True).iloc[:target])

    # 3. high-risk merchant at night (02:00-04:59)
    n = int(n_fraud * share["risk_night"])
    d = build_base(rng, n, customers, merchants, fraud_cust_w, high_risk_w,
                   hours=rng.integers(2, 5, n))
    d["amount"] = np.round(d["amount"] * rng.uniform(1.5, 4.0, n), 2)
    parts.append(d)

    # 4. geographic mismatch on an unfamiliar device
    n = n_fraud - sum(len(p) for p in parts)
    d = build_base(rng, n, customers, merchants, fraud_cust_w, merch_w)
    d["location"] = [rng.choice([c for c in COUNTRIES if c != h]) for h in d["_home"]]
    d["device_id"] = rng.choice(fraud_devices, n)
    d["channel"] = "Online"
    d["amount"] = np.round(d["amount"] * rng.uniform(1.5, 3.5, n), 2)
    parts.append(d)

    fraud = pd.concat(parts, ignore_index=True)
    fraud["fraud_label"] = 1
    fraud["transaction_status"] = rng.choice(["Approved", "Declined", "Reversed"],
                                             len(fraud), p=[0.70, 0.25, 0.05])
    return fraud


def inject_dirt(rng, tx):
    """Add controlled, realistic data-quality problems for the cleaning phase.

    Runs after all clean data is built, so the underlying data is unchanged.
    Problems (each on different rows): 100 missing device_id, 100 missing
    location, 25 negative + 25 zero amounts, ~6% messy channel/payment_method
    text, 25 orphan customer_ids, 150 duplicated rows.
    """
    tx = tx.copy()
    pick = iter(rng.permutation(len(tx)))  # disjoint row positions
    take = lambda n: [next(pick) for _ in range(n)]
    col = tx.columns.get_loc

    tx.iloc[take(100), col("device_id")] = np.nan
    tx.iloc[take(100), col("location")] = np.nan
    tx.iloc[take(25), col("amount")] *= -1
    tx.iloc[take(25), col("amount")] = 0.0
    tx.iloc[take(25), col("customer_id")] = [f"C9{i:04d}" for i in range(1, 26)]

    for name in ["channel", "payment_method"]:
        rows = take(int(len(tx) * 0.06))
        vals = tx.iloc[rows, col(name)].astype(str)
        style = rng.integers(0, 3, len(rows))
        messy = np.where(style == 0, vals.str.lower(),
                         np.where(style == 1, vals.str.upper(), vals + " "))
        tx.iloc[rows, col(name)] = messy

    dups = tx.iloc[rng.choice(len(tx), 150, replace=False)]
    tx = pd.concat([tx, dups]).sort_values(["timestamp", "transaction_id"], kind="stable")
    return tx.reset_index(drop=True)


def main():
    rng = np.random.default_rng(SEED)
    customers, merchants = make_customers(rng), make_merchants(rng)

    cust_w = rng.lognormal(0, 0.6, N_CUSTOMERS); cust_w /= cust_w.sum()
    merch_w = rng.lognormal(0, 0.8, N_MERCHANTS); merch_w /= merch_w.sum()

    n_fraud = int(round(N_TRANSACTIONS * FRAUD_RATE))
    legit = build_base(rng, N_TRANSACTIONS - n_fraud, customers, merchants, cust_w, merch_w)
    high_amt = legit["amount"].quantile(0.99)
    fraud = make_fraud(rng, customers, merchants, cust_w, merch_w, high_amt, n_fraud)

    tx = pd.concat([legit, fraud], ignore_index=True).drop(columns="_home")
    tx = tx.sort_values("timestamp").reset_index(drop=True)
    tx.insert(0, "transaction_id", [f"T{i:07d}" for i in range(1, len(tx) + 1)])
    tx["timestamp"] = tx["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    tx = inject_dirt(rng, tx)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    tx.to_csv(RAW_DIR / "raw_transactions.csv", index=False)
    customers.to_csv(RAW_DIR / "raw_customers.csv", index=False)
    merchants.to_csv(RAW_DIR / "raw_merchants.csv", index=False)
    print(f"Saved {len(tx):,} transactions, {len(customers):,} customers, "
          f"{len(merchants):,} merchants to {RAW_DIR}")


if __name__ == "__main__":
    main()
