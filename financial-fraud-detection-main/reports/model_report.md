# Model Evaluation Report

## Section 1: FACTUAL RESULTS

All numbers are from the out-of-sample **test split** only: 22,478 transactions, 493 fraud (2.19%), the latest 30% of transactions by time. Nothing is tuned on this split except through earlier manual choices (see caveats).

### Comparison of the three decision mechanisms
| Strategy | Flagged | Flag rate | Precision | Recall | F1 | False-positive rate | PR-AUC |
|---|---|---|---|---|---|---|---|
| Baseline rules | 454 | 2.02% | 0.665 | 0.613 | 0.638 | 0.0069 | 0.416 |
| Isolation Forest | 431 | 1.92% | 0.657 | 0.574 | 0.613 | 0.0067 | 0.606 |
| Risk score (>= 50) | 32 | 0.14% | 0.719 | 0.047 | 0.088 | 0.0004 | 0.460 |

PR-AUC: for Isolation Forest it uses the continuous anomaly score and for the risk score it uses the 0-100 score. For the baseline rules it uses the binary flag (one operating point), so it is not directly comparable with the other two.
A no-skill model would have PR-AUC about 0.022.

### Confusion matrices
**Baseline rules**

| | Predicted legit | Predicted fraud |
|---|---|---|
| Actual legit | 21,833 | 152 |
| Actual fraud | 191 | 302 |

**Isolation Forest**

| | Predicted legit | Predicted fraud |
|---|---|---|
| Actual legit | 21,837 | 148 |
| Actual fraud | 210 | 283 |

**Risk score (>= 50)**

| | Predicted legit | Predicted fraud |
|---|---|---|
| Actual legit | 21,976 | 9 |
| Actual fraud | 470 | 23 |

### Risk bands on the test split
| Band | Transactions | Share | Fraud | Fraud rate |
|---|---|---|---|---|
| Low | 21,855 | 97.23% | 168 | 0.77% |
| Medium | 591 | 2.63% | 302 | 51.10% |
| High | 32 | 0.14% | 23 | 71.88% |
| Critical | 0 | 0.00% | 0 | n/a (no rows) |

The highest score observed on the test split is 65. The Critical band (75-100) has 0 rows on the test split.

### Additional view (not one of the three requested strategies)
If the risk-score cut-off were lowered from 50 to 25 (Medium and above): flagged 623 (2.77%), precision 0.522, recall 0.659, F1 0.582, FPR 0.0136. This cut-off was chosen after seeing the band table, so treat it as illustrative, not as a tuned result. The risk-score weights were also recalibrated by hand after the first evaluation (see `reports/risk_scoring_methodology.md`), so the test split is no longer a clean, untouched estimate for the risk score.

Charts: `outputs/evaluation_comparison_chart.png`, `outputs/risk_band_fraud_distribution.png`.

## Section 2: ANALYTICAL INTERPRETATION

- **Best on each metric:** precision - Risk score (>= 50); recall - Baseline rules; F1 - Baseline rules; lowest false-positive rate - Risk score (>= 50); PR-AUC - Isolation Forest (with the caveat above about the rules).
- **Risk score at the >= 50 cut-off:** it flags only 32 test transactions (0.14%), with precision 0.72 but recall 0.05. It is very selective: most of what it flags is fraud, but it misses most fraud. With the hand-picked weights, one or two signals rarely reach 50 points, so the cut-off demands several independent signals at once.
- **Lowering the cut-off trades precision for recall.** At >= 25 the score reaches recall 0.66 with precision 0.52. Where to set the cut-off is a business decision about review capacity and the cost of a missed fraud versus a false alarm.
- **Baseline rules** are transparent and need no training, but each rule is a rigid threshold; they only catch patterns someone thought to write down.
- **Isolation Forest** needs no labels and can flag unusual combinations, but its flags are hard to explain on their own and its threshold is set by an assumed contamination rate.
- **Composite score for investigation triage:** its main advantage is ranking and explanation. Each transaction has a score, a band and a list of reasons (`risk_reasons`), so analysts can work from the top down and see why something was flagged. This is a design benefit and does not by itself prove better detection.
- **Imbalance:** with about 2.2% fraud, a small false-positive rate still produces a large absolute number of false alarms, and accuracy would be misleading (97.8% for "never fraud").

## Section 3: SYNTHETIC DATA CAVEATS

- All data is synthetic, generated with a fixed seed (`seed=42`) so it is reproducible.
- Fraud patterns (large amounts, rapid bursts, high-risk merchant at night, location mismatch on an unfamiliar device) were **intentionally injected** by the generator. The detectors look for those same patterns, so these results mainly show that injected patterns are detectable.
- These numbers are **not evidence of real-world performance**. Real fraud is subtler, labels are noisier, and behaviour drifts over time.
- The risk-score weights and thresholds and the rule thresholds are manual, heuristic choices, not statistically optimal. The Isolation Forest `contamination` was set from the training fraud rate, which uses label information a real deployment would only have as an estimate.
- One time-based split, no cross-validation and no confidence intervals; differences of a few points between strategies may not be meaningful.
- Investigation outcomes and analyst workflow, if shown later in the dashboard, are simulated.
