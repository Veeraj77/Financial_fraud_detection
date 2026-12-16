-- 05_fraud_risk_analysis.sql  (MySQL 8.4)
-- Risk-band analysis. All data is synthetic. Risk weights and bands are manual heuristics.
-- Note: the 'train' rows are in-sample for the Isolation Forest signal. Use split = 'test' for evaluation.

-- Q1: Transactions, dollar volume and empirical fraud rate by risk band
SELECT p.risk_band,
       COUNT(*)                                                    AS tx_count,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)            AS pct_of_tx,
       ROUND(SUM(t.amount), 2)                                     AS total_amount,
       ROUND(100 * SUM(t.amount) / SUM(SUM(t.amount)) OVER (), 2)  AS pct_of_amount,
       SUM(t.fraud_label)                                          AS fraud_tx,
       ROUND(100 * SUM(t.fraud_label) / COUNT(*), 2)               AS fraud_rate_pct,
       ROUND(100 * SUM(t.fraud_label) / SUM(SUM(t.fraud_label)) OVER (), 2) AS pct_of_all_fraud
FROM transactions t
JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
GROUP BY p.risk_band
ORDER BY FIELD(p.risk_band, 'Low', 'Medium', 'High', 'Critical');

-- Q2: Top 15 highest-value transactions in the High or Critical bands
SELECT t.transaction_id, t.`timestamp`, t.customer_id, t.merchant_id, m.merchant_category,
       t.amount, p.risk_score, p.risk_band, t.fraud_label, p.risk_reasons
FROM transactions t
JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
JOIN merchants m ON m.merchant_id = t.merchant_id
WHERE p.risk_band IN ('High', 'Critical')
ORDER BY t.amount DESC
LIMIT 15;

-- Q3: Share of total transaction dollar volume in the High or Critical bands
SELECT ROUND(SUM(t.amount), 2)                                                        AS total_amount,
       ROUND(SUM(CASE WHEN p.risk_score_flag = 1 THEN t.amount ELSE 0 END), 2)        AS high_critical_amount,
       ROUND(100 * SUM(CASE WHEN p.risk_score_flag = 1 THEN t.amount ELSE 0 END)
                 / SUM(t.amount), 2)                                                  AS high_critical_pct_of_amount,
       ROUND(100 * SUM(p.risk_score_flag) / COUNT(*), 2)                              AS high_critical_pct_of_tx
FROM transactions t
JOIN fraud_predictions p ON p.transaction_id = t.transaction_id;
