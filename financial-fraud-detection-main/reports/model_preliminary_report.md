# Preliminary Model Report

*Synthetic data. Fraud patterns were deliberately injected, so these results are not evidence of real-world performance.*

## FACTUAL RESULTS

### Time-based split (no random mixing)
| Set | Rows | From | To | Fraud rows | Fraud rate |
|---|---|---|---|---|---|
| Train | 52,447 | 2025-01-01 00:16:10 | 2025-05-07 11:15:17 | 1,155 | 2.20% |
| Test | 22,478 | 2025-05-07 11:19:16 | 2025-06-30 23:27:29 | 493 | 2.19% |

The split is the earliest 70% of transactions (by time) for training and the latest 30% for testing. All metrics below are on the test set only.

### Models
- **Baseline rules** flag a transaction if any of: `amount` > 1,572.55 (the 99th percentile of training amounts, computed without labels); night hours (02:00-04:59) AND high-risk merchant; `customer_tx_count_1h` > 2. The 1-hour threshold was chosen by hand, not tuned.
- **Isolation Forest** (200 trees, `random_state=42`) was fitted on the training rows using these features: amount, log_amount, hour_of_day, is_night_hours, customer_tx_count_1h, customer_tx_count_24h, customer_avg_amount_hist, amount_to_avg_ratio, is_location_mismatch, is_high_risk_merchant, device_is_unknown. It is unsupervised (no labels used in fitting). Its `contamination` was set to the training fraud rate (2.20%), which is a label-informed setting a real deployment would have to estimate.
- `transaction_status` and all label-derived values are excluded from the features.

### Test-set metrics
| Model | Flagged | Precision | Recall | F1 | False-positive rate | PR-AUC |
|---|---|---|---|---|---|---|
| Baseline rules | 454 | 0.665 | 0.613 | 0.638 | 0.0069 | 0.416 |
| Isolation Forest | 431 | 0.657 | 0.574 | 0.613 | 0.0067 | 0.606 |

For the rules, PR-AUC is computed from the binary flag (a single operating point). For Isolation Forest it uses the continuous anomaly score.
Fraud rate in the test set is 2.19%; a model with no skill would have PR-AUC about 0.022.

### Confusion matrices (test set)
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

Plot: `outputs/model_pr_curve.png`. Predictions for all rows (with a `split` column): `data/processed/model_predictions.csv`. Scores on `train` rows are in-sample and should not be used for evaluation.

## INTERPRETATION
- Because only about 2.2% of transactions are fraud, even a small false-positive rate produces many false alarms: the rules flagged 152 legitimate transactions (0.69% of legitimate) and Isolation Forest flagged 148 (0.67%). Precision falls quickly when the FPR is not tiny.
- Rules: precision 0.67 / recall 0.61. Isolation Forest: precision 0.66 / recall 0.57. Compare the two on both numbers, not on either one alone; F1 (0.64 vs 0.61) summarises the trade-off.
- Accuracy is not reported because predicting "not fraud" for everything would already score about 97.8%.
- Lowering the Isolation Forest threshold would raise recall at the cost of precision; the PR curve shows that trade-off. The threshold here is fixed by `contamination`, not optimised.
- These results mostly reflect how easily the injected patterns are detected. Real fraud is subtler, labels are noisier and patterns drift over time.

## Limitations
- Single time split, no cross-validation or confidence intervals.
- Rule thresholds and `contamination` are manual choices, not statistically optimal.
- Features such as "new device for this customer" are not included (outside the Phase 4 spec).
