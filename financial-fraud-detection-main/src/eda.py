"""Exploratory data analysis on the cleaned data (Phase 3).

Saves 4 charts to outputs/ and a summary to reports/eda_summary.md.
All numbers in the summary are computed here from the data.

Run:  .venv\\Scripts\\python src\\eda.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, OUT, REPORT = ROOT / "data" / "processed", ROOT / "outputs", ROOT / "reports" / "eda_summary.md"

BLUE, ORANGE, GRAY = "#2A6FBB", "#D9622B", "#8A8F98"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "axes.axisbelow": True,
                     "font.size": 10, "figure.dpi": 110})


def load():
    tx = pd.read_csv(PROC / "clean_transactions.csv", parse_dates=["timestamp"])
    cu = pd.read_csv(PROC / "clean_customers.csv").rename(columns={"country": "customer_country"})
    me = pd.read_csv(PROC / "clean_merchants.csv").rename(columns={"country": "merchant_country"})
    tx = tx.merge(cu, on="customer_id", how="left").merge(me, on="merchant_id", how="left")
    tx["hour"] = tx["timestamp"].dt.hour
    return tx


def rate_table(tx, col):
    g = tx.groupby(col)["fraud_label"].agg(n="count", fraud="sum", rate="mean")
    return g.sort_values("rate", ascending=False)


def bar_chart(table, title, path, xlabel):
    fig, ax = plt.subplots(figsize=(7, 4))
    t = table.sort_values("rate")
    ax.barh(t.index, t["rate"] * 100, color=BLUE, height=0.6)
    for y, (r, n) in enumerate(zip(t["rate"], t["n"])):
        ax.text(r * 100 + 0.05, y, f"{r:.2%}  (n={n:,})", va="center", fontsize=9)
    ax.set_xlabel(xlabel)
    ax.set_title(title, loc="left", fontweight="bold")
    ax.set_xlim(0, t["rate"].max() * 100 * 1.35)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    tx = load()
    n, n_fraud = len(tx), int(tx["fraud_label"].sum())
    fr, lg = tx[tx["fraud_label"] == 1], tx[tx["fraud_label"] == 0]

    by_channel = rate_table(tx, "channel")
    by_category = rate_table(tx, "merchant_category")
    by_payment = rate_table(tx, "payment_method")
    by_risk = rate_table(tx, "merchant_risk_level")
    by_hour = tx.groupby("hour")["fraud_label"].agg(n="count", rate="mean")

    # Chart 1: fraud rate by channel
    bar_chart(by_channel, "Fraud rate by transaction channel",
              OUT / "eda_fraud_by_channel.png", "Fraud rate (%)")

    # Chart 2: amount distribution, fraud vs legit (log x-axis)
    fig, ax = plt.subplots(figsize=(7, 4))
    bins = np.logspace(np.log10(tx["amount"].min()), np.log10(tx["amount"].max()), 50)
    ax.hist(lg["amount"], bins=bins, density=True, alpha=0.65, color=BLUE, label="Legitimate")
    ax.hist(fr["amount"], bins=bins, density=True, alpha=0.65, color=ORANGE, label="Fraud")
    ax.set_xscale("log")
    ax.set_xlabel("Transaction amount (USD-equivalent, log scale)")
    ax.set_ylabel("Density")
    ax.set_title("Transaction amount: fraud vs legitimate", loc="left", fontweight="bold")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "eda_amount_distribution.png")
    plt.close(fig)

    # Chart 3: volume (bars) and fraud rate (line) by hour - two stacked panels, one axis each
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(7, 5), sharex=True, gridspec_kw={"height_ratios": [1, 1]})
    a1.bar(by_hour.index, by_hour["n"], color=GRAY, width=0.7)
    a1.set_ylabel("Transactions")
    a1.set_title("Transaction volume and fraud rate by hour of day", loc="left", fontweight="bold")
    a2.plot(by_hour.index, by_hour["rate"] * 100, color=ORANGE, linewidth=2, marker="o", markersize=4)
    a2.set_ylabel("Fraud rate (%)")
    a2.set_xlabel("Hour of day")
    a2.set_xticks(range(0, 24, 2))
    fig.tight_layout()
    fig.savefig(OUT / "eda_fraud_by_hour.png")
    plt.close(fig)

    # Chart 4: fraud rate by merchant category
    bar_chart(by_category, "Fraud rate by merchant category",
              OUT / "eda_top_risk_categories.png", "Fraud rate (%)")

    # Behavioural comparisons
    tx["night"] = tx["hour"].between(2, 4)
    tx["geo_mismatch"] = (tx["location"] != "UNKNOWN") & (tx["location"] != tx["customer_country"])
    own_prefix = "D" + tx["customer_id"].str[1:] + "-"
    tx["new_device"] = (tx["device_id"] != "UNKNOWN") & (tx["device_id"].str[:len("D00000-")] != own_prefix)
    tx["high_risk_merchant"] = tx["merchant_risk_level"] == "High"
    tx["online"] = tx["channel"].isin(["Online", "Mobile App"])
    tx["not_approved"] = tx["transaction_status"] != "Approved"
    flags = ["night", "geo_mismatch", "new_device", "high_risk_merchant", "online", "not_approved"]
    flag_tbl = tx.groupby("fraud_label")[flags].mean().T
    flag_tbl.columns = ["Legitimate", "Fraud"]

    # Rapid repeats: gap to the same customer's previous transaction
    tx = tx.sort_values(["customer_id", "timestamp"])
    gap = tx.groupby("customer_id")["timestamp"].diff().dt.total_seconds()
    tx["rapid"] = gap < 300
    rapid = tx.groupby("fraud_label")["rapid"].mean()

    peak = by_hour["rate"].idxmax()
    hours_fmt = ", ".join(f"{h:02d}:00 ({r:.1%})" for h, r in by_hour["rate"].nlargest(3).items())
    amt = tx.groupby("fraud_label")["amount"].agg(["median", "mean"]).round(2)

    def md_table(df, fmt):
        head = "| " + " | ".join([df.index.name or ""] + list(df.columns)) + " |\n|" + "---|" * (len(df.columns) + 1)
        rows = ["| " + " | ".join([str(i)] + [fmt(c, v) for c, v in r.items()]) + " |" for i, r in df.iterrows()]
        return head + "\n" + "\n".join(rows)

    rate_fmt = lambda c, v: f"{v:.2%}" if c == "rate" else f"{int(v):,}"
    flag_fmt = lambda c, v: f"{v:.1%}"

    REPORT.write_text(f"""# EDA Summary

*Synthetic data. Fraud patterns were deliberately injected by `src/generate_data.py`, so the patterns below describe the generator, not real-world fraud.*

Source: `data/processed/clean_transactions.csv` ({n:,} transactions, {n_fraud:,} fraud, overall fraud rate {n_fraud / n:.2%}).
Charts are in `outputs/` (not committed to Git): `eda_fraud_by_channel.png`, `eda_amount_distribution.png`, `eda_fraud_by_hour.png`, `eda_top_risk_categories.png`.

## Key findings (factual, from this data)
- **Volume:** {n:,} transactions from {tx['customer_id'].nunique():,} customers at {tx['merchant_id'].nunique():,} merchants, {tx['timestamp'].min():%Y-%m-%d} to {tx['timestamp'].max():%Y-%m-%d}.
- **Amounts:** median {amt.loc[0, 'median']:,.2f} (legitimate) vs {amt.loc[1, 'median']:,.2f} (fraud); mean {amt.loc[0, 'mean']:,.2f} vs {amt.loc[1, 'mean']:,.2f}.
- **Peak fraud hours:** hour {peak:02d}:00 has the highest fraud rate; top three: {hours_fmt}. Overall fraud rate is {n_fraud / n:.2%}.
- **Riskiest channel:** {by_channel.index[0]} ({by_channel['rate'].iloc[0]:.2%}); lowest: {by_channel.index[-1]} ({by_channel['rate'].iloc[-1]:.2%}).
- **Riskiest merchant category:** {by_category.index[0]} ({by_category['rate'].iloc[0]:.2%}); lowest: {by_category.index[-1]} ({by_category['rate'].iloc[-1]:.2%}). Category was not an injected pattern; its differences come from which merchants (including high-risk ones) the injected fraud happened to hit, so treat them with caution.
- **Payment method:** fraud rate ranges only from {by_payment['rate'].min():.2%} to {by_payment['rate'].max():.2%}, so it is a weak signal here.

### Fraud rate by channel
{md_table(by_channel, rate_fmt)}

### Fraud rate by merchant category
{md_table(by_category, rate_fmt)}

### Fraud rate by merchant risk level
{md_table(by_risk, rate_fmt)}

## Fraud vs legitimate: share of transactions with each trait
{md_table(flag_tbl, flag_fmt)}

- `night` = hour 02:00-04:59; `geo_mismatch` = transaction location differs from customer home country; `new_device` = device_id not one of the customer's own two devices; `not_approved` = status Declined or Reversed.
- Share with another transaction by the same customer in the previous 5 minutes: legitimate {rapid.get(0, 0):.1%} vs fraud {rapid.get(1, 0):.1%}.

## Interpretation (judgement, not measured fact)
- The strong differences above come from the patterns injected into the generator. Real fraud would be messier, so these gaps are likely larger than any real data would show.
- Night-time activity, unfamiliar devices, location mismatch and rapid repeats separate fraud from legitimate traffic most clearly here.

## Feature opportunities for Phase 4
Features must only use information available at the time of the transaction.
- `unusual_hour_flag` (night 02:00-04:59) and hour-of-day.
- `location_change_flag` (location vs customer home country) and `new_device_flag` (device not seen before for this customer, computed only from earlier transactions).
- `rapid_transaction_flag`, `transactions_last_1h`, `transactions_last_24h` (past transactions only).
- `log_amount`, `customer_avg_amount`, `customer_amount_deviation` (past transactions only), `high_amount_flag`.
- Channel encoding (Online/Mobile App vs In-Store/ATM) and `merchant_risk_level`.
- `device_missing` / `location_missing` flags from cleaning.
- **Leakage warning:** do NOT use `transaction_status` (Declined {tx.loc[tx['transaction_status'] == 'Declined', 'fraud_label'].mean():.1%} fraud) as a model feature; it may be decided after the fraud outcome. Fraud-rate-based features (e.g. merchant fraud rate) may only use labels from earlier time periods.
""", encoding="utf-8")
    print(REPORT.name, "written")
    print(f"Fraud rate: {n_fraud / n:.2%}; peak hour {peak:02d}:00 ({by_hour['rate'].max():.1%})")
    print("\nBy channel:\n" + by_channel.assign(rate=by_channel['rate'].map('{:.2%}'.format)).to_string())
    print("\nBy category:\n" + by_category.assign(rate=by_category['rate'].map('{:.2%}'.format)).to_string())
    print("\nTrait shares:\n" + flag_tbl.map('{:.1%}'.format).to_string())
    print(f"\nRapid (<5 min since previous): legit {rapid.get(0, 0):.1%}, fraud {rapid.get(1, 0):.1%}")


if __name__ == "__main__":
    main()
