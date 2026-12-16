"""Pipeline tests (Phase 15). All data is synthetic.

The data-file tests need the pipeline to have been run once (they read data/raw and
data/processed). The MySQL test needs the Docker container to be running and is skipped,
with a visible reason, if the database cannot be reached.

Run:  .venv\\Scripts\\pytest -v tests/test_pipeline.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC = ROOT / "data" / "raw", ROOT / "data" / "processed"

EXPECTED_COUNTS = {"customers": 1_500, "merchants": 300, "transactions": 74_925,
                   "transaction_features": 74_925, "fraud_predictions": 74_925}


@pytest.fixture(scope="module")
def clean_tx():
    return pd.read_csv(PROC / "clean_transactions.csv")


@pytest.fixture(scope="module")
def features():
    return pd.read_csv(PROC / "featured_transactions.csv")


@pytest.fixture(scope="module")
def scored():
    return pd.read_csv(PROC / "scored_transactions.csv")


# --- Raw data -----------------------------------------------------------------

def test_raw_data_schema():
    required = {
        "raw_transactions.csv": ["transaction_id", "timestamp", "customer_id", "merchant_id", "amount",
                                 "currency", "payment_method", "transaction_type", "channel", "location",
                                 "device_id", "transaction_status", "fraud_label"],
        "raw_customers.csv": ["customer_id", "age", "account_age_days", "country", "income_band"],
        "raw_merchants.csv": ["merchant_id", "merchant_category", "country", "merchant_risk_level"],
    }
    for filename, cols in required.items():
        path = RAW / filename
        assert path.exists(), f"{filename} is missing"
        missing = set(cols) - set(pd.read_csv(path, nrows=5).columns)
        assert not missing, f"{filename} lacks columns {sorted(missing)}"


# --- Cleaning -----------------------------------------------------------------

def test_cleaned_data_integrity(clean_tx):
    customers = pd.read_csv(PROC / "clean_customers.csv")
    merchants = pd.read_csv(PROC / "clean_merchants.csv")

    assert not clean_tx["transaction_id"].duplicated().any()
    assert (clean_tx["amount"] > 0).all()
    assert clean_tx["customer_id"].notna().all() and clean_tx["merchant_id"].notna().all()
    assert clean_tx["customer_id"].isin(customers["customer_id"]).all()
    assert clean_tx["merchant_id"].isin(merchants["merchant_id"]).all()
    assert not customers["customer_id"].duplicated().any()
    assert not merchants["merchant_id"].duplicated().any()
    assert clean_tx.isna().sum().sum() == 0
    # text standardisation: no leading/trailing spaces, canonical channel values only
    assert (clean_tx["channel"] == clean_tx["channel"].str.strip()).all()
    assert set(clean_tx["channel"]) <= {"Online", "In-Store", "Mobile App", "ATM"}


# --- Features -----------------------------------------------------------------

def test_feature_engineering_bounds(features, clean_tx):
    assert len(features) == len(clean_tx)
    assert (features["customer_tx_count_1h"] >= 0).all()
    assert (features["customer_tx_count_24h"] >= 0).all()
    # anything in the last hour is also in the last 24 hours
    assert (features["customer_tx_count_24h"] >= features["customer_tx_count_1h"]).all()
    assert (features["amount_to_avg_ratio"] > 0).all()
    assert set(features["is_night_hours"].unique()) <= {0, 1}
    assert features["hour_of_day"].between(0, 23).all()
    # leakage guard: the model feature file must not carry transaction_status
    assert "transaction_status" not in features.columns


def test_prior_counts_excludes_current_row():
    from features import prior_counts

    minute = pd.Timedelta("1min").value
    hour = pd.Timedelta("1h").value
    # transactions at minutes 0, 10, 20, 90 (sorted)
    times = np.array([0, 10, 20, 90]) * minute
    assert prior_counts(times, hour).tolist() == [0, 1, 2, 0]  # the first one has no history


def test_expanding_average_uses_only_past_amounts():
    from features import add_features

    tx = pd.DataFrame({
        "transaction_id": ["T1", "T2", "T3"],
        "timestamp": pd.to_datetime(["2025-01-01 10:00", "2025-01-01 11:00", "2025-01-01 12:00"]),
        "customer_id": ["C1"] * 3, "merchant_id": ["M1"] * 3,
        "amount": [10.0, 30.0, 500.0], "location": ["US"] * 3, "device_id": ["D1"] * 3,
    })
    customers = pd.DataFrame({"customer_id": ["C1"], "country": ["US"]})
    merchants = pd.DataFrame({"merchant_id": ["M1"], "merchant_risk_level": ["Low"]})
    out = add_features(tx, customers, merchants).set_index("transaction_id")

    assert out.loc["T1", "customer_avg_amount_hist"] == 10.0   # no history: its own amount
    assert out.loc["T2", "customer_avg_amount_hist"] == 10.0   # only T1 is in the past
    assert out.loc["T3", "customer_avg_amount_hist"] == 20.0   # mean of 10 and 30, NOT including 500
    assert out.loc["T3", "amount_to_avg_ratio"] == pytest.approx(500.0 / 21.0)


# --- Risk score ---------------------------------------------------------------

def test_risk_scoring_bounds_and_bands(scored):
    assert scored["risk_score"].between(0, 100).all()
    assert set(scored["risk_band"].unique()) <= {"Low", "Medium", "High", "Critical"}
    assert (scored["risk_score_flag"] == scored["risk_band"].isin(["High", "Critical"]).astype(int)).all()

    expected = pd.cut(scored["risk_score"], bins=[-1, 24, 49, 74, 100],
                      labels=["Low", "Medium", "High", "Critical"]).astype(str)
    assert (scored["risk_band"] == expected).all()


@pytest.mark.parametrize("score, band", [(0, "Low"), (24, "Low"), (25, "Medium"), (49, "Medium"),
                                         (50, "High"), (74, "High"), (75, "Critical"), (100, "Critical")])
def test_band_cutoffs(score, band):
    from risk_scoring import band_of

    assert band_of(score) == band


def test_risk_score_is_capped_and_additive():
    from risk_scoring import SIGNALS, score_transactions

    # one row that triggers every signal, one that triggers none
    base = {"amount": 2000.0, "amount_to_avg_ratio": 5.0, "customer_tx_count_1h": 3,
            "is_high_risk_merchant": 1, "is_location_mismatch": 1, "is_night_hours": 1,
            "device_is_unknown": 1, "if_flag": 1}
    quiet = {"amount": 10.0, "amount_to_avg_ratio": 1.0, "customer_tx_count_1h": 0,
             "is_high_risk_merchant": 0, "is_location_mismatch": 0, "is_night_hours": 0,
             "device_is_unknown": 0, "if_flag": 0}
    out = score_transactions(pd.DataFrame([base, quiet]), amount_threshold=1500.0)

    assert sum(v[0] for v in SIGNALS.values()) > 100        # the cap can actually apply
    assert out.loc[0, "risk_score"] == 100 and out.loc[0, "risk_band"] == "Critical"
    assert out.loc[1, "risk_score"] == 0 and out.loc[1, "risk_band"] == "Low"
    assert out.loc[1, "risk_reasons"] == ""


# --- Model output -------------------------------------------------------------

def test_model_predictions_are_time_split():
    pred = pd.read_csv(PROC / "model_predictions.csv", parse_dates=["timestamp"])
    train, test = pred[pred["split"] == "train"], pred[pred["split"] == "test"]
    assert len(train) > 0 and len(test) > 0
    assert train["timestamp"].max() <= test["timestamp"].min()      # no future data in training
    assert set(pred["rule_flag"].unique()) <= {0, 1}
    assert set(pred["if_flag"].unique()) <= {0, 1}


# --- Database -----------------------------------------------------------------

def test_mysql_database_counts():
    import pymysql
    from db import get_db_connection

    try:
        conn = get_db_connection()
    except pymysql.err.OperationalError as e:
        pytest.skip(f"MySQL container not reachable (error {e.args[0]}); start it with docker start fraud-mysql")

    with conn, conn.cursor() as cur:
        cur.execute("SELECT VERSION()")
        assert cur.fetchone()[0].startswith("8.4")
        for table, expected in EXPECTED_COUNTS.items():
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            assert cur.fetchone()[0] == expected, f"{table} row count differs from the verified number"
