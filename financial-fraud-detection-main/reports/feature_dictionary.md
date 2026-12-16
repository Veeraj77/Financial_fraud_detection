# Feature Dictionary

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
