"""Transparent additive 0-100 risk score (Phase 6).

The weights and thresholds below are HEURISTIC, chosen by hand from the EDA
and simple fraud-domain logic. They are not statistically trained or optimal.

Run:  .venv\\Scripts\\python src\\risk_scoring.py
"""
from pathlib import Path

import pandas as pd

from features import FEATURE_COLS

ROOT = Path(__file__).resolve().parents[1]
PROC, REPORT = ROOT / "data" / "processed", ROOT / "reports" / "risk_scoring_methodology.md"

# signal name -> (points, human description)
SIGNALS = {
    "pts_high_amount": (20, "amount above the 99th percentile of TRAIN amounts"),
    "pts_amount_deviation": (15, "amount_to_avg_ratio > 3.0"),
    "pts_velocity": (20, "customer_tx_count_1h >= 3"),
    "pts_high_risk_merchant": (10, "is_high_risk_merchant == 1"),
    "pts_location_mismatch": (15, "is_location_mismatch == 1"),
    "pts_night": (10, "is_night_hours == 1 (02:00-04:59)"),
    "pts_unknown_device": (15, "device_is_unknown == 1 (device_id missing in source)"),
    "pts_anomaly_model": (10, "Isolation Forest flag (if_flag) == 1"),
}
REASON_LABEL = {
    "pts_high_amount": "high amount", "pts_amount_deviation": "amount vs customer average",
    "pts_velocity": "velocity spike", "pts_high_risk_merchant": "high-risk merchant",
    "pts_location_mismatch": "location mismatch", "pts_night": "night hours",
    "pts_unknown_device": "unknown device",
    "pts_anomaly_model": "model anomaly",
}
BANDS = [(0, 24, "Low"), (25, 49, "Medium"), (50, 74, "High"), (75, 100, "Critical")]
AMOUNT_RATIO_THRESHOLD, VELOCITY_THRESHOLD = 3.0, 3


def band_of(score):
    for lo, hi, name in BANDS:
        if lo <= score <= hi:
            return name
    raise ValueError(f"score out of range: {score}")


def score_transactions(df, amount_threshold):
    """Add points per signal, risk_score (0-100), risk_band, risk_score_flag, risk_reasons."""
    df = df.copy()
    df["pts_high_amount"] = (df["amount"] > amount_threshold) * SIGNALS["pts_high_amount"][0]
    df["pts_amount_deviation"] = (df["amount_to_avg_ratio"] > AMOUNT_RATIO_THRESHOLD) * SIGNALS["pts_amount_deviation"][0]
    df["pts_velocity"] = (df["customer_tx_count_1h"] >= VELOCITY_THRESHOLD) * SIGNALS["pts_velocity"][0]
    df["pts_high_risk_merchant"] = (df["is_high_risk_merchant"] == 1) * SIGNALS["pts_high_risk_merchant"][0]
    df["pts_location_mismatch"] = (df["is_location_mismatch"] == 1) * SIGNALS["pts_location_mismatch"][0]
    df["pts_night"] = (df["is_night_hours"] == 1) * SIGNALS["pts_night"][0]
    df["pts_unknown_device"] = (df["device_is_unknown"] == 1) * SIGNALS["pts_unknown_device"][0]
    df["pts_anomaly_model"] = (df["if_flag"] == 1) * SIGNALS["pts_anomaly_model"][0]

    pts = list(SIGNALS)
    df["risk_score"] = df[pts].sum(axis=1).clip(upper=100).astype(int)
    df["risk_band"] = df["risk_score"].map(band_of)
    df["risk_score_flag"] = df["risk_band"].isin(["High", "Critical"]).astype(int)
    df["risk_reasons"] = df[pts].apply(
        lambda r: "; ".join(REASON_LABEL[c] for c in pts if r[c] > 0), axis=1)
    return df


def main():
    pred = pd.read_csv(PROC / "model_predictions.csv", parse_dates=["timestamp"])
    feat = pd.read_csv(PROC / "featured_transactions.csv", parse_dates=["timestamp"])
    df = pred.drop(columns=["amount"]).merge(
        feat.drop(columns=["timestamp", "customer_id", "merchant_id", "fraud_label"]),
        on="transaction_id", how="left", validate="one_to_one")
    assert len(df) == len(pred) and df[FEATURE_COLS].notna().all().all()

    amount_threshold = df.loc[df["split"] == "train", "amount"].quantile(0.99)
    scored = score_transactions(df, amount_threshold)
    scored.to_csv(PROC / "scored_transactions.csv", index=False)
    write_report(scored, amount_threshold)

    print(f"scored_transactions.csv: {len(scored):,} rows, {scored.shape[1]} columns; amount threshold {amount_threshold:,.2f}")
    print("Score range:", scored["risk_score"].min(), "-", scored["risk_score"].max())
    order = [b[2] for b in BANDS]
    t = scored.groupby(["split", "risk_band"]).agg(n=("fraud_label", "size"), fraud=("fraud_label", "sum"))
    t["fraud_rate"] = (t["fraud"] / t["n"]).round(4)
    print(t.reindex(pd.MultiIndex.from_product([["train", "test"], order])).to_string())


def write_report(s, amount_threshold):
    order = [b[2] for b in BANDS]
    sig_rows = "\n".join(f"| {REASON_LABEL[k]} | `{k}` | {v[0]} | {v[1]} |" for k, v in SIGNALS.items())
    band_rows = "\n".join(f"| {n} | {lo}-{hi} |" for lo, hi, n in BANDS)

    def band_table(d):
        g = d.groupby("risk_band").agg(n=("fraud_label", "size"), fraud=("fraud_label", "sum")).reindex(order).fillna(0)
        total, total_fraud = g["n"].sum(), g["fraud"].sum()
        rows = [f"| {b} | {int(r.n):,} | {r.n / total:.2%} | {int(r.fraud):,} | {(r.fraud / r.n if r.n else 0):.2%} | {(r.fraud / total_fraud if total_fraud else 0):.2%} |"
                for b, r in g.iterrows()]
        return ("| Band | Transactions | Share of transactions | Fraud | Fraud rate in band | Share of all fraud captured |\n"
                "|---|---|---|---|---|---|\n" + "\n".join(rows))

    REPORT.write_text(f"""# Risk Scoring Methodology

*Synthetic data. Fraud patterns were deliberately injected, so the results below are not evidence of real-world performance.*

## IMPORTANT: weights and thresholds are heuristic
The point values, thresholds and band cut-offs below were **selected by hand** from the EDA findings and general fraud-domain logic. They were **not statistically trained, tuned or shown to be optimal**. Different weights would give different results. The one data-derived number is the high-amount threshold, which is the 99th percentile of *training* amounts ({amount_threshold:,.2f}); no labels are used for it.

## Score definition
`risk_score = min(sum of points, 100)`. Points are added for each signal that is present:

| Signal | Column | Points | Condition |
|---|---|---|---|
{sig_rows}

The eight signals can sum to 115, so the cap at 100 can apply. Each transaction's per-signal points are saved as `pts_*` columns and a readable `risk_reasons` column in `data/processed/scored_transactions.csv`.

## Risk bands
| Band | Score range |
|---|---|
{band_rows}

`risk_score_flag` = 1 when the band is High or Critical (score >= 50), otherwise 0.

## FACTUAL RESULTS: distribution and fraud capture by band
Train rows are in-sample for the Isolation Forest signal; the test split is out-of-sample.

### Train split ({int((s['split'] == 'train').sum()):,} rows)
{band_table(s[s['split'] == 'train'])}

### Test split ({int((s['split'] == 'test').sum()):,} rows)
{band_table(s[s['split'] == 'test'])}

## Notes
- Fraud rate in a band = fraud transactions / all transactions in that band. "Share of all fraud captured" = fraud in that band / all fraud in the split.
- **Calibration history:** a first version (7 signals, bands cut at 30/60/85) reached a maximum score of 70, left Critical empty and flagged only 12 test rows at >= 60. It was recalibrated by hand (added the unknown-device signal, lowered band cut-offs to 25/50/75) after seeing those results, so this version has been adjusted with knowledge of the data. It is still not statistically optimised, and the test-split tables here are no longer a clean untouched estimate.
- `device_is_unknown` is a data-quality flag (device_id missing in the source), not a "device not seen before for this customer" flag. In this synthetic data missing devices were injected at random (about 0.1% of rows), so this signal is expected to add little.
- The `if_flag` signal comes from an Isolation Forest fitted on the training split only.
""", encoding="utf-8")


if __name__ == "__main__":
    main()
