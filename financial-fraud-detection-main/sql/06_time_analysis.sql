-- 06_time_analysis.sql  (MySQL 8.4)
-- Time-based analysis. All data is synthetic, fraud_label is the injected synthetic label.

-- Q1: Fraud volume and fraud percentage by hour of day (00 to 23)
SELECT HOUR(`timestamp`)                                  AS hour_of_day,
       COUNT(*)                                           AS tx_count,
       SUM(fraud_label)                                   AS fraud_tx,
       ROUND(100 * SUM(fraud_label) / COUNT(*), 2)        AS fraud_pct
FROM transactions
GROUP BY HOUR(`timestamp`)
ORDER BY hour_of_day;

-- Q2: Daily trend with a rolling 7-day average (window function).
--     Every calendar day has transactions, so 6 preceding rows = the previous 6 days.
--     The first 6 days use a shorter window.
WITH daily AS (
    SELECT DATE(t.`timestamp`)     AS tx_date,
           COUNT(*)                AS tx_count,
           SUM(t.fraud_label)      AS daily_fraud_count,
           SUM(p.risk_score_flag)  AS daily_flagged_count
    FROM transactions t
    JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
    GROUP BY DATE(t.`timestamp`)
)
SELECT tx_date, tx_count, daily_fraud_count,
       ROUND(AVG(daily_fraud_count) OVER (ORDER BY tx_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2)   AS fraud_7d_avg,
       daily_flagged_count,
       ROUND(AVG(daily_flagged_count) OVER (ORDER BY tx_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS flagged_7d_avg
FROM daily
ORDER BY tx_date;

-- Q3: Day-of-week distribution, fraud vs legitimate
SELECT DAYNAME(`timestamp`)                                          AS day_name,
       COUNT(*)                                                      AS tx_count,
       SUM(fraud_label)                                              AS fraud_tx,
       SUM(1 - fraud_label)                                          AS legit_tx,
       ROUND(100 * SUM(fraud_label) / COUNT(*), 2)                   AS fraud_rate_pct,
       ROUND(100 * SUM(fraud_label) / SUM(SUM(fraud_label)) OVER (), 2)         AS pct_of_all_fraud,
       ROUND(100 * SUM(1 - fraud_label) / SUM(SUM(1 - fraud_label)) OVER (), 2) AS pct_of_all_legit
FROM transactions
GROUP BY DAYOFWEEK(`timestamp`), DAYNAME(`timestamp`)
ORDER BY DAYOFWEEK(`timestamp`);
