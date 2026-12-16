-- 02_data_quality.sql  (MySQL 8.4)
-- Data-quality checks on the loaded tables. Every check should return issue_rows = 0 / PASS.
-- All data is synthetic. Run with: .venv\Scripts\python src\run_sql_analytics.py
-- Convention: each query starts with a "-- Q<n>: title" comment and ends with a semicolon.

-- Q1: Referential integrity (orphans and coverage)
SELECT 'transactions without a customer' AS check_name, COUNT(*) AS issue_rows,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM transactions t
LEFT JOIN customers c ON c.customer_id = t.customer_id
WHERE c.customer_id IS NULL
UNION ALL
SELECT 'transactions without a merchant', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM transactions t
LEFT JOIN merchants m ON m.merchant_id = t.merchant_id
WHERE m.merchant_id IS NULL
UNION ALL
SELECT 'features without a transaction', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM transaction_features f
LEFT JOIN transactions t ON t.transaction_id = f.transaction_id
WHERE t.transaction_id IS NULL
UNION ALL
SELECT 'predictions without a transaction', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fraud_predictions p
LEFT JOIN transactions t ON t.transaction_id = p.transaction_id
WHERE t.transaction_id IS NULL
UNION ALL
SELECT 'transactions missing features', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM transactions t
LEFT JOIN transaction_features f ON f.transaction_id = t.transaction_id
WHERE f.transaction_id IS NULL
UNION ALL
SELECT 'transactions missing predictions', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM transactions t
LEFT JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
WHERE p.transaction_id IS NULL;

-- Q2: Value boundaries
SELECT 'amount <= 0' AS check_name, COUNT(*) AS issue_rows,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM transactions WHERE amount <= 0
UNION ALL
SELECT 'risk_score outside 0-100', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fraud_predictions WHERE risk_score NOT BETWEEN 0 AND 100
UNION ALL
SELECT 'fraud_label not 0 or 1', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM transactions WHERE fraud_label NOT IN (0, 1)
UNION ALL
SELECT 'hour_of_day outside 0-23', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM transaction_features WHERE hour_of_day NOT BETWEEN 0 AND 23
UNION ALL
SELECT 'risk_band does not match risk_score', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fraud_predictions
WHERE risk_band <> CASE WHEN risk_score >= 75 THEN 'Critical'
                        WHEN risk_score >= 50 THEN 'High'
                        WHEN risk_score >= 25 THEN 'Medium'
                        ELSE 'Low' END
UNION ALL
SELECT 'hour_of_day differs from transaction timestamp', COUNT(*),
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM transactions t
JOIN transaction_features f ON f.transaction_id = t.transaction_id
WHERE f.hour_of_day <> HOUR(t.`timestamp`);

-- Q3: Primary key uniqueness and row counts (row_count should equal distinct_keys)
SELECT 'customers' AS table_name, COUNT(*) AS row_count, COUNT(DISTINCT customer_id) AS distinct_keys,
       CASE WHEN COUNT(*) = COUNT(DISTINCT customer_id) THEN 'PASS' ELSE 'FAIL' END AS status
FROM customers
UNION ALL
SELECT 'merchants', COUNT(*), COUNT(DISTINCT merchant_id),
       CASE WHEN COUNT(*) = COUNT(DISTINCT merchant_id) THEN 'PASS' ELSE 'FAIL' END
FROM merchants
UNION ALL
SELECT 'transactions', COUNT(*), COUNT(DISTINCT transaction_id),
       CASE WHEN COUNT(*) = COUNT(DISTINCT transaction_id) THEN 'PASS' ELSE 'FAIL' END
FROM transactions
UNION ALL
SELECT 'transaction_features', COUNT(*), COUNT(DISTINCT transaction_id),
       CASE WHEN COUNT(*) = COUNT(DISTINCT transaction_id) THEN 'PASS' ELSE 'FAIL' END
FROM transaction_features
UNION ALL
SELECT 'fraud_predictions', COUNT(*), COUNT(DISTINCT transaction_id),
       CASE WHEN COUNT(*) = COUNT(DISTINCT transaction_id) THEN 'PASS' ELSE 'FAIL' END
FROM fraud_predictions;
