-- 01_create_schema.sql  (MySQL 8.4)
-- Schema for the synthetic Financial Fraud project. All data is synthetic.
--
-- Safe to re-run: every statement uses IF NOT EXISTS and nothing is dropped.
-- Run against the database named in .env (fraud_detection) via src/db_setup.py.
--
-- Load order (parents first): customers, merchants, transactions,
-- transaction_features, fraud_predictions.

-- Customers: one row per customer
CREATE TABLE IF NOT EXISTS customers (
    customer_id      VARCHAR(10)      NOT NULL,
    age              TINYINT UNSIGNED NOT NULL,
    account_age_days INT UNSIGNED     NOT NULL,
    country          CHAR(2)          NOT NULL,
    income_band      VARCHAR(20)      NOT NULL,
    PRIMARY KEY (customer_id),
    CONSTRAINT chk_customers_age CHECK (age BETWEEN 18 AND 120)
) ENGINE=InnoDB;

-- Merchants: one row per merchant
CREATE TABLE IF NOT EXISTS merchants (
    merchant_id         VARCHAR(10) NOT NULL,
    merchant_category   VARCHAR(40) NOT NULL,
    country             CHAR(2)     NOT NULL,
    merchant_risk_level VARCHAR(10) NOT NULL,
    PRIMARY KEY (merchant_id),
    KEY idx_merchants_category (merchant_category),
    KEY idx_merchants_risk_level (merchant_risk_level),
    CONSTRAINT chk_merchants_risk_level CHECK (merchant_risk_level IN ('Low', 'Medium', 'High'))
) ENGINE=InnoDB;

-- Transactions: cleaned transactions (one row per transaction_id)
-- amount is a USD-equivalent value, currency is the billing currency.
-- location and device_id may contain the text 'UNKNOWN' (missing in the source).
CREATE TABLE IF NOT EXISTS transactions (
    transaction_id     VARCHAR(12)   NOT NULL,
    `timestamp`        DATETIME      NOT NULL,
    customer_id        VARCHAR(10)   NOT NULL,
    merchant_id        VARCHAR(10)   NOT NULL,
    amount             DECIMAL(12,2) NOT NULL,
    currency           CHAR(3)       NOT NULL,
    payment_method     VARCHAR(20)   NOT NULL,
    transaction_type   VARCHAR(20)   NOT NULL,
    channel            VARCHAR(20)   NOT NULL,
    location           VARCHAR(10)   NOT NULL,
    device_id          VARCHAR(20)   NOT NULL,
    transaction_status VARCHAR(12)   NOT NULL,
    fraud_label        TINYINT(1)    NOT NULL,
    PRIMARY KEY (transaction_id),
    KEY idx_tx_customer (customer_id),
    KEY idx_tx_merchant (merchant_id),
    KEY idx_tx_timestamp (`timestamp`),
    KEY idx_tx_fraud_label (fraud_label),
    KEY idx_tx_customer_time (customer_id, `timestamp`),
    CONSTRAINT fk_tx_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    CONSTRAINT fk_tx_merchant FOREIGN KEY (merchant_id) REFERENCES merchants (merchant_id),
    CONSTRAINT chk_tx_amount CHECK (amount > 0),
    CONSTRAINT chk_tx_fraud_label CHECK (fraud_label IN (0, 1))
) ENGINE=InnoDB;

-- Transaction features: leakage-safe model inputs (see reports/feature_dictionary.md)
CREATE TABLE IF NOT EXISTS transaction_features (
    transaction_id           VARCHAR(12)       NOT NULL,
    log_amount               DOUBLE            NOT NULL,
    hour_of_day              TINYINT UNSIGNED  NOT NULL,
    is_night_hours           TINYINT(1)        NOT NULL,
    customer_tx_count_1h     SMALLINT UNSIGNED NOT NULL,
    customer_tx_count_24h    SMALLINT UNSIGNED NOT NULL,
    customer_avg_amount_hist DOUBLE            NOT NULL,
    amount_to_avg_ratio      DOUBLE            NOT NULL,
    is_location_mismatch     TINYINT(1)        NOT NULL,
    is_high_risk_merchant    TINYINT(1)        NOT NULL,
    device_is_unknown        TINYINT(1)        NOT NULL,
    PRIMARY KEY (transaction_id),
    KEY idx_features_hour (hour_of_day),
    CONSTRAINT fk_features_tx FOREIGN KEY (transaction_id)
        REFERENCES transactions (transaction_id) ON DELETE CASCADE,
    CONSTRAINT chk_features_hour CHECK (hour_of_day BETWEEN 0 AND 23)
) ENGINE=InnoDB;

-- Fraud predictions: rules, Isolation Forest and risk score output
-- split = 'train' rows are in-sample for the Isolation Forest, evaluate on 'test' only.
-- The score weights and band cut-offs are manual heuristics (see reports/risk_scoring_methodology.md).
CREATE TABLE IF NOT EXISTS fraud_predictions (
    transaction_id   VARCHAR(12)      NOT NULL,
    split            VARCHAR(5)       NOT NULL,
    rules_flag       TINYINT(1)       NOT NULL,
    if_anomaly_score DOUBLE           NOT NULL,
    if_anomaly_flag  TINYINT(1)       NOT NULL,
    risk_score       TINYINT UNSIGNED NOT NULL,
    risk_band        VARCHAR(8)       NOT NULL,
    risk_score_flag  TINYINT(1)       NOT NULL,
    risk_reasons     VARCHAR(255)     NULL,
    PRIMARY KEY (transaction_id),
    KEY idx_pred_risk_band (risk_band),
    KEY idx_pred_risk_score (risk_score),
    KEY idx_pred_split (split),
    CONSTRAINT fk_pred_tx FOREIGN KEY (transaction_id)
        REFERENCES transactions (transaction_id) ON DELETE CASCADE,
    CONSTRAINT chk_pred_split CHECK (split IN ('train', 'test')),
    CONSTRAINT chk_pred_score CHECK (risk_score BETWEEN 0 AND 100),
    CONSTRAINT chk_pred_band CHECK (risk_band IN ('Low', 'Medium', 'High', 'Critical'))
) ENGINE=InnoDB;
