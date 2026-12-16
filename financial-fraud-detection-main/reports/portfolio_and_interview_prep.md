# Portfolio & Interview Prep Guide

**Project:** Financial Fraud & Transaction Anomaly Detection Dashboard
**For:** you, preparing to present this project in applications and interviews.

> **Golden rule: say "synthetic" early and without apology.** All data is generated, fraud patterns were injected, and the risk weights were chosen by hand. An interviewer who discovers that on their own will trust you less; one who hears it from you first will trust the rest of what you say. Every number below comes from this project's verified outputs.

---

## 1. What you can and cannot claim
| You can say | Do not say (yet) |
|---|---|
| Built an end-to-end pipeline: generation, cleaning, features, model, scoring, MySQL, SQL analytics | "Built a Power BI dashboard." The MySQL views and the build guide exist; the `.pbix` report is not built or validated |
| Reconciled 6 headline metrics across pandas, MySQL tables and the Power BI view (the MySQL view) | "Detected fraud with X% accuracy" or any real-world performance claim |
| Used a time-based train/test split and leakage safeguards | "The risk score is optimised" (weights are manual and were adjusted once after seeing results) |
| Containerised MySQL 8.4 in Docker and resolved a port conflict | "Production-ready" or "deployed" |
| Wrote 17 pytest tests (all pass, including a live database check) | "Reduced fraud losses" (nothing was deployed or measured on real data) |

Once you have built the Power BI report and filled in the manual table in `reports/validation_checklist.md`, you can upgrade the dashboard wording.

---

## 2. Resume bullets (4)
Pick the wording that fits the role. Keep "synthetic" in at least one bullet.

1. **End-to-end analytics pipeline:** Built a fraud-analytics pipeline in Python (pandas, NumPy, scikit-learn) on a 75,000-transaction synthetic dataset; cleaned 75,150 raw rows to 74,925 (150 duplicates, 50 invalid amounts and 25 orphan keys removed, every rejected row logged with a reason) and engineered 11 leakage-safe features (history-based features use earlier transactions only).
2. **Transparent risk scoring and model evaluation:** Designed an 8-signal additive 0-100 risk scorecard with 4 risk bands and compared it with a rule baseline and an Isolation Forest on a held-out, time-ordered test period (precision, recall, F1, false-positive rate, PR-AUC); documented that weights are heuristic and reported the trade-off honestly (High/Critical flags: precision 0.72, recall 0.05).
3. **SQL analytics on MySQL 8.4:** Wrote 17 analytical queries and 17 data-quality checks using CTEs, `LAG` for inter-transaction gaps, `DENSE_RANK` for customer risk ranking and a rolling 7-day window average; built 4 reporting views for a Power BI dashboard.
4. **Containerisation, validation and testing:** Ran MySQL 8.4 in Docker with a persistent named volume (host port 3307 to avoid a native MySQL conflict), loaded 74,925 rows atomically with keys and CHECK constraints, reconciled 6 headline metrics across pandas, MySQL tables and the reporting view (counts exact, dollars to the cent) and covered the pipeline with 17 pytest tests.

Short version for a one-line project entry: *"Synthetic-data fraud detection pipeline: Python, Isolation Forest + heuristic risk scorecard, MySQL 8.4 in Docker, advanced SQL (CTEs, window functions), Power BI-ready views."*

---

## 3. Elevator pitches

### 30-second hook
"I built an end-to-end fraud analytics project on synthetic card transactions. It generates the data, cleans it, builds leakage-safe features, flags anomalies with a transparent risk score and an Isolation Forest, loads everything into MySQL running in Docker, and analyses it with SQL. I'm upfront that the data and fraud patterns are synthetic. The point was to show the whole workflow and the care around leakage and honest evaluation, not to claim real-world detection performance."

### 2-minute overview
1. **Problem.** Card fraud is rare (about 2% here) and expensive to review, so analysts need a ranked, explainable list of transactions to investigate, not just a yes/no.
2. **Data engineering.** I generated 75,000 transactions for 1,500 customers and 300 merchants and injected four fraud patterns: very large amounts, rapid bursts, high-risk merchants at night, and location mismatch on an unfamiliar device. I then deliberately added dirt (duplicates, invalid amounts, orphan IDs, missing values, messy text) and cleaned it: 75,150 rows in, 74,925 out, with every rejected row saved with a reason.
3. **Detection.** I built 11 features that only use past information, split the data by time (train on the earliest 70%, test on the latest 30%), and compared three approaches: hand-written rules, an Isolation Forest, and an 8-signal additive risk score with Low/Medium/High/Critical bands.
4. **SQL.** I loaded the results into MySQL 8.4 in Docker and wrote queries with CTEs, `LAG`, `DENSE_RANK` and rolling averages: top-risk customers and merchants, fraud by hour, risk-band breakdowns.
5. **Reporting and trust.** Four reporting views are ready for a four-page Power BI dashboard, and a validation script reconciles six headline numbers across pandas, MySQL tables and the view. 17 pytest tests cover the pipeline.
6. **Honest limits.** The data is synthetic, the weights are hand-picked, and the risk score's High/Critical band is very precise but low-recall (0.05), which I discuss as a cut-off decision.

### 5-minute deep dive
**Architecture (30 s).** Python scripts run in order: generate, clean, EDA, features, model, risk score, evaluate. The scored CSV is loaded into MySQL 8.4 in a Docker container, SQL scripts and four views sit on top, and Power BI reads the views. A validation script checks that pandas, the base tables and the view agree.

**Leakage safeguards (1 min).** Four things:
- *Time-based split:* the test period is strictly after the training period, and a test asserts it.
- *Past-only features:* the 1-hour and 24-hour counts and the expanding average exclude the current row (a unit test checks that a customer's average does not include their later, larger transaction).
- *Excluded columns:* `fraud_label` builds no feature, and `transaction_status` is excluded because "Declined" may be decided after the fraud outcome (Declined is 11% fraud versus 1.7% for Approved).
- *Disclosed leaks:* the Isolation Forest's `contamination` was set from the training fraud rate, which uses label information a real system would only estimate. I say so in the report.

**Isolation Forest trade-offs (1 min).** It needs no labels and can flag unusual combinations of features, which is why it is a standard choice when fraud labels are scarce or delayed. Its drawbacks: its flags are hard to explain on their own, its threshold comes from an assumed contamination rate, and it competes with simple rules. Here the hand-written rules slightly beat it (F1 0.638 vs 0.613) and both miss about 40% of fraud; the forest's advantage is that it produces a ranking score (PR-AUC 0.606). I did not try a supervised model; with labels available and injected patterns, one would likely do better, and I would say so.

**The risk score (1 min).** Eight signals with fixed points (for example high amount 20, velocity 20, location mismatch 15) summed and capped at 100. The first version never exceeded 70, so no transaction reached Critical and only 12 test rows reached High. I recalibrated it by hand (added an unknown-device signal, lowered the band cut-offs). The result barely helped (High/Critical recall 0.018 to 0.047), and because I changed it after seeing test results, the test split is no longer a clean estimate for the score. Most fraud sits in the Medium band (302 of 493 test fraud cases, with about a 51% fraud rate), so the real lesson is that the cut-off is a business decision about review capacity.

**Container port isolation (1 min).** When I went to start MySQL in Docker, port 3306 was already taken by a native MySQL on the machine. I did not stop it or touch its data. I published the container on host port 3307 (container port 3306 inside), used a named volume `fraud_mysql_data` so data persists, and read the password from a git-ignored `.env` file into the process environment so it never appears in commands, logs or code.

**Close (30 s).** "If I continued, I'd add a leakage-safe 'new device for this customer' feature, fit the weights on validation data, build and validate the Power BI report, and test against a messier dataset."

---

## 4. Technical interview Q&A

### Python / pandas

**Q1. How did you handle temporal leakage?**
Split by time, not randomly (train earliest 70%, test latest 30%), and built every history feature from earlier rows only: rolling counts count rows strictly before the current one, and the expanding average is `cumulative sum minus current amount` divided by the number of prior transactions. I excluded `fraud_label` from features and `transaction_status` because it can be decided after the outcome. Unit tests check that the current row is excluded and the test period starts after the training period. A leak I could not remove, and disclosed, is that the forest's contamination rate came from training labels.

**Q2. Vectorisation versus loops: what did you do?**
Vectorised where it was simple: log amount, flags and the expanding mean use column operations and `groupby().cumsum()/cumcount()`. The rolling counts use `np.searchsorted` on each customer's sorted timestamps, which is vectorised within a customer but loops over customers (1,500 iterations, which runs in seconds). With larger data I would use a fully grouped, time-based rolling window or push it into SQL window functions. I would not claim it is optimal, only appropriate for the size.

**Q3. How do you compute an expanding historical average without leaking the current row?**
Per customer, in time order: `prior_sum = cumsum(amount) - amount` and `prior_n = cumcount()`; the average is `prior_sum / prior_n`. For a customer's first transaction `prior_n` is 0, so there is no history; I fall back to the transaction's own amount so the ratio is about 1 and document it. The alternative of using a missing value plus a "first transaction" flag is also reasonable.

### SQL

**Q4. What does `LAG` give you for velocity detection?**
`LAG(timestamp) OVER (PARTITION BY customer_id ORDER BY timestamp, transaction_id)` returns the same customer's previous transaction time, so `TIMESTAMPDIFF` gives the gap to the previous transaction without a self-join. I count gaps under 5 minutes per customer (for example one customer had 14). The `transaction_id` tie-breaker makes ordering deterministic when two timestamps are equal.

**Q5. `DENSE_RANK` versus `RANK`?**
Both give tied rows the same rank. `RANK` then skips numbers (1, 2, 2, 4); `DENSE_RANK` does not (1, 2, 2, 3). I used `DENSE_RANK` to rank customers by the share of their transactions that are elevated-risk, because many customers tie on the percentage and I wanted "the top 10 distinct risk levels" without gaps. `ROW_NUMBER` would break ties arbitrarily.

**Q6. How does a rolling 7-day average work, and what are the caveats?**
`AVG(daily_count) OVER (ORDER BY tx_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)` averages the current day and the 6 rows before it. Caveats: `ROWS` counts rows, not calendar days, so it equals 7 days only if every date has a row (true here: 181 consecutive days; otherwise use `RANGE` with an interval or a calendar table), and the first 6 days use a shorter window.

### Machine learning & risk scoring

**Q7. Why Isolation Forest rather than a supervised model?**
Isolation Forest does not need labels, which suits the common situation where fraud labels are rare, late or incomplete, and it can surface new patterns that no one has labelled. In this project labels did exist, so a supervised model (for example gradient boosting with class weights) would probably perform better, particularly since the fraud patterns were injected. I used the forest as an unsupervised baseline and as one signal in the scorecard, and I would be explicit that I did not compare against a supervised model.

**Q8. The risk score has 0.047 recall at the High cut-off. Is that a failure?**
It is a result with a clear reading. At score 50 or more only 32 test transactions are flagged, 23 are fraud (precision 0.72), so it is a very conservative cut-off that catches 23 of 493 frauds. Most fraud (302 of 493) falls in the Medium band, where the fraud rate is about 51%. Lowering the cut-off to 25 gives recall 0.66 and precision 0.52 in the test split, but I chose that after seeing the bands, so it is illustrative. The right cut-off depends on how many alerts analysts can review and the relative cost of a missed fraud versus a false alarm. The honest conclusion is that the scorecard is a useful triage ranking, but its High band is too narrow with the weights I picked.

**Q9. Manual heuristic weights versus trained weights?**
Manual weights are transparent, easy to explain to a risk team and need no labels, but they encode my assumptions and are not optimal. Trained weights (for example logistic regression coefficients) would be fitted to data and quantifiable, at some cost in simplicity. My weights were adjusted once after seeing test results, which compromises the test split as an unbiased estimate. A better process: fit or tune on a validation period, freeze, and report once on a later untouched period.

### System architecture & business

**Q10. How did you handle the port 3306 conflict?**
I checked what was using the port (a native `mysqld`, since Docker had no containers), stopped and changed nothing, and published the container on host port 3307 mapped to 3306 inside. I updated `DB_PORT` in the local `.env` and documented that every client (Power BI, scripts) must connect to 3307. Data lives in a named Docker volume, separate from the native MySQL data directory. The trade-off: anyone connecting to the default port 3306 will reach the wrong database, which is why it is in the README and the guide.

**Q11. What is the difference between "loss exposure" and realized fraud loss?**
In this project "Total Loss Exposure" is the total amount of transactions whose synthetic fraud label is 1: $1,396,547.19. That counts every fraudulent attempt at face value. In the synthetic data only 1,160 of the 1,648 fraud transactions were Approved ($1,037,640.23); 408 were Declined ($297,607.37) and 80 Reversed ($61,299.59), so the money actually lost would be lower, and real realized loss would also depend on chargebacks, recoveries, insurance and fraud that was never labelled. The status mix here is itself generated, so treat the split as illustrative.

**Q12. How would you handle the gap between synthetic and real-world data?**
Treat the project as a demonstration of method, not performance. In a real setting I would expect noisier and delayed labels, class drift, concept drift (fraudsters adapt), correlated and subtler patterns, and far more missing or inconsistent data. I would validate on a later time period, monitor drift, measure precision at the review capacity (alerts per day), and run the scorecard in shadow mode against analyst decisions before relying on it.

---

## 5. Questions to expect (and where the answer is)
| Likely question | Short answer / where to look |
|---|---|
| "Why is fraud so concentrated at 2-5 AM?" | Because I injected it; say so, and explain the pattern is detectable by construction. |
| "How do you know the SQL and Python agree?" | `src/validate_stack.py`: 6 metrics across pandas, MySQL tables and the view, all pass (`reports/validation_checklist.md`). |
| "What would you do next?" | New-device feature, tune weights on validation data, supervised comparison, build and validate the Power BI report. |
| "How do you test this?" | 17 pytest tests: schema, cleaning integrity, feature bounds and no-leakage unit tests, risk-score bounds and band cut-offs, time-split check, MySQL counts. |
| "Walk me through a bug you hit." | The load script failed because the scored file lacked descriptive columns; I fixed it by building `transactions` from the clean file and asserting IDs match. Another: a cleaning step overwrote the missing-value fill, which the report's remaining-null count exposed. |
| "How do you keep secrets safe?" | `.env` (git-ignored) holds the password; code reads it from the environment; the Docker command passes it without printing it. |

## 6. Before you present
- [ ] Build the Power BI report from `dashboard/powerbi_guide.md` and fill in the manual table in `reports/validation_checklist.md` (otherwise say "dashboard views and guide", not "dashboard").
- [ ] Re-run `pytest` and `src/validate_stack.py` shortly before the interview (Docker must be running).
- [ ] Be ready to open `reports/model_report.md` and explain the 0.047 recall without flinching.
- [ ] Git is initialised with one local commit and nothing is pushed. Before publishing, check the commit author identity (see the status report) and that no secrets are tracked (`.env`, `.venv` and `outputs/` are ignored).
