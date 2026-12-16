# Power BI Build Guide

Dashboard for the **Financial Fraud & Transaction Anomaly Detection** project.

> **All data is synthetic.** Fraud patterns were injected, the risk weights and bands are manual heuristics, and the model results are not evidence of real-world performance. Put a short note saying so on every dashboard page.
>
> **Status of this guide:** written from the MySQL views and verified numbers. It has **not** been tested inside Power BI Desktop (which cannot be run from the project tooling). Phase 13 validates the dashboard numbers against SQL.

## 1. Before you start
- Power BI Desktop (Windows).
- MySQL container running: `docker ps --filter "name=fraud-mysql"` should show `Up` and `0.0.0.0:3307->3306/tcp`.
- Views applied: `.venv\Scripts\python src\run_sql_analytics.py --views` (creates the four `vw_` views from `sql/07_powerbi_views.sql`).
- Power BI's MySQL connector needs **MySQL Connector/NET** (Oracle, 8.x) installed. Power BI will tell you if it is missing.

## 2. Connect to MySQL
1. **Home > Get data > MySQL database**.
2. **Server:** `127.0.0.1:3307`
   **Database:** `fraud_detection`
   **Data connectivity mode:** Import.
3. **Credentials > Database** tab: user `root`, password = the `DB_PASSWORD` value in your local `.env` file. Type it only into this Power BI dialog. Never paste it into chat, a report or Git.
4. Tick these four views and click **Transform Data** (not Load):
   `vw_transaction_investigation`, `vw_customer_risk`, `vw_merchant_risk`, `vw_executive_kpis`.

**Use port 3307, not 3306.** Native MySQL on this machine uses 3306 and does not contain this data.

Possible connection problems (common causes, not yet observed here):
- *Encryption / SSL error:* in the connection dialog, try with encryption off for this local container.
- *Authentication method error:* MySQL 8.4 uses `caching_sha2_password`; update Connector/NET to a recent 8.x release.
- *Timeout:* the container may still be starting; wait a minute and retry.

## 3. Prepare the data (Power Query)
Rename the tables so the DAX below works as written:

| Source view | Rename to |
|---|---|
| `vw_transaction_investigation` | `Investigation` |
| `vw_customer_risk` | `Customers` |
| `vw_merchant_risk` | `Merchants` |
| `vw_executive_kpis` | `KPI_Check` |

Check data types, then **Close and Apply**:
- `transaction_timestamp`: Date/Time. `transaction_date`: Date.
- `amount`: Fixed decimal number (or Decimal number).
- Whole numbers for the counts, flags, `risk_score`, `risk_band_order`.

## 4. Model
In **Model view**:
- `Investigation[customer_id]` to `Customers[customer_id]`: many-to-one, single direction.
- `Investigation[merchant_id]` to `Merchants[merchant_id]`: many-to-one, single direction.
- `KPI_Check` stays unrelated (it is only for validation).
- Sort `Investigation[risk_band]` by `Investigation[risk_band_order]` (Column tools > Sort by column). This gives Low, Medium, High, Critical order.
- Mark `Investigation[transaction_date]` for date use (Table tools > Mark as date table is optional; the column works as a plain Date field for slicers).

**Important:** the aggregate columns inside `Customers` and `Merchants` (`tx_count`, `total_spend`, `flagged_tx_count`, ...) are **all-time totals computed in SQL** and do **not** react to slicers. For visuals that must respond to the date, risk band, channel and other slicers, use the **DAX measures below** (they aggregate `Investigation`) together with the attribute columns from `Customers` or `Merchants` (`customer_id`, `income_band`, `merchant_category`, ...).

## 5. DAX measures
Create these in a measures table or on `Investigation` (Modeling > New measure).

```DAX
Total Transactions = COUNTROWS ( Investigation )

Total Amount = SUM ( Investigation[amount] )

Fraud Transactions =
CALCULATE ( COUNTROWS ( Investigation ), Investigation[fraud_label] = 1 )

Fraud Rate % = DIVIDE ( [Fraud Transactions], [Total Transactions] )

Total Loss Exposure =
CALCULATE ( SUM ( Investigation[amount] ), Investigation[fraud_label] = 1 )

High Critical Transactions =
CALCULATE ( COUNTROWS ( Investigation ), Investigation[risk_score_flag] = 1 )

High Critical Amount =
CALCULATE ( SUM ( Investigation[amount] ), Investigation[risk_score_flag] = 1 )

High Critical % of Amount = DIVIDE ( [High Critical Amount], [Total Amount] )

Elevated Risk Transactions =
CALCULATE ( COUNTROWS ( Investigation ), Investigation[risk_score] >= 25 )

Elevated Risk Rate % = DIVIDE ( [Elevated Risk Transactions], [Total Transactions] )

Avg Risk Score = AVERAGE ( Investigation[risk_score] )

Max Risk Score = MAX ( Investigation[risk_score] )
```

Formats: `Fraud Rate %`, `High Critical % of Amount` and `Elevated Risk Rate %` as percentage with 2 decimals; amounts as currency with 2 decimals (the amounts are USD-equivalent); counts as whole numbers with thousands separators.

"Total Loss Exposure" here means the total amount of transactions whose **synthetic** fraud label is 1. It is not a real loss figure.

## 6. Pages
Use a consistent layout: title and KPI row on top, slicers in one row under the title (or a left panel), charts below. One colour for neutral volume, one accent colour for fraud/risk, the same on every page. Add a text box on each page: *"Synthetic data, injected fraud patterns, heuristic risk score."*

### Page 1 - Executive Overview
**KPI cards (6):** `Total Transactions`, `Total Amount`, `Fraud Transactions`, `Fraud Rate %`, `High Critical Transactions`, `High Critical Amount`.

| Visual | Fields |
|---|---|
| Line chart: transactions over time | Axis `transaction_date` (use the date, not the hierarchy), values `Total Transactions` |
| Line chart: fraud / risk trend | Axis `transaction_date`, values `Fraud Transactions` and `High Critical Transactions` (both are counts, so one axis is fine). Consider weekly granularity for readability |
| Column chart: risk band distribution | Axis `risk_band` (sorted by `risk_band_order`), values `Total Transactions` |
| Bar chart: fraud by channel | Axis `channel`, values `Fraud Rate %` |
| Bar chart: fraud by merchant category | Axis `merchant_category`, values `Fraud Rate %` |

**Slicers:** date (`transaction_date`, between), `risk_band`, `merchant_category`, `payment_method`, `channel`, country (`customer_country`).
Sync these slicers across all four pages (View > Sync slicers).

### Page 2 - Customer Risk
| Visual | Fields |
|---|---|
| Table: top-risk customers | `Customers[customer_id]`, `Customers[income_band]`, `Total Transactions`, `Total Amount`, `Elevated Risk Transactions`, `High Critical Transactions`, `Max Risk Score`, `Avg Risk Score`. Visual-level Top N filter: top 15 by `Elevated Risk Transactions` |
| Bar chart: customer transaction value | Axis `Customers[customer_id]` (Top 10 by `Total Amount`), values `Total Amount` |
| Scatter: volume vs risk | Details `Customers[customer_id]`, X `Total Transactions`, Y `Avg Risk Score`, size `Total Amount` |
| Cards | `Elevated Risk Transactions`, `High Critical Transactions` |

"Suspicious transactions" on this page means **Elevated** (risk score of 25 or more, bands Medium to Critical), because only about 0.15% of transactions reach High/Critical. Say so in a tooltip or text box.
**Slicers:** the same synced slicers, plus `Customers[income_band]`.

### Page 3 - Merchant Risk
| Visual | Fields |
|---|---|
| Table: high-risk merchants | `Merchants[merchant_id]`, `Merchants[merchant_category]`, `Merchants[merchant_risk_level]`, `Total Transactions`, `Total Amount`, `Fraud Rate %`, `Elevated Risk Rate %`. Top N 15 by `Elevated Risk Rate %`, with a visual filter `Total Transactions >= 50` so tiny merchants do not dominate |
| Bar chart: merchant volume | Axis `merchant_id` (Top 10 by `Total Amount`), values `Total Amount` |
| Bar chart: category risk | Axis `merchant_category`, values `Fraud Rate %` and `Elevated Risk Rate %` |
| Column chart: merchant risk level | Axis `merchant_risk_level`, values `Fraud Rate %` |

**Slicers:** the same synced slicers, plus `Merchants[merchant_risk_level]`.

### Page 4 - Transaction Investigation
| Visual | Fields |
|---|---|
| Table (main) | `transaction_id`, `transaction_timestamp`, `customer_id`, `merchant_id`, `amount`, `risk_score`, `risk_band`, `if_anomaly_flag` (anomaly flag), `risk_reasons` (important risk indicators) |
| Optional extra columns | `merchant_category`, `channel`, `payment_method`, `transaction_location`, `customer_tx_count_1h`, `amount_to_avg_ratio` |

- Sort by `risk_score` descending by default.
- Conditional formatting on `risk_band` or `risk_score` (light to dark of one hue; avoid red/green only).
- **Slicers:** date, `risk_band`, `merchant_category`, `payment_method`, `channel`, country (`customer_country`). Optional: `transaction_location` (where the transaction took place).
- `fraud_label` and `transaction_status` are available for context. Note that the fraud label is the synthetic label, and `transaction_status` was deliberately not used by the model.
- "Investigation" outcomes (assigned analyst, resolution) are **not in the data**. If you add a mock workflow later, label it as simulated.

## 7. Expected numbers (from SQL, for Phase 13 validation)
With **no slicers applied**, the dashboard should show exactly:

| Measure | Expected |
|---|---|
| Total Transactions | 74,925 |
| Total Amount | 12,330,877.18 |
| Fraud Transactions | 1,648 |
| Fraud Rate % | 2.20% (1,648 / 74,925) |
| Total Loss Exposure | 1,396,547.19 |
| High Critical Transactions | 110 |
| High Critical Amount | 232,289.72 |
| High Critical % of Amount | 1.88% |
| Rows in `Customers` / `Merchants` | 1,500 / 300 |

Risk band counts: Low 72,747, Medium 2,068, High 109, Critical 1.
Source: `SELECT * FROM vw_executive_kpis` and `sql/05_fraud_risk_analysis.sql`. The `KPI_Check` table in the model shows the same values.

## 8. Publishing and sharing
Do not publish this dashboard anywhere that implies the data is real. Keep the synthetic-data notice visible. Save the `.pbix` file in `dashboard/` only if you are comfortable committing it (it will contain a cached copy of the data but not your password).
