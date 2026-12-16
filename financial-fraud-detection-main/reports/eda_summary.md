# EDA Summary

*Synthetic data. Fraud patterns were deliberately injected by `src/generate_data.py`, so the patterns below describe the generator, not real-world fraud.*

Source: `data/processed/clean_transactions.csv` (74,925 transactions, 1,648 fraud, overall fraud rate 2.20%).
Charts are in `outputs/` (not committed to Git): `eda_fraud_by_channel.png`, `eda_amount_distribution.png`, `eda_fraud_by_hour.png`, `eda_top_risk_categories.png`.

## Key findings (factual, from this data)
- **Volume:** 74,925 transactions from 1,500 customers at 300 merchants, 2025-01-01 to 2025-06-30.
- **Amounts:** median 63.41 (legitimate) vs 257.88 (fraud); mean 149.22 vs 847.42.
- **Peak fraud hours:** hour 03:00 has the highest fraud rate; top three: 03:00 (24.7%), 02:00 (23.2%), 04:00 (22.1%). Overall fraud rate is 2.20%.
- **Riskiest channel:** Online (4.07%); lowest: In-Store (0.56%).
- **Riskiest merchant category:** Entertainment (3.63%); lowest: Grocery (1.73%). Category was not an injected pattern; its differences come from which merchants (including high-risk ones) the injected fraud happened to hit, so treat them with caution.
- **Payment method:** fraud rate ranges only from 1.87% to 2.32%, so it is a weak signal here.

### Fraud rate by channel
| channel | n | fraud | rate |
|---|---|---|---|
| Online | 29,460 | 1,198 | 4.07% |
| Mobile App | 14,340 | 275 | 1.92% |
| ATM | 2,928 | 17 | 0.58% |
| In-Store | 28,197 | 158 | 0.56% |

### Fraud rate by merchant category
| merchant_category | n | fraud | rate |
|---|---|---|---|
| Entertainment | 6,455 | 234 | 3.63% |
| Healthcare | 4,648 | 127 | 2.73% |
| Restaurants | 11,403 | 257 | 2.25% |
| Jewelry & Luxury | 4,391 | 96 | 2.19% |
| Fuel | 5,053 | 107 | 2.12% |
| Online Retail | 14,527 | 301 | 2.07% |
| Utilities | 6,835 | 137 | 2.00% |
| Travel | 5,640 | 113 | 2.00% |
| Electronics | 4,802 | 83 | 1.73% |
| Grocery | 11,171 | 193 | 1.73% |

### Fraud rate by merchant risk level
| merchant_risk_level | n | fraud | rate |
|---|---|---|---|
| High | 5,688 | 487 | 8.56% |
| Low | 53,545 | 909 | 1.70% |
| Medium | 15,692 | 252 | 1.61% |

## Fraud vs legitimate: share of transactions with each trait
|  | Legitimate | Fraud |
|---|---|---|
| night | 1.9% | 26.0% |
| geo_mismatch | 2.5% | 27.9% |
| new_device | 1.9% | 50.9% |
| high_risk_merchant | 7.1% | 29.6% |
| online | 57.8% | 89.4% |
| not_approved | 6.0% | 29.6% |

- `night` = hour 02:00-04:59; `geo_mismatch` = transaction location differs from customer home country; `new_device` = device_id not one of the customer's own two devices; `not_approved` = status Declined or Reversed.
- Share with another transaction by the same customer in the previous 5 minutes: legitimate 0.2% vs fraud 20.6%.

## Interpretation (judgement, not measured fact)
- The strong differences above come from the patterns injected into the generator. Real fraud would be messier, so these gaps are likely larger than any real data would show.
- Night-time activity, unfamiliar devices, location mismatch and rapid repeats separate fraud from legitimate traffic most clearly here.

## Feature opportunities for Phase 4
Features must only use information available at the time of the transaction.
- `unusual_hour_flag` (night 02:00-04:59) and hour-of-day.
- `location_change_flag` (location vs customer home country) and `new_device_flag` (device not seen before for this customer, computed only from earlier transactions).
- `rapid_transaction_flag`, `transactions_last_1h`, `transactions_last_24h` (past transactions only).
- `log_amount`, `customer_avg_amount`, `customer_amount_deviation` (past transactions only), `high_amount_flag`.
- Channel encoding (Online/Mobile App vs In-Store/ATM) and `merchant_risk_level`.
- `device_missing` / `location_missing` flags from cleaning.
- **Leakage warning:** do NOT use `transaction_status` (Declined 11.0% fraud) as a model feature; it may be decided after the fraud outcome. Fraud-rate-based features (e.g. merchant fraud rate) may only use labels from earlier time periods.
