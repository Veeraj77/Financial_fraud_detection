-- 04_merchant_analysis.sql  (MySQL 8.4)
-- Merchant-level analysis. All data is synthetic, fraud rate = injected synthetic fraud_label.
-- "flagged" = risk band High or Critical. "elevated" = Medium, High or Critical (risk_score >= 25).

-- Q1: Top 15 merchants by transaction volume (amount), with fraud rate
SELECT t.merchant_id, m.merchant_category, m.merchant_risk_level,
       COUNT(*)                                   AS tx_count,
       ROUND(SUM(t.amount), 2)                    AS total_volume,
       SUM(t.fraud_label)                         AS fraud_tx,
       ROUND(100 * SUM(t.fraud_label) / COUNT(*), 2) AS fraud_rate_pct
FROM transactions t
JOIN merchants m ON m.merchant_id = t.merchant_id
GROUP BY t.merchant_id, m.merchant_category, m.merchant_risk_level
ORDER BY total_volume DESC
LIMIT 15;

-- Q2: Risk distribution by merchant category
SELECT m.merchant_category,
       COUNT(*)                                          AS tx_count,
       ROUND(SUM(t.amount), 2)                           AS total_volume,
       SUM(t.fraud_label)                                AS fraud_tx,
       ROUND(100 * SUM(t.fraud_label) / COUNT(*), 2)     AS fraud_rate_pct,
       SUM(p.risk_score_flag)                            AS flagged_tx,
       ROUND(100 * SUM(p.risk_score >= 25) / COUNT(*), 2) AS elevated_pct,
       ROUND(AVG(p.risk_score), 2)                       AS avg_risk_score
FROM transactions t
JOIN merchants m ON m.merchant_id = t.merchant_id
JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
GROUP BY m.merchant_category
ORDER BY fraud_rate_pct DESC;

-- Q3: Risk distribution by merchant_risk_level
SELECT m.merchant_risk_level,
       COUNT(DISTINCT m.merchant_id)                     AS merchants,
       COUNT(*)                                          AS tx_count,
       ROUND(SUM(t.amount), 2)                           AS total_volume,
       SUM(t.fraud_label)                                AS fraud_tx,
       ROUND(100 * SUM(t.fraud_label) / COUNT(*), 2)     AS fraud_rate_pct,
       SUM(p.risk_score_flag)                            AS flagged_tx,
       ROUND(100 * SUM(p.risk_score >= 25) / COUNT(*), 2) AS elevated_pct
FROM transactions t
JOIN merchants m ON m.merchant_id = t.merchant_id
JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
GROUP BY m.merchant_risk_level
ORDER BY FIELD(m.merchant_risk_level, 'Low', 'Medium', 'High');

-- Q4: Merchants with a disproportionate share of elevated-risk transactions.
--     Merchants with at least 50 transactions (HAVING), whose elevated share is at least
--     twice the overall elevated share. Elevated (not just High/Critical) is used because
--     only about 0.15 percent of transactions reach High/Critical, too few per merchant.
WITH merchant_stats AS (
    SELECT t.merchant_id,
           COUNT(*)                         AS tx_count,
           SUM(p.risk_score >= 25)          AS elevated_tx,
           SUM(p.risk_score_flag)           AS flagged_tx,
           SUM(t.fraud_label)               AS fraud_tx,
           ROUND(SUM(t.amount), 2)          AS total_volume
    FROM transactions t
    JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
    GROUP BY t.merchant_id
    HAVING COUNT(*) >= 50
),
overall AS (
    SELECT SUM(risk_score >= 25) / COUNT(*) AS overall_elevated_rate
    FROM fraud_predictions
)
SELECT ms.merchant_id, m.merchant_category, m.merchant_risk_level,
       ms.tx_count, ms.elevated_tx, ms.flagged_tx, ms.fraud_tx,
       ROUND(100 * ms.elevated_tx / ms.tx_count, 2)                       AS elevated_pct,
       ROUND(100 * o.overall_elevated_rate, 2)                            AS overall_elevated_pct,
       ROUND((ms.elevated_tx / ms.tx_count) / o.overall_elevated_rate, 2) AS lift
FROM merchant_stats ms
CROSS JOIN overall o
JOIN merchants m ON m.merchant_id = ms.merchant_id
WHERE (ms.elevated_tx / ms.tx_count) >= 2 * o.overall_elevated_rate
ORDER BY lift DESC, ms.tx_count DESC
LIMIT 15;
