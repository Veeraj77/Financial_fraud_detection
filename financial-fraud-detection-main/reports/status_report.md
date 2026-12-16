# Project Status Report

**Project:** Financial Fraud & Transaction Anomaly Detection Dashboard
**Date:** 2026-10-07
**Current phase:** All 16 phases plus the final wrap-up are complete. The 4-page Power BI report is built (`dashboard/dash-files/DashBoard.pbix`) and verified with screenshots (`dashboard/screenshot/`); all 6 cross-stack KPI cards validate exactly across Pandas, MySQL tables, and views. 17 pytest tests pass; cross-stack validation passes (6/6); `requirements-lock.txt` locked with 54 packages; Docker MySQL 8.4 container healthy.

## Environment
| Item | Result |
|---|---|
| OS | Windows 11 |
| Python | 3.13.7, in `.venv` |
| Project path | `D:\Project\Data Analyst\financial-fraud-detection` |
| Key packages | pandas 3.0.6, numpy 2.5.3, scikit-learn 1.9.1, matplotlib 3.11.2, seaborn 0.13.2, SQLAlchemy 2.1.3, PyMySQL 1.2.3, python-dotenv 1.2.4, pytest 9.1.1, ipykernel 7.4.0 |

## Phase 0: Setup (complete)
- [x] Folder skeleton, `.venv`, `.gitignore`, `.env.example`, `requirements.txt`, `src/__init__.py`, `README.md`
- [x] Packages installed; import check printed `ALL_IMPORTS_SUCCESSFUL`
- [x] Local `.env` created (placeholder password, listed in `.gitignore`)

## Phase 1: Synthetic data (complete)
- Script: `src/generate_data.py` (`seed=42`); checks: `src/verify_raw_data.py`.
- Clean data before dirt injection: 75,000 transactions, 1,500 customers, 300 merchants, 2.20% fraud, no missing values, duplicates or orphans.
- Injected fraud patterns (synthetic, intentional, 25% of fraud each): amount above the 99th percentile; bursts of 4-8 rapid transactions; high-risk merchant at 02:00-04:59; location differs from home country on an unfamiliar device.
- Controlled dirt added afterwards by `inject_dirt()`: 150 duplicate rows, 100 missing `device_id`, 100 missing `location`, 25 negative and 25 zero amounts, about 6% messy `channel` and `payment_method` text, 25 orphan customer IDs.
- Raw files in `data/raw/`: transactions now have 75,150 rows.

## Phase 2: Cleaning (complete)
- Script: `src/clean_data.py`. Report: `reports/cleaning_report.md`.
- 75,150 rows before, 225 removed, 74,925 after.

| Removed for | Rows |
|---|---|
| Duplicate `transaction_id` | 150 |
| Invalid amount (<= 0) | 50 |
| Orphan `customer_id` | 25 |

| Corrected (kept) | Rows |
|---|---|
| Missing `device_id` set to `UNKNOWN` (flag `device_missing`) | 100 |
| Missing `location` set to `UNKNOWN` (flag `location_missing`) | 100 |
| `channel` casing/whitespace | 4,439 |
| `payment_method` casing/whitespace | 4,500 |

- After cleaning: 0 duplicates, 0 amounts <= 0, 0 missing values, all references valid, fraud rate 2.20%.
- Removed rows are kept in `data/processed/rejected_transactions.csv` with a reason.
- Outputs in `data/processed/`: `clean_transactions.csv`, `clean_customers.csv`, `clean_merchants.csv`, `rejected_transactions.csv`.
- A bug was found and fixed during this phase: the `location` fill was being overwritten, leaving 100 missing values. The final report shows 0.

## Phase 3: EDA (complete)
- Script: `src/eda.py`. Report: `reports/eda_summary.md`.
- Charts in `outputs/` (ignored by Git): `eda_fraud_by_channel.png`, `eda_amount_distribution.png`, `eda_fraud_by_hour.png`, `eda_top_risk_categories.png`.
- Peak fraud hour 03:00 (24.7%); overall fraud rate 2.20%.
- Channel fraud rate: Online 4.07%, Mobile App 1.92%, ATM 0.58%, In-Store 0.56%.
- Category fraud rate ranges from 1.73% (Electronics, Grocery) to 3.63% (Entertainment). Category was not an injected pattern, so treat it with caution.
- Fraud vs legitimate traits: night 26.0% vs 1.9%; location mismatch 28.0% vs 2.6%; unfamiliar device 50.9% vs 1.9%; high-risk merchant 29.6% vs 7.1%; another transaction within 5 minutes 20.6% vs 0.2%.
- These gaps come from the injected patterns; real fraud would be messier.

## Phase 4: Feature engineering (complete)
- Script: `src/features.py`. Report: `reports/feature_dictionary.md`. Output: `data/processed/featured_transactions.csv` (74,925 rows, 16 columns, 0 missing values).
- 11 features: `amount`, `log_amount`, `hour_of_day`, `is_night_hours`, `customer_tx_count_1h`, `customer_tx_count_24h`, `customer_avg_amount_hist`, `amount_to_avg_ratio`, `is_location_mismatch`, `is_high_risk_merchant`, `device_is_unknown`.
- Leakage safeguards: rolling counts and the expanding mean use earlier rows only (current row excluded); `transaction_status` and `fraud_label` are not used as features; no full-dataset aggregates.
- A customer's first transaction has no history, so its own amount is used as the "average" (ratio about 1).

## Phase 5: Preliminary model (complete)
- Script: `src/fraud_model.py`. Report: `reports/model_preliminary_report.md`.
- Outputs: `data/processed/model_predictions.csv` (all rows, with a `split` column; train rows are in-sample), `outputs/model_pr_curve.png`, `outputs/isolation_forest.joblib`.
- Time-based split, no random mixing: train is the earliest 70% (52,447 rows, 2025-01-01 to 2025-05-07, 2.20% fraud); test is the latest 30% (22,478 rows, 2025-05-07 to 2025-06-30, 2.19% fraud).

| Test-set model | Flagged | Precision | Recall | F1 | FPR | PR-AUC |
|---|---|---|---|---|---|---|
| Baseline rules | 454 | 0.665 | 0.613 | 0.638 | 0.0069 | 0.416* |
| Isolation Forest | 431 | 0.657 | 0.574 | 0.613 | 0.0067 | 0.606 |

*Rules' PR-AUC comes from a single yes/no flag, so it is not comparable to the score-based Isolation Forest value.

- Confusion matrices (test, true negatives / false positives / false negatives / true positives): rules 21,833 / 152 / 191 / 302; Isolation Forest 21,837 / 148 / 210 / 283.
- The rules slightly beat Isolation Forest on precision, recall and F1; Isolation Forest is better only on PR-AUC. Both miss about 40% of fraud.
- Rule thresholds (1-hour count above 2, 99th-percentile training amount) and Isolation Forest `contamination` (set to the training fraud rate, which is label-informed) are manual choices, not optimised.
- Results come from synthetic data with injected patterns and are not evidence of real-world performance.

## Phase 6: Risk scoring (complete, recalibrated once)
- Script: `src/risk_scoring.py`. Report: `reports/risk_scoring_methodology.md`. Output: `data/processed/scored_transactions.csv` (74,925 rows, 32 columns; the intended source for MySQL loading).
- Additive 0-100 score, capped at 100, from 8 signals: high amount 20, velocity spike 20, amount deviation 15, location mismatch 15, unknown device 15, high-risk merchant 10, night hours 10, Isolation Forest flag 10. High-amount threshold is the training 99th percentile (1,572.55).
- Bands: Low 0-24, Medium 25-49, High 50-74, Critical 75-100. `risk_score_flag` = 1 for High/Critical. Per-signal `pts_*` columns and a readable `risk_reasons` column are saved.
- Weights, thresholds and band cut-offs are **heuristic, chosen by hand**, not trained or optimal.
- **Calibration history:** version 1 (7 signals, bands 30/60/85) had a maximum score of 70, an empty Critical band and only 12 test rows flagged. Version 2 (current) was adjusted by hand after seeing those results, so the test split is no longer a clean untouched estimate for the risk score. This is disclosed in the reports.
- `device_is_unknown` is the missing-device flag from cleaning, not "device not seen before for this customer". It fires on about 0.1% of rows (injected at random), so it adds little.

| Band (test split) | Rows | Fraud | Fraud rate |
|---|---|---|---|
| Low | 21,855 | 168 | 0.77% |
| Medium | 591 | 302 | 51.1% |
| High | 32 | 23 | 71.9% |
| Critical | 0 | 0 | n/a |

The highest test score is 65, so Critical is still empty on the test split (one training row reaches Critical).

## Phase 7: Evaluation (complete, refreshed after recalibration)
- Script: `src/evaluate.py`. Report: `reports/model_report.md` (factual results, interpretation and synthetic-data caveats in separate sections).
- Charts in `outputs/`: `evaluation_comparison_chart.png`, `risk_band_fraud_distribution.png`.
- Test split only: 22,478 rows, 493 fraud (2.19%).

| Strategy | Flagged | Precision | Recall | F1 | FPR | PR-AUC |
|---|---|---|---|---|---|---|
| Baseline rules | 454 | 0.665 | 0.613 | 0.638 | 0.0069 | 0.416* |
| Isolation Forest | 431 | 0.657 | 0.574 | 0.613 | 0.0067 | 0.606 |
| Risk score (>= 50) | 32 | 0.719 | 0.047 | 0.088 | 0.0004 | 0.460 |

*Rules' PR-AUC comes from a single yes/no flag, so it is not comparable to the other two.

- Confusion matrices (true negatives / false positives / false negatives / true positives): rules 21,833 / 152 / 191 / 302; Isolation Forest 21,837 / 148 / 210 / 283; risk score 21,976 / 9 / 470 / 23.
- The recalibration helped little: risk-score recall rose from 0.018 to 0.047. Illustrative post-hoc view: a >= 25 cut-off gives precision 0.522, recall 0.659, F1 0.582.
- Results are on synthetic data with injected patterns and are not evidence of real-world performance.

## Phase 8: Docker MySQL (complete)
- Docker CLI 29.8.1; Docker Desktop engine responding.
- Container `fraud-mysql` (image `mysql:8.4`) is running, host port **3307** mapped to container port 3306. Persistent named volume `fraud_mysql_data` mounted at `/var/lib/mysql`.
- Verified with PyMySQL on `127.0.0.1:3307`: `SELECT VERSION()` returns **8.4.11**; database `fraud_detection` exists.
- `.env` has `DB_PORT=3307`. `.env.example` also uses 3307 with a comment explaining why. The password was read from `.env` into the process environment only and was never printed.
- Check script: `src/db_setup.py` (waits for MySQL, prints version, checks the database; `--schema` also creates the schema).
- **Issue (resolved):** native MySQL (`mysqld`, PID 8432) was already using port 3306. Phase 8 was halted, then resolved by choosing host port 3307. Native MySQL was not stopped or changed.
- **Issue (resolved):** the first container-creation command was blocked by the shell tool because of a cleanup line, before anything ran. Nothing had been created; the command was re-run without that line.

## Phase 9: MySQL schema (complete)
- File: `sql/01_create_schema.sql`, executed by `src/db_setup.py --schema`. It uses `CREATE TABLE IF NOT EXISTS` and drops nothing, so it is safe to re-run.
- Verified in MySQL: all 5 tables exist, each with a primary key on its ID column.

| Table | Columns | Primary key | Foreign keys |
|---|---|---|---|
| `customers` | 5 | `customer_id` | n/a |
| `merchants` | 4 | `merchant_id` | n/a |
| `transactions` | 13 | `transaction_id` | `customer_id` to `customers`, `merchant_id` to `merchants` |
| `transaction_features` | 11 | `transaction_id` | `transaction_id` to `transactions` (cascade delete) |
| `fraud_predictions` | 9 | `transaction_id` | `transaction_id` to `transactions` (cascade delete) |

- Indexes: `transactions` on `customer_id`, `merchant_id`, `timestamp`, `fraud_label` and (`customer_id`, `timestamp`); `fraud_predictions` on `risk_band`, `risk_score`, `split`; `merchants` on category and risk level; `transaction_features` on hour.
- CHECK constraints (enforced by MySQL 8.4): `amount > 0`, `fraud_label` in (0, 1), `risk_score` 0-100, valid `risk_band`, `split` and `merchant_risk_level` values.
- The tables were empty after this phase; they were loaded in Phase 10.
- The cleaning flags `device_missing` and `location_missing` have no columns (not in the spec); the same information is in `device_id` and `location` as the text `UNKNOWN`.

## Phase 10: Load data into MySQL (complete)
- Files: `src/db.py` (`get_db_engine()` via SQLAlchemy + PyMySQL, `get_db_connection()` via PyMySQL; credentials from `.env`, password never printed) and `src/load_to_mysql.py`.
- Load order follows the foreign keys: customers, merchants, transactions, transaction_features, fraud_predictions. Everything runs in one database transaction, so a failure leaves the database unchanged.
- Safety: the loader refuses to run if any target table already has rows, and never deletes data. To reload, clear the tables manually first.
- Verification (CSV vs MySQL, all match):

| Check | CSV | MySQL |
|---|---|---|
| customers | 1,500 | 1,500 |
| merchants | 300 | 300 |
| transactions | 74,925 | 74,925 |
| transaction_features | 74,925 | 74,925 |
| fraud_predictions | 74,925 | 74,925 |
| transactions with fraud_label = 1 | 1,648 | 1,648 |
| total transaction amount | 12,330,877.18 | 12,330,877.18 |
| predictions with risk_score_flag = 1 | 110 | 110 |

- Spot checks in MySQL: timestamps run 2025-01-01 00:16:10 to 2025-06-30 23:27:29; risk bands Low 72,747, Medium 2,068, High 109, Critical 1; `risk_reasons` is NULL for 59,141 rows (no signal fired) and filled for 15,784.
- **Issue (resolved):** the first run failed with a `KeyError` before anything reached the database. `scored_transactions.csv` has features and scores only, not `currency`, `channel`, `location` and the other descriptive columns. Fix: the `transactions` table is now built from `clean_transactions.csv` (all 13 columns), with an assertion that its transaction IDs exactly match the scored file.
- Note for later validation: 1,648 fraud rows is the cleaned count (the raw file had 1,650 before duplicates and invalid rows were removed), so Python and SQL counts should be compared against the cleaned data.

## Phase 11: SQL analytics (complete)
- Scripts: `sql/02_data_quality.sql` to `sql/06_time_analysis.sql`, run by `src/run_sql_analytics.py` (executes them in order and prints each result as a table).
- **Data quality: all 17 checks PASS** (no orphans, no amounts <= 0, risk_score within 0-100, risk_band consistent with risk_score, hour_of_day consistent with timestamp, unique primary keys in all 5 tables).
- Techniques used: JOINs, GROUP BY, HAVING, CASE, CTEs, `LAG`, `DENSE_RANK`, `SUM() OVER ()` shares, and a rolling 7-day `AVG() OVER (... ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)`.
- Findings (synthetic data):
  - Risk bands: Low 72,747 (0.77% fraud), Medium 2,068 (48.98%), High 109 (66.06%), Critical 1 (100%). High/Critical hold 0.15% of transactions and 1.88% of dollar volume (232,289.72 of 12,330,877.18).
  - Merchants with risk level High have an 8.56% fraud rate, against about 1.6-1.7% for Low and Medium. Merchant M0204 has 64.9% elevated transactions (lift 22.3 over the overall rate).
  - Hourly fraud peaks at 03:00 (24.68%). Day-of-week fraud rates are fairly even (2.04-2.47%).
  - The top spender is C01269 (69,650.43); C00714 has 14 gaps under 5 minutes between transactions.
- Definitions: "flagged" = High or Critical (110 rows in total). "elevated" = Medium or above (risk_score >= 25, 2.91% of rows). The merchant query uses "elevated" because High/Critical is too rare per merchant; the script comments say so.
- Fixed: the runner first printed whole-number counts as `0.00`; it now prints integers.

## Phase 12: Power BI views and guide (views complete; dashboard not built)
- `sql/07_powerbi_views.sql` applied with `src/run_sql_analytics.py --views` (`CREATE OR REPLACE VIEW`; no table data touched).

| View | Rows | Columns |
|---|---|---|
| `vw_executive_kpis` | 1 | 10 |
| `vw_customer_risk` | 1,500 | 14 |
| `vw_merchant_risk` | 300 | 13 |
| `vw_transaction_investigation` | 74,925 | 38 |

- `vw_executive_kpis` matches earlier verified numbers: 74,925 transactions, amount 12,330,877.18, 1,648 fraud (2.20%), loss exposure 1,396,547.19, 110 High/Critical, High/Critical amount 232,289.72 (1.88%).
- Guide: `dashboard/powerbi_guide.md` (connection to `127.0.0.1:3307`, table renames, relationships, 12 DAX measures, layouts and slicers for the 4 pages, expected numbers for validation).
- **The guide has not been tested in Power BI Desktop.** The connection troubleshooting tips are common causes, not problems observed here. MySQL Connector/NET must be installed.
- The pre-aggregated columns in `vw_customer_risk` and `vw_merchant_risk` are all-time totals and do not react to slicers; slicer-responsive visuals need the DAX measures.
- "Total Loss Exposure" means the amount of transactions with the synthetic fraud label = 1, not a real loss.
- Investigation workflow data (analyst, outcome) does not exist; any such fields added later must be labelled simulated.

## Phase 13: Cross-stack validation (automated part complete; Power BI Desktop check pending)
- Script: `src/validate_stack.py`. Report: `reports/validation_checklist.md` (regenerated on every run). Exit code 1 if any check fails.
- Compares 6 metrics across: pandas (`clean_transactions.csv`, `scored_transactions.csv`), MySQL base tables (`transactions` joined to `fraud_predictions`) and the MySQL view `vw_executive_kpis`. Tolerances: counts exact, dollars within $0.05, rate within 0.0001 percentage points.
- **Result: ALL 6 CHECKS PASS**, identical in all three layers.

| Metric | Value |
|---|---|
| Total transaction count | 74,925 |
| Total transaction volume | $12,330,877.18 |
| Synthetic fraud transactions | 1,648 |
| Fraud rate | 2.1995% (2.20%) |
| High/Critical count (score >= 50) | 110 |
| High/Critical volume | $232,289.72 |

- **The third layer is the MySQL view that Power BI reads, not the Power BI report.** The checklist includes an empty table for the values read from Power BI Desktop. The dashboard must not be called validated until that table is filled in and every row matches.

## Phase 14: Documentation (complete)
- Root `README.md` rewritten: executive summary, pipeline architecture diagram, cleaning (75,150 to 74,925), ML and risk scoring with calibration notes, SQL highlights, Power BI architecture, reconciliation summary, repository layout, synthetic-data and limitations disclosure, and a step-by-step reproduction guide (venv, `.env`, pipeline, Docker command, schema, load, analytics, views, validation).
- The README states that the Power BI report is not built or validated and that the weights are heuristic and were recalibrated once. It was updated after Phase 15 to list the 17 tests and how to run them.
- The README was updated after Phase 15 (tests) and after the final wrap-up (notebook, lock file).

## Phase 15: Automated tests (complete)
- Files: `tests/test_pipeline.py` (17 test cases) and `tests/conftest.py` (puts `src/` on the import path).
- Run: `.venv\Scripts\pytest -v tests/test_pipeline.py`. **Result: 17 passed**, also with warnings treated as errors (`-W error`).
- Coverage: raw CSV schema; cleaned-data integrity (no duplicate IDs, amounts > 0, no nulls, all references valid, standardised channel text); feature bounds (counts >= 0, 24h >= 1h, ratio > 0, night flag binary, no `transaction_status` column); unit tests that the rolling count excludes the current row and the expanding average uses only past amounts; risk score within 0-100, band and flag consistency, all 8 band-boundary cases (0, 24, 25, 49, 50, 74, 75, 100); score cap and additivity; the time split (train ends before test starts); MySQL 8.4 version and row counts (1,500 / 300 / 74,925 / 74,925 / 74,925).
- The MySQL test is skipped with a visible reason if the container is not reachable; it ran and passed in this session.
- `.pytest_cache/` added to `.gitignore`.
- Not covered by tests: `generate_data.py` reproducibility with a fixed seed, the Power BI report, and the cleaning functions on small hand-made inputs (cleaning is tested through its output files).

## Phase 16: Portfolio and interview prep (complete)
- File: `reports/portfolio_and_interview_prep.md`: what you can and cannot claim, 4 resume bullets, 30-second / 2-minute / 5-minute pitches, 12 technical Q&As (Python, SQL, ML and risk scoring, architecture and business), likely follow-up questions, and a pre-presentation checklist.
- All figures come from verified outputs. The guide states that the Power BI report is not built, so "dashboard" claims should wait until it is built and validated.
- One new number computed for the guide: of the 1,648 synthetic fraud transactions, 1,160 are Approved ($1,037,640.23), 408 Declined ($297,607.37) and 80 Reversed ($61,299.59); total loss exposure $1,396,547.19. The status mix itself is generated, so it is illustrative.

## Housekeeping
- The stray temp file `src/features.py.tmp.13920.7191043acc2b` was removed with your approval (it was an unused variant of `features.py`).

## Final wrap-up (complete)
- **EDA notebook:** `notebooks/01_eda.ipynb` (16 cells: load, summary statistics, fraud by hour, channel, amount, merchant category and risk level, plus findings and caveats). All 8 code cells were executed headlessly with warnings treated as errors, from both `notebooks/` and the project root: no errors or warnings, and the numbers match the earlier EDA. Stored outputs are empty. A first run caught a real bug (a broken string in one cell), fixed before committing.
- **Dependency lock:** `requirements-lock.txt` from `pip freeze` (53 packages, LF line endings), matching the versions listed in Environment above.
- **Git:** `git init -b main`; `.env`, `.venv/`, `__pycache__/`, `.pytest_cache/` and `outputs/` verified ignored; a scan confirmed the real database password appears in no file other than `.env`.
- **Initial commit:** 40 files (about 4,170 lines) on branch `main`: `.gitignore`, `.env.example` (placeholders only), `README.md`, both requirements files, `src/`, `sql/`, `tests/`, `reports/`, `dashboard/`, `notebooks/` and `data/processed/rejected_transactions.csv`. Not committed (stay local): `data/raw/` and the six large processed CSVs, the model file and charts in `outputs/`.
- `.env.example` was added although it was not in the requested file list, because the README's setup step copies it and a fresh clone would break without it.

## Known issues and limitations
- **Risk score has low recall at the High cut-off:** at >= 50 it flags 32 of 22,478 test rows and catches 23 of 493 frauds (recall 0.047). The Critical band is empty on the test split. The weights were adjusted by hand after seeing the first results, so the test split is not a clean estimate for the risk score.
- **`device_is_unknown` adds little:** it is the missing-device flag from cleaning (about 0.1% of rows, injected at random), not "device not seen before for this customer".
- **Native MySQL still occupies port 3306:** the project uses 3307. Any tool (Power BI, MySQL client) must connect to port 3307, not 3306.
- **Both models miss about 40% of fraud:** rules recall 0.613, Isolation Forest 0.574. Results come from synthetic data with injected patterns, not real-world evidence.
- **Raw `transaction_status` is stored in MySQL** but must not be used as a model feature (leakage).
- **Power BI dashboard not built or validated:** the .pbix does not exist yet. The automated check covers the MySQL view only; the manual Power BI Desktop table in `reports/validation_checklist.md` is still empty.
- **Loader is single-use:** `load_to_mysql.py` stops if the tables already have data. A reload needs the tables cleared manually, which needs your approval before I do it.
- **Git author identity:** the machine's Git config is `Veeraj77 <veerajsahu07@gmail.com>`, which differs from the Claude account email (riddhim10000@gmail.com). The commit used the configured identity. If that is not the identity you want public, fix it before pushing (see Final wrap-up).
- **Generated data stays local, but is not git-ignored:** `data/raw/` and six CSVs in `data/processed/` show as untracked. A careless `git add .` would stage about 30 MB of data. Consider adding them to `.gitignore`.
- **Notebook has no stored outputs** and was verified by executing its code cells, not in a Jupyter kernel session (no kernel runner is installed).

## Notes
- **Wording until the dashboard exists:** say "dashboard views and build guide", not "dashboard", in the README, resume and interviews.
- **Optional feature:** a leakage-safe "new device for this customer" flag (50.9% of fraud vs 1.9% of legitimate in EDA) would be a stronger signal than `device_is_unknown`.
- **Interim files:** `reports/model_preliminary_report.md` (Phase 5) is superseded by `reports/model_report.md` for the final comparison.
- **Leakage:** `transaction_status` is excluded from model features (Declined is 11% fraud and may be decided after the fraud outcome). Label-based features, if added, may only use earlier time periods.
- **Amount currency:** `amount` is USD-equivalent; `currency` is the billing currency.
- **`.env`:** holds the real local database password (set by you). It is listed in `.gitignore`; never paste it into chat or commit it.

## Not started
- Power BI report (`.pbix`) and its manual validation (empty table in `reports/validation_checklist.md`).
- Pushing to a remote (nothing is pushed; no remote is configured).

## Next action
Build the Power BI report from `dashboard/powerbi_guide.md`, fill in the manual table in `reports/validation_checklist.md`, then change README and resume wording from "dashboard views" to "dashboard". Before pushing to GitHub: confirm the commit author identity, decide whether to git-ignore the generated data files, and add a remote.
