-- 07_powerbi_views.sql  (MySQL 8.4)
-- Views that feed the Power BI dashboard. All data is synthetic.
-- Safe to re-run: CREATE OR REPLACE VIEW only replaces these views, no table data is touched.
-- "flagged" = risk band High or Critical (risk_score_flag = 1). "elevated" = Medium or above (risk_score >= 25).
-- "loss exposure" = total amount of transactions whose synthetic fraud_label = 1.
-- Apply with: .venv\Scripts\python src\run_sql_analytics.py --views

-- Q1: vw_executive_kpis - one row of headline numbers (also used to cross-check Power BI in Phase 13)
CREATE OR REPLACE VIEW vw_executive_kpis AS
SELECT COUNT(*)                                                              AS total_transactions,
       ROUND(SUM(t.amount), 2)                                               AS total_amount,
       SUM(t.fraud_label)                                                    AS fraud_transactions,
       ROUND(100 * SUM(t.fraud_label) / COUNT(*), 4)                         AS fraud_rate_pct,
       ROUND(SUM(CASE WHEN t.fraud_label = 1 THEN t.amount ELSE 0 END), 2)   AS loss_exposure_amount,
       SUM(p.risk_score_flag)                                                AS high_critical_transactions,
       ROUND(SUM(CASE WHEN p.risk_score_flag = 1 THEN t.amount ELSE 0 END), 2) AS high_critical_amount,
       ROUND(100 * SUM(CASE WHEN p.risk_score_flag = 1 THEN t.amount ELSE 0 END)
                 / SUM(t.amount), 4)                                         AS high_critical_pct_of_amount,
       MIN(t.`timestamp`)                                                    AS first_transaction,
       MAX(t.`timestamp`)                                                    AS last_transaction
FROM transactions t
JOIN fraud_predictions p ON p.transaction_id = t.transaction_id;

-- Q2: vw_customer_risk - one row per customer
CREATE OR REPLACE VIEW vw_customer_risk AS
SELECT c.customer_id, c.age, c.account_age_days, c.country AS customer_country, c.income_band,
       COUNT(t.transaction_id)                          AS tx_count,
       COALESCE(ROUND(SUM(t.amount), 2), 0)             AS total_spend,
       COALESCE(ROUND(AVG(t.amount), 2), 0)             AS avg_amount,
       COALESCE(SUM(t.fraud_label), 0)                  AS fraud_tx_count,
       COALESCE(SUM(p.risk_score_flag), 0)              AS flagged_tx_count,
       COALESCE(SUM(p.risk_score >= 25), 0)             AS elevated_tx_count,
       COALESCE(MAX(p.risk_score), 0)                   AS max_risk_score,
       COALESCE(ROUND(AVG(p.risk_score), 2), 0)         AS avg_risk_score,
       COALESCE(ROUND(100 * SUM(p.risk_score >= 25) / COUNT(t.transaction_id), 2), 0) AS elevated_pct
FROM customers c
LEFT JOIN transactions t ON t.customer_id = c.customer_id
LEFT JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
GROUP BY c.customer_id, c.age, c.account_age_days, c.country, c.income_band;

-- Q3: vw_merchant_risk - one row per merchant
CREATE OR REPLACE VIEW vw_merchant_risk AS
SELECT m.merchant_id, m.merchant_category, m.country AS merchant_country, m.merchant_risk_level,
       COUNT(t.transaction_id)                          AS tx_count,
       COALESCE(ROUND(SUM(t.amount), 2), 0)             AS total_volume,
       COALESCE(SUM(t.fraud_label), 0)                  AS fraud_tx_count,
       COALESCE(ROUND(100 * SUM(t.fraud_label) / COUNT(t.transaction_id), 2), 0) AS fraud_rate_pct,
       COALESCE(SUM(p.risk_score_flag), 0)              AS flagged_tx_count,
       COALESCE(SUM(p.risk_score >= 25), 0)             AS elevated_tx_count,
       COALESCE(ROUND(100 * SUM(p.risk_score >= 25) / COUNT(t.transaction_id), 2), 0) AS elevated_pct,
       COALESCE(MAX(p.risk_score), 0)                   AS max_risk_score,
       COALESCE(ROUND(AVG(p.risk_score), 2), 0)         AS avg_risk_score
FROM merchants m
LEFT JOIN transactions t ON t.merchant_id = m.merchant_id
LEFT JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
GROUP BY m.merchant_id, m.merchant_category, m.country, m.merchant_risk_level;

-- Q4: vw_transaction_investigation - one row per transaction, fully denormalised for slicers and drill-down.
--     risk_band_order sorts bands Low to Critical. transaction_status is shown for context only (not a model feature).
CREATE OR REPLACE VIEW vw_transaction_investigation AS
SELECT t.transaction_id,
       t.`timestamp`                           AS transaction_timestamp,
       DATE(t.`timestamp`)                     AS transaction_date,
       HOUR(t.`timestamp`)                     AS transaction_hour,
       DAYNAME(t.`timestamp`)                  AS day_of_week,
       t.customer_id, c.country AS customer_country, c.income_band, c.age AS customer_age,
       t.merchant_id, m.merchant_category, m.country AS merchant_country, m.merchant_risk_level,
       t.amount, t.currency, t.payment_method, t.transaction_type, t.channel,
       t.location AS transaction_location, t.device_id, t.transaction_status,
       t.fraud_label,
       p.split, p.rules_flag, p.if_anomaly_score, p.if_anomaly_flag,
       p.risk_score, p.risk_band,
       CASE p.risk_band WHEN 'Low' THEN 1 WHEN 'Medium' THEN 2 WHEN 'High' THEN 3 ELSE 4 END AS risk_band_order,
       p.risk_score_flag, p.risk_reasons,
       f.customer_tx_count_1h, f.customer_tx_count_24h, f.amount_to_avg_ratio,
       f.is_night_hours, f.is_location_mismatch, f.is_high_risk_merchant, f.device_is_unknown
FROM transactions t
JOIN customers c ON c.customer_id = t.customer_id
JOIN merchants m ON m.merchant_id = t.merchant_id
JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
JOIN transaction_features f ON f.transaction_id = t.transaction_id;
