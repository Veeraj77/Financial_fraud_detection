-- 03_customer_analysis.sql  (MySQL 8.4)
-- Customer-level analysis. All data is synthetic, fraud_label is the injected synthetic label.
-- "flagged" = risk band High or Critical (risk_score_flag = 1).
-- "elevated" = risk band Medium, High or Critical (risk_score >= 25).

-- Q1: Top 10 customers by total spend (with their flagged and fraud counts)
WITH customer_stats AS (
    SELECT t.customer_id,
           COUNT(*)                   AS tx_count,
           ROUND(SUM(t.amount), 2)    AS total_spend,
           SUM(p.risk_score_flag)     AS flagged_tx,
           SUM(t.fraud_label)         AS fraud_tx
    FROM transactions t
    JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
    GROUP BY t.customer_id
)
SELECT cs.customer_id, c.country, c.income_band, cs.tx_count, cs.total_spend, cs.flagged_tx, cs.fraud_tx
FROM customer_stats cs
JOIN customers c ON c.customer_id = cs.customer_id
ORDER BY cs.total_spend DESC
LIMIT 10;

-- Q2: Top 10 customers by flagged transactions (ties broken by elevated count, then spend)
WITH customer_stats AS (
    SELECT t.customer_id,
           COUNT(*)                   AS tx_count,
           ROUND(SUM(t.amount), 2)    AS total_spend,
           SUM(p.risk_score_flag)     AS flagged_tx,
           SUM(p.risk_score >= 25)    AS elevated_tx,
           SUM(t.fraud_label)         AS fraud_tx
    FROM transactions t
    JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
    GROUP BY t.customer_id
)
SELECT customer_id, tx_count, total_spend, flagged_tx, elevated_tx, fraud_tx
FROM customer_stats
ORDER BY flagged_tx DESC, elevated_tx DESC, total_spend DESC
LIMIT 10;

-- Q3: Time between a customer's transactions (LAG). Customers with at least 20 gaps,
--     ranked by how many gaps are under 5 minutes.
WITH gaps AS (
    SELECT customer_id,
           TIMESTAMPDIFF(SECOND,
               LAG(`timestamp`) OVER (PARTITION BY customer_id ORDER BY `timestamp`, transaction_id),
               `timestamp`) AS gap_seconds
    FROM transactions
)
SELECT customer_id,
       COUNT(gap_seconds)                  AS gap_count,
       ROUND(AVG(gap_seconds) / 3600, 1)   AS avg_gap_hours,
       MIN(gap_seconds)                    AS min_gap_seconds,
       SUM(gap_seconds < 300)              AS gaps_under_5min
FROM gaps
GROUP BY customer_id
HAVING COUNT(gap_seconds) >= 20
ORDER BY gaps_under_5min DESC, min_gap_seconds ASC
LIMIT 10;

-- Q4: Customers ranked by risk concentration (share of their transactions that are elevated).
--     DENSE_RANK gives tied customers the same rank. Customers with at least 20 transactions.
WITH customer_risk AS (
    SELECT t.customer_id,
           COUNT(*)                                       AS tx_count,
           SUM(p.risk_score_flag)                         AS flagged_tx,
           ROUND(AVG(p.risk_score), 2)                    AS avg_risk_score,
           ROUND(100 * SUM(p.risk_score >= 25) / COUNT(*), 2) AS elevated_pct
    FROM transactions t
    JOIN fraud_predictions p ON p.transaction_id = t.transaction_id
    GROUP BY t.customer_id
    HAVING COUNT(*) >= 20
),
ranked AS (
    SELECT customer_risk.*,
           DENSE_RANK() OVER (ORDER BY elevated_pct DESC) AS risk_rank
    FROM customer_risk
)
SELECT risk_rank, customer_id, tx_count, flagged_tx, avg_risk_score, elevated_pct
FROM ranked
WHERE risk_rank <= 10
ORDER BY risk_rank, customer_id
LIMIT 15;
