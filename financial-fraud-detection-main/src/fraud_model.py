"""Baseline rules + Isolation Forest, evaluated on a time-based split (Phase 5).

Train = earliest 70% of transactions (by time), Test = latest 30%.
No random split: the model never sees the future.

Run:  .venv\\Scripts\\python src\\fraud_model.py
"""
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             precision_recall_curve, precision_score,
                             recall_score, f1_score)

from features import FEATURE_COLS

ROOT = Path(__file__).resolve().parents[1]
PROC, OUT, REPORT = ROOT / "data" / "processed", ROOT / "outputs", ROOT / "reports" / "model_preliminary_report.md"

TRAIN_FRACTION = 0.70
SEED = 42
RULE_TX_COUNT_1H = 2  # manual choice: flag if the customer already made MORE than 2 transactions in the past hour


def evaluate(y, flag, score):
    tn, fp, fn, tp = confusion_matrix(y, flag, labels=[0, 1]).ravel()
    return {
        "flagged": int(flag.sum()), "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
        "precision": precision_score(y, flag, zero_division=0),
        "recall": recall_score(y, flag, zero_division=0),
        "f1": f1_score(y, flag, zero_division=0),
        "fpr": fp / (fp + tn),
        "pr_auc": average_precision_score(y, score),
    }


def main():
    df = pd.read_csv(PROC / "featured_transactions.csv", parse_dates=["timestamp"])
    df = df.sort_values(["timestamp", "transaction_id"]).reset_index(drop=True)

    cut = int(len(df) * TRAIN_FRACTION)
    train, test = df.iloc[:cut].copy(), df.iloc[cut:].copy()
    assert train["timestamp"].max() <= test["timestamp"].min()

    # --- Baseline rules (thresholds set by hand / from TRAIN data only, no labels) ---
    amount_threshold = train["amount"].quantile(0.99)

    def rules(d):
        return ((d["amount"] > amount_threshold)
                | ((d["is_night_hours"] == 1) & (d["is_high_risk_merchant"] == 1))
                | (d["customer_tx_count_1h"] > RULE_TX_COUNT_1H)).astype(int)

    # --- Isolation Forest (unsupervised: fitted without labels) ---
    train_fraud_rate = train["fraud_label"].mean()
    iso = IsolationForest(n_estimators=200, contamination=float(train_fraud_rate),
                          random_state=SEED, n_jobs=-1)
    iso.fit(train[FEATURE_COLS])

    out = df[["transaction_id", "timestamp", "customer_id", "merchant_id", "amount", "fraud_label"]].copy()
    out["split"] = ["train"] * cut + ["test"] * (len(df) - cut)
    out["rule_flag"] = rules(df)
    out["if_anomaly_score"] = -iso.decision_function(df[FEATURE_COLS])  # higher = more anomalous
    out["if_flag"] = (iso.predict(df[FEATURE_COLS]) == -1).astype(int)
    OUT.mkdir(exist_ok=True)
    out.to_csv(PROC / "model_predictions.csv", index=False)
    joblib.dump(iso, OUT / "isolation_forest.joblib")

    t = out[out["split"] == "test"]
    y = t["fraud_label"]
    res = {"Baseline rules": evaluate(y, t["rule_flag"], t["rule_flag"]),
           "Isolation Forest": evaluate(y, t["if_flag"], t["if_anomaly_score"])}
    # Rules also evaluated as a score (rule flag is binary, so PR-AUC is based on one operating point)
    plot_pr(t, res)
    write_report(train, test, res, amount_threshold, train_fraud_rate)

    print(f"Train: {len(train):,} rows  {train['timestamp'].min()} -> {train['timestamp'].max()}  fraud {train['fraud_label'].mean():.2%}")
    print(f"Test:  {len(test):,} rows  {test['timestamp'].min()} -> {test['timestamp'].max()}  fraud {test['fraud_label'].mean():.2%}")
    print(pd.DataFrame(res).T.round(4).to_string())


def plot_pr(t, res):
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    p, r, _ = precision_recall_curve(t["fraud_label"], t["if_anomaly_score"])
    ax.plot(r, p, color="#2A6FBB", linewidth=2, label=f"Isolation Forest (PR-AUC {res['Isolation Forest']['pr_auc']:.3f})")
    b = res["Baseline rules"]
    ax.scatter([b["recall"]], [b["precision"]], color="#D9622B", s=60, zorder=3,
               label=f"Baseline rules (P {b['precision']:.2f}, R {b['recall']:.2f})")
    ax.axhline(t["fraud_label"].mean(), color="#8A8F98", linestyle="--", label="No-skill (fraud rate)")
    ax.set_xlabel("Recall"); ax.set_ylabel("Precision")
    ax.set_xlim(0, 1.02); ax.set_ylim(0, 1.02)
    ax.set_title("Precision-recall on the test period", loc="left", fontweight="bold")
    ax.legend(frameon=False, loc="upper right", fontsize=9)
    ax.grid(alpha=0.25)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "model_pr_curve.png", dpi=110)
    plt.close(fig)


def write_report(train, test, res, amount_threshold, train_fraud_rate):
    rows = "\n".join(
        f"| {name} | {m['flagged']:,} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | {m['fpr']:.4f} | {m['pr_auc']:.3f} |"
        for name, m in res.items())
    cms = "\n\n".join(
        f"**{name}**\n\n| | Predicted legit | Predicted fraud |\n|---|---|---|\n| Actual legit | {m['tn']:,} | {m['fp']:,} |\n| Actual fraud | {m['fn']:,} | {m['tp']:,} |"
        for name, m in res.items())
    b, i = res["Baseline rules"], res["Isolation Forest"]
    base_rate = test["fraud_label"].mean()
    REPORT.write_text(f"""# Preliminary Model Report

*Synthetic data. Fraud patterns were deliberately injected, so these results are not evidence of real-world performance.*

## FACTUAL RESULTS

### Time-based split (no random mixing)
| Set | Rows | From | To | Fraud rows | Fraud rate |
|---|---|---|---|---|---|
| Train | {len(train):,} | {train['timestamp'].min()} | {train['timestamp'].max()} | {int(train['fraud_label'].sum()):,} | {train_fraud_rate:.2%} |
| Test | {len(test):,} | {test['timestamp'].min()} | {test['timestamp'].max()} | {int(test['fraud_label'].sum()):,} | {base_rate:.2%} |

The split is the earliest 70% of transactions (by time) for training and the latest 30% for testing. All metrics below are on the test set only.

### Models
- **Baseline rules** flag a transaction if any of: `amount` > {amount_threshold:,.2f} (the 99th percentile of training amounts, computed without labels); night hours (02:00-04:59) AND high-risk merchant; `customer_tx_count_1h` > {RULE_TX_COUNT_1H}. The 1-hour threshold was chosen by hand, not tuned.
- **Isolation Forest** (200 trees, `random_state={SEED}`) was fitted on the training rows using these features: {', '.join(FEATURE_COLS)}. It is unsupervised (no labels used in fitting). Its `contamination` was set to the training fraud rate ({train_fraud_rate:.2%}), which is a label-informed setting a real deployment would have to estimate.
- `transaction_status` and all label-derived values are excluded from the features.

### Test-set metrics
| Model | Flagged | Precision | Recall | F1 | False-positive rate | PR-AUC |
|---|---|---|---|---|---|---|
{rows}

For the rules, PR-AUC is computed from the binary flag (a single operating point). For Isolation Forest it uses the continuous anomaly score.
Fraud rate in the test set is {base_rate:.2%}; a model with no skill would have PR-AUC about {base_rate:.3f}.

### Confusion matrices (test set)
{cms}

Plot: `outputs/model_pr_curve.png`. Predictions for all rows (with a `split` column): `data/processed/model_predictions.csv`. Scores on `train` rows are in-sample and should not be used for evaluation.

## INTERPRETATION
- Because only about {base_rate:.1%} of transactions are fraud, even a small false-positive rate produces many false alarms: the rules flagged {b['fp']:,} legitimate transactions ({b['fpr']:.2%} of legitimate) and Isolation Forest flagged {i['fp']:,} ({i['fpr']:.2%}). Precision falls quickly when the FPR is not tiny.
- Rules: precision {b['precision']:.2f} / recall {b['recall']:.2f}. Isolation Forest: precision {i['precision']:.2f} / recall {i['recall']:.2f}. Compare the two on both numbers, not on either one alone; F1 ({b['f1']:.2f} vs {i['f1']:.2f}) summarises the trade-off.
- Accuracy is not reported because predicting "not fraud" for everything would already score about {1 - base_rate:.1%}.
- Lowering the Isolation Forest threshold would raise recall at the cost of precision; the PR curve shows that trade-off. The threshold here is fixed by `contamination`, not optimised.
- These results mostly reflect how easily the injected patterns are detected. Real fraud is subtler, labels are noisier and patterns drift over time.

## Limitations
- Single time split, no cross-validation or confidence intervals.
- Rule thresholds and `contamination` are manual choices, not statistically optimal.
- Features such as "new device for this customer" are not included (outside the Phase 4 spec).
""", encoding="utf-8")


if __name__ == "__main__":
    main()
