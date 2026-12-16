# Risk Scoring Methodology

*Synthetic data. Fraud patterns were deliberately injected, so the results below are not evidence of real-world performance.*

## IMPORTANT: weights and thresholds are heuristic
The point values, thresholds and band cut-offs below were **selected by hand** from the EDA findings and general fraud-domain logic. They were **not statistically trained, tuned or shown to be optimal**. Different weights would give different results. The one data-derived number is the high-amount threshold, which is the 99th percentile of *training* amounts (1,572.55); no labels are used for it.

## Score definition
`risk_score = min(sum of points, 100)`. Points are added for each signal that is present:

| Signal | Column | Points | Condition |
|---|---|---|---|
| high amount | `pts_high_amount` | 20 | amount above the 99th percentile of TRAIN amounts |
| amount vs customer average | `pts_amount_deviation` | 15 | amount_to_avg_ratio > 3.0 |
| velocity spike | `pts_velocity` | 20 | customer_tx_count_1h >= 3 |
| high-risk merchant | `pts_high_risk_merchant` | 10 | is_high_risk_merchant == 1 |
| location mismatch | `pts_location_mismatch` | 15 | is_location_mismatch == 1 |
| night hours | `pts_night` | 10 | is_night_hours == 1 (02:00-04:59) |
| unknown device | `pts_unknown_device` | 15 | device_is_unknown == 1 (device_id missing in source) |
| model anomaly | `pts_anomaly_model` | 10 | Isolation Forest flag (if_flag) == 1 |

The eight signals can sum to 115, so the cap at 100 can apply. Each transaction's per-signal points are saved as `pts_*` columns and a readable `risk_reasons` column in `data/processed/scored_transactions.csv`.

## Risk bands
| Band | Score range |
|---|---|
| Low | 0-24 |
| Medium | 25-49 |
| High | 50-74 |
| Critical | 75-100 |

`risk_score_flag` = 1 when the band is High or Critical (score >= 50), otherwise 0.

## FACTUAL RESULTS: distribution and fraud capture by band
Train rows are in-sample for the Isolation Forest signal; the test split is out-of-sample.

### Train split (52,447 rows)
| Band | Transactions | Share of transactions | Fraud | Fraud rate in band | Share of all fraud captured |
|---|---|---|---|---|---|
| Low | 50,892 | 97.04% | 394 | 0.77% | 34.11% |
| Medium | 1,477 | 2.82% | 711 | 48.14% | 61.56% |
| High | 77 | 0.15% | 49 | 63.64% | 4.24% |
| Critical | 1 | 0.00% | 1 | 100.00% | 0.09% |

### Test split (22,478 rows)
| Band | Transactions | Share of transactions | Fraud | Fraud rate in band | Share of all fraud captured |
|---|---|---|---|---|---|
| Low | 21,855 | 97.23% | 168 | 0.77% | 34.08% |
| Medium | 591 | 2.63% | 302 | 51.10% | 61.26% |
| High | 32 | 0.14% | 23 | 71.88% | 4.67% |
| Critical | 0 | 0.00% | 0 | 0.00% | 0.00% |

## Notes
- Fraud rate in a band = fraud transactions / all transactions in that band. "Share of all fraud captured" = fraud in that band / all fraud in the split.
- **Calibration history:** a first version (7 signals, bands cut at 30/60/85) reached a maximum score of 70, left Critical empty and flagged only 12 test rows at >= 60. It was recalibrated by hand (added the unknown-device signal, lowered band cut-offs to 25/50/75) after seeing those results, so this version has been adjusted with knowledge of the data. It is still not statistically optimised, and the test-split tables here are no longer a clean untouched estimate.
- `device_is_unknown` is a data-quality flag (device_id missing in the source), not a "device not seen before for this customer" flag. In this synthetic data missing devices were injected at random (about 0.1% of rows), so this signal is expected to add little.
- The `if_flag` signal comes from an Isolation Forest fitted on the training split only.
