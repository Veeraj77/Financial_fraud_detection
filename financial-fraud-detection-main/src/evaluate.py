"""Compare baseline rules, Isolation Forest and the risk score on the TEST split (Phase 7).

Run:  .venv\\Scripts\\python src\\evaluate.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fraud_model import evaluate

ROOT = Path(__file__).resolve().parents[1]
PROC, OUT, REPORT = ROOT / "data" / "processed", ROOT / "outputs", ROOT / "reports" / "model_report.md"
BAND_ORDER = ["Low", "Medium", "High", "Critical"]
FLAG_CUTOFF = 50  # High band starts here (must match risk_scoring.BANDS)
LOWER_CUTOFF = 25  # illustrative: Medium band starts here
SCORE_NAME = f"Risk score (>= {FLAG_CUTOFF})"
BLUE, ORANGE, GRAY = "#2A6FBB", "#D9622B", "#8A8F98"


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)


def main():
    OUT.mkdir(exist_ok=True)
    df = pd.read_csv(PROC / "scored_transactions.csv")
    t = df[df["split"] == "test"].reset_index(drop=True)
    y = t["fraud_label"]

    res = {
        "Baseline rules": evaluate(y, t["rule_flag"], t["rule_flag"]),
        "Isolation Forest": evaluate(y, t["if_flag"], t["if_anomaly_score"]),
        SCORE_NAME: evaluate(y, t["risk_score_flag"], t["risk_score"]),
    }
    for m in res.values():
        m["flag_rate"] = m["flagged"] / len(t)

    # Band table (test)
    bands = t.groupby("risk_band").agg(n=("fraud_label", "size"), fraud=("fraud_label", "sum")).reindex(BAND_ORDER).fillna(0)
    bands["rate"] = np.where(bands["n"] > 0, bands["fraud"] / bands["n"].replace(0, np.nan), 0)

    # Extra, clearly labelled: cumulative view if the cut-off were lowered to Medium (>= 30)
    medium = evaluate(y, (t["risk_score"] >= LOWER_CUTOFF).astype(int), t["risk_score"])
    medium["flag_rate"] = medium["flagged"] / len(t)

    plot_comparison(res)
    plot_bands(bands)
    write_report(t, res, bands, medium)

    print(f"Test rows: {len(t):,}, fraud {int(y.sum()):,} ({y.mean():.2%})")
    print(pd.DataFrame(res).T[["flagged", "flag_rate", "precision", "recall", "f1", "fpr", "pr_auc", "tn", "fp", "fn", "tp"]].round(4).to_string())
    print("\nRisk band distribution (test):")
    print(bands.assign(rate=bands["rate"].round(4)).to_string())
    print("\nIf cut-off lowered to score >= %d:" % LOWER_CUTOFF, {k: round(v, 4) for k, v in medium.items()})


def plot_comparison(res):
    names, metrics = list(res), ["precision", "recall", "f1"]
    x, w = np.arange(len(names)), 0.26
    colors = [BLUE, ORANGE, GRAY]
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    for k, (m, c) in enumerate(zip(metrics, colors)):
        vals = [res[n][m] for n in names]
        bars = ax.bar(x + (k - 1) * w, vals, w, color=c, label=m.capitalize() if m != "f1" else "F1")
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(names)
    ax.set_ylim(0, 1.05); ax.set_ylabel("Score (test split)")
    ax.set_title("Precision, recall and F1 on the test period", loc="left", fontweight="bold")
    ax.legend(frameon=False, ncol=3, loc="upper right")
    style(ax)
    fig.tight_layout(); fig.savefig(OUT / "evaluation_comparison_chart.png", dpi=110); plt.close(fig)


def plot_bands(bands):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 4))
    a1.bar(bands.index, bands["n"], color=GRAY)
    a1.set_yscale("log"); a1.set_ylabel("Transactions (log scale)"); a1.set_title("Volume by risk band", loc="left", fontweight="bold")
    for i, v in enumerate(bands["n"]):
        if v:
            a1.text(i, v * 1.1, f"{int(v):,}", ha="center", fontsize=9)
    a2.bar(bands.index, bands["rate"] * 100, color=ORANGE)
    a2.set_ylabel("Fraud rate (%)"); a2.set_ylim(0, 100); a2.set_title("Fraud rate by risk band", loc="left", fontweight="bold")
    for i, (r, n) in enumerate(zip(bands["rate"], bands["n"])):
        a2.text(i, r * 100 + 2, f"{r:.0%}" if n else "no rows", ha="center", fontsize=9)
    style(a1); style(a2)
    fig.suptitle("Test split", x=0.01, ha="left", fontsize=9, color="#555")
    fig.tight_layout(); fig.savefig(OUT / "risk_band_fraud_distribution.png", dpi=110); plt.close(fig)


def write_report(t, res, bands, medium):
    n, nf = len(t), int(t["fraud_label"].sum())
    rows = "\n".join(
        f"| {k} | {m['flagged']:,} | {m['flag_rate']:.2%} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | {m['fpr']:.4f} | {m['pr_auc']:.3f} |"
        for k, m in res.items())
    cms = "\n\n".join(
        f"**{k}**\n\n| | Predicted legit | Predicted fraud |\n|---|---|---|\n| Actual legit | {m['tn']:,} | {m['fp']:,} |\n| Actual fraud | {m['fn']:,} | {m['tp']:,} |"
        for k, m in res.items())
    brow = "\n".join(
        f"| {b} | {int(r.n):,} | {r.n / n:.2%} | {int(r.fraud):,} | {('%.2f%%' % (r.rate * 100)) if r.n else 'n/a (no rows)'} |"
        for b, r in bands.iterrows())
    best = lambda m: max(res, key=lambda k: res[k][m])
    lowest_fpr = min(res, key=lambda k: res[k]["fpr"])
    rs = res[SCORE_NAME]
    maxscore = int(t["risk_score"].max())

    REPORT.write_text(f"""# Model Evaluation Report

## Section 1: FACTUAL RESULTS

All numbers are from the out-of-sample **test split** only: {n:,} transactions, {nf:,} fraud ({nf / n:.2%}), the latest 30% of transactions by time. Nothing is tuned on this split except through earlier manual choices (see caveats).

### Comparison of the three decision mechanisms
| Strategy | Flagged | Flag rate | Precision | Recall | F1 | False-positive rate | PR-AUC |
|---|---|---|---|---|---|---|---|
{rows}

PR-AUC: for Isolation Forest it uses the continuous anomaly score and for the risk score it uses the 0-100 score. For the baseline rules it uses the binary flag (one operating point), so it is not directly comparable with the other two.
A no-skill model would have PR-AUC about {nf / n:.3f}.

### Confusion matrices
{cms}

### Risk bands on the test split
| Band | Transactions | Share | Fraud | Fraud rate |
|---|---|---|---|---|
{brow}

The highest score observed on the test split is {maxscore}. The Critical band (75-100) has {int(bands.loc['Critical', 'n'])} rows on the test split.

### Additional view (not one of the three requested strategies)
If the risk-score cut-off were lowered from {FLAG_CUTOFF} to {LOWER_CUTOFF} (Medium and above): flagged {medium['flagged']:,} ({medium['flag_rate']:.2%}), precision {medium['precision']:.3f}, recall {medium['recall']:.3f}, F1 {medium['f1']:.3f}, FPR {medium['fpr']:.4f}. This cut-off was chosen after seeing the band table, so treat it as illustrative, not as a tuned result. The risk-score weights were also recalibrated by hand after the first evaluation (see `reports/risk_scoring_methodology.md`), so the test split is no longer a clean, untouched estimate for the risk score.

Charts: `outputs/evaluation_comparison_chart.png`, `outputs/risk_band_fraud_distribution.png`.

## Section 2: ANALYTICAL INTERPRETATION

- **Best on each metric:** precision - {best('precision')}; recall - {best('recall')}; F1 - {best('f1')}; lowest false-positive rate - {lowest_fpr}; PR-AUC - {best('pr_auc')} (with the caveat above about the rules).
- **Risk score at the >= {FLAG_CUTOFF} cut-off:** it flags only {rs['flagged']:,} test transactions ({rs['flag_rate']:.2%}), with precision {rs['precision']:.2f} but recall {rs['recall']:.2f}. It is very selective: most of what it flags is fraud, but it misses most fraud. With the hand-picked weights, one or two signals rarely reach {FLAG_CUTOFF} points, so the cut-off demands several independent signals at once.
- **Lowering the cut-off trades precision for recall.** At >= {LOWER_CUTOFF} the score reaches recall {medium['recall']:.2f} with precision {medium['precision']:.2f}. Where to set the cut-off is a business decision about review capacity and the cost of a missed fraud versus a false alarm.
- **Baseline rules** are transparent and need no training, but each rule is a rigid threshold; they only catch patterns someone thought to write down.
- **Isolation Forest** needs no labels and can flag unusual combinations, but its flags are hard to explain on their own and its threshold is set by an assumed contamination rate.
- **Composite score for investigation triage:** its main advantage is ranking and explanation. Each transaction has a score, a band and a list of reasons (`risk_reasons`), so analysts can work from the top down and see why something was flagged. This is a design benefit and does not by itself prove better detection.
- **Imbalance:** with about {nf / n:.1%} fraud, a small false-positive rate still produces a large absolute number of false alarms, and accuracy would be misleading ({1 - nf / n:.1%} for "never fraud").

## Section 3: SYNTHETIC DATA CAVEATS

- All data is synthetic, generated with a fixed seed (`seed=42`) so it is reproducible.
- Fraud patterns (large amounts, rapid bursts, high-risk merchant at night, location mismatch on an unfamiliar device) were **intentionally injected** by the generator. The detectors look for those same patterns, so these results mainly show that injected patterns are detectable.
- These numbers are **not evidence of real-world performance**. Real fraud is subtler, labels are noisier, and behaviour drifts over time.
- The risk-score weights and thresholds and the rule thresholds are manual, heuristic choices, not statistically optimal. The Isolation Forest `contamination` was set from the training fraud rate, which uses label information a real deployment would only have as an estimate.
- One time-based split, no cross-validation and no confidence intervals; differences of a few points between strategies may not be meaningful.
- Investigation outcomes and analyst workflow, if shown later in the dashboard, are simulated.
""", encoding="utf-8")


if __name__ == "__main__":
    main()
