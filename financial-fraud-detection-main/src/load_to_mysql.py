"""Load the processed CSVs into MySQL (Phase 10).

Load order follows the foreign keys: customers, merchants, transactions,
transaction_features, fraud_predictions. Everything runs in ONE transaction,
so a failure leaves the database unchanged.

Safety: the script refuses to load into a table that already has rows (it never
deletes data). To reload, clear the tables yourself first.

Run:  .venv\\Scripts\\python src\\load_to_mysql.py
"""
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from db import get_db_connection, get_db_engine

PROC = Path(__file__).resolve().parents[1] / "data" / "processed"
CHUNK = 2000  # rows per INSERT (keeps under MySQL's placeholder limit)

TX_COLS = ["transaction_id", "timestamp", "customer_id", "merchant_id", "amount", "currency",
           "payment_method", "transaction_type", "channel", "location", "device_id",
           "transaction_status", "fraud_label"]
FEATURE_COLS = ["transaction_id", "log_amount", "hour_of_day", "is_night_hours",
                "customer_tx_count_1h", "customer_tx_count_24h", "customer_avg_amount_hist",
                "amount_to_avg_ratio", "is_location_mismatch", "is_high_risk_merchant",
                "device_is_unknown"]
PRED_COLS = ["transaction_id", "split", "rules_flag", "if_anomaly_score", "if_anomaly_flag",
             "risk_score", "risk_band", "risk_score_flag", "risk_reasons"]


def build_tables():
    """Read the CSVs and return {table_name: DataFrame} in load order."""
    customers = pd.read_csv(PROC / "clean_customers.csv")
    merchants = pd.read_csv(PROC / "clean_merchants.csv")
    scored = pd.read_csv(PROC / "scored_transactions.csv", parse_dates=["timestamp"])
    # The scored file has features and scores only; the descriptive columns live in the clean file.
    clean_tx = pd.read_csv(PROC / "clean_transactions.csv", parse_dates=["timestamp"])
    assert set(clean_tx["transaction_id"]) == set(scored["transaction_id"]), "scored and clean transaction IDs differ"
    scored = scored.rename(columns={"rule_flag": "rules_flag", "if_flag": "if_anomaly_flag"})
    return {
        "customers": customers[["customer_id", "age", "account_age_days", "country", "income_band"]],
        "merchants": merchants[["merchant_id", "merchant_category", "country", "merchant_risk_level"]],
        "transactions": clean_tx[TX_COLS].sort_values("transaction_id").reset_index(drop=True),
        "transaction_features": scored[FEATURE_COLS],
        "fraud_predictions": scored[PRED_COLS],
    }


def main():
    tables = build_tables()
    engine = get_db_engine()

    with engine.begin() as conn:
        for name in tables:  # refuse to append onto existing data
            n = conn.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar()
            if n:
                raise SystemExit(f"Table {name} already has {n:,} rows; nothing was loaded. "
                                 "Clear the tables manually if you want to reload.")
        for name, df in tables.items():
            df.to_sql(name, conn, if_exists="append", index=False, chunksize=CHUNK, method="multi")
            print(f"loaded {name}: {len(df):,} rows")
    print("Committed.\n")
    verify(tables)


def verify(tables):
    """Compare CSV-side counts with MySQL counts."""
    conn = get_db_connection()
    rows = []
    with conn.cursor() as cur:
        for name, df in tables.items():
            cur.execute(f"SELECT COUNT(*) FROM {name}")
            rows.append((f"{name} row count", len(df), cur.fetchone()[0]))
        tx = tables["transactions"]
        cur.execute("SELECT SUM(fraud_label), ROUND(SUM(amount), 2) FROM transactions")
        fraud_db, amount_db = cur.fetchone()
        rows.append(("transactions fraud_label=1", int(tx["fraud_label"].sum()), int(fraud_db)))
        rows.append(("transactions total amount", round(float(tx["amount"].sum()), 2), float(amount_db)))
        cur.execute("SELECT COUNT(*) FROM fraud_predictions WHERE risk_score_flag = 1")
        rows.append(("predictions risk_score_flag=1", int(tables["fraud_predictions"]["risk_score_flag"].sum()), cur.fetchone()[0]))
    conn.close()

    print(f"{'Check':<32}{'CSV':>16}{'MySQL':>16}  Match")
    ok = True
    for label, a, b in rows:
        match = abs(a - b) < 0.01
        ok &= match
        print(f"{label:<32}{a:>16,}{b:>16,}  {'OK' if match else 'MISMATCH'}")
    print("\nALL CHECKS PASSED" if ok else "\nMISMATCH FOUND")


if __name__ == "__main__":
    main()
