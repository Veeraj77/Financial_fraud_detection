# Cleaning Report

*Data is synthetic. The data-quality problems cleaned here were deliberately injected by `src/generate_data.py`.*

## Row counts
| Metric | Rows |
|---|---|
| Transactions before cleaning | 75,150 |
| Rows removed | 225 |
| Rows corrected (kept) | see corrections table |
| Transactions after cleaning | 74,925 |

Check: 75,150 - 225 = 74,925 (matches rows after: True).
Customers: 1,500 -> 1,500. Merchants: 300 -> 300.

## Rows removed, by reason
Each row is counted once, under the first rule it failed (rules applied in this order). Removed rows are kept in `data/processed/rejected_transactions.csv` with a `reject_reason` column.

| Reason | Rows removed | Of which fraud_label=1 |
|---|---|---|
| duplicate transaction_id | 150 | 5 |
| invalid timestamp | 0 | 0 |
| invalid amount (<= 0 or non-numeric) | 50 | 1 |
| orphan customer_id | 25 | 1 |
| orphan merchant_id | 0 | 0 |

Decisions:
- **Duplicates:** the same `transaction_id` appearing again; the first occurrence is kept. Exact full-row duplicates found: 150.
- **Invalid amounts:** 25 negative and 25 zero amounts. Refunds are a separate `transaction_type`, so a negative purchase amount is treated as an error, not a refund. Rows are removed rather than guessed.
- **Orphan customers:** the customer does not exist in the customer table, so the row cannot be linked and is removed.
- **Fraud rows removed:** where the last column above is non-zero, fraud labels were lost with the bad rows. This slightly changes the fraud rate.

## Rows corrected (kept)
| Correction | Rows |
|---|---|
| Missing `device_id` set to `UNKNOWN` (flag `device_missing`=1) | 100 |
| Missing `location` set to `UNKNOWN` (flag `location_missing`=1) | 100 |
| Standardized `channel` (trim/casing) | 4,439 |
| Standardized `payment_method` (trim/casing) | 4,500 |

Missing values were flagged rather than dropped because the other fields on those rows are valid, and a missing device or location can itself be informative.

## Referential integrity after cleaning
- Every `customer_id` in transactions exists in customers: **True**
- Every `merchant_id` in transactions exists in merchants: **True**
- Duplicate `transaction_id` remaining: **0**
- Amounts <= 0 remaining: **0**
- Missing values remaining (all columns): **0**
- Fraud rate after cleaning: **2.20%**

## Data types after cleaning (transactions)
| Column | Type |
|---|---|
| transaction_id | str |
| timestamp | datetime64[us] |
| customer_id | str |
| merchant_id | str |
| amount | float64 |
| currency | string |
| payment_method | str |
| transaction_type | str |
| channel | str |
| location | string |
| device_id | str |
| transaction_status | str |
| fraud_label | int64 |
| device_missing | int64 |
| location_missing | int64 |

(`timestamp` is saved to CSV as `YYYY-MM-DD HH:MM:SS` and parsed as datetime when loaded.)
