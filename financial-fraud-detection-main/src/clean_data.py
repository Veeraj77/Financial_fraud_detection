"""Clean the raw synthetic data (Phase 2).

Every removed row is saved to data/processed/rejected_transactions.csv with
its reason, so nothing is deleted silently. Every correction is counted in
reports/cleaning_report.md.

Run:  .venv\\Scripts\\python src\\clean_data.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT, REPORT = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "reports" / "cleaning_report.md"

CANONICAL = {
    "channel": ["Online", "In-Store", "Mobile App", "ATM"],
    "payment_method": ["Credit Card", "Debit Card", "Digital Wallet", "Bank Transfer"],
    "transaction_type": ["Purchase", "Bill Payment", "Cash Withdrawal", "Refund"],
    "transaction_status": ["Approved", "Declined", "Reversed"],
}
UPPER_COLS = ["currency", "location"]  # ISO-style codes


def standardize_categoricals(tx, raw):
    """Trim + map to canonical casing. Returns count of rows changed vs the raw text."""
    changed = {}
    for col, allowed in CANONICAL.items():
        lookup = {a.lower(): a for a in allowed}
        before = raw.loc[tx.index, col]
        cleaned = before.astype("string").str.strip().str.lower().map(lookup)
        cleaned = cleaned.fillna("UNKNOWN").where(before.notna(), "UNKNOWN")
        changed[col] = int(((cleaned != before) & before.notna()).sum())
        tx[col] = cleaned
    for col in UPPER_COLS:
        before = raw.loc[tx.index, col]
        cleaned = before.astype("string").str.strip().str.upper()
        changed[col] = int(((cleaned != before) & before.notna()).sum())
        tx[col] = cleaned.fillna("UNKNOWN")
    return changed


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tx = pd.read_csv(RAW / "raw_transactions.csv", dtype=str)
    cu = pd.read_csv(RAW / "raw_customers.csv")
    me = pd.read_csv(RAW / "raw_merchants.csv")
    rows_before = len(tx)
    rejected = []  # (DataFrame, reason)

    raw_text = tx.copy()  # untouched copy, used to count text corrections

    # 1. Strip whitespace on every text column
    for c in tx.columns:
        tx[c] = tx[c].str.strip()

    # 2. Duplicates: same transaction_id -> keep first
    dup = tx["transaction_id"].duplicated(keep="first")
    exact_dup = int(tx.duplicated(keep="first").sum())
    rejected.append((tx[dup], "duplicate transaction_id"))
    tx = tx[~dup].copy()

    # 3. Timestamp parsing
    tx["timestamp"] = pd.to_datetime(tx["timestamp"], errors="coerce", format="%Y-%m-%d %H:%M:%S")
    bad = tx["timestamp"].isna()
    rejected.append((tx[bad], "invalid timestamp"))
    tx = tx[~bad].copy()

    # 4. Amounts: numeric and > 0
    tx["amount"] = pd.to_numeric(tx["amount"], errors="coerce")
    n_neg, n_zero = int((tx["amount"] < 0).sum()), int((tx["amount"] == 0).sum())
    bad = ~(tx["amount"] > 0)
    rejected.append((tx[bad], "invalid amount (<= 0 or non-numeric)"))
    tx = tx[~bad].copy()

    # 5. Referential integrity
    bad = ~tx["customer_id"].isin(cu["customer_id"])
    rejected.append((tx[bad], "orphan customer_id"))
    tx = tx[~bad].copy()
    bad = ~tx["merchant_id"].isin(me["merchant_id"])
    rejected.append((tx[bad], "orphan merchant_id"))
    tx = tx[~bad].copy()

    # 6. Missing optional fields -> UNKNOWN + flag columns
    tx["device_missing"] = tx["device_id"].isna().astype(int)
    tx["location_missing"] = tx["location"].isna().astype(int)
    n_dev, n_loc = int(tx["device_missing"].sum()), int(tx["location_missing"].sum())
    tx["device_id"] = tx["device_id"].fillna("UNKNOWN")
    tx["location"] = tx["location"].fillna("UNKNOWN")

    # 7. Standardize categorical text
    changed = standardize_categoricals(tx, raw_text)
    tx["fraud_label"] = tx["fraud_label"].astype(int)

    # Customers / merchants: trim text, dedupe on key
    for df in (cu, me):
        for c in df.select_dtypes(exclude="number"):
            df[c] = df[c].str.strip()
    cu_before, me_before = len(cu), len(me)
    cu = cu.drop_duplicates("customer_id")
    me = me.drop_duplicates("merchant_id")

    # Save
    tx_out = tx.copy()
    tx_out["timestamp"] = tx_out["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    tx_out.to_csv(OUT / "clean_transactions.csv", index=False)
    cu.to_csv(OUT / "clean_customers.csv", index=False)
    me.to_csv(OUT / "clean_merchants.csv", index=False)
    rej = pd.concat([d.assign(reject_reason=r) for d, r in rejected if len(d)], ignore_index=True)
    rej.to_csv(OUT / "rejected_transactions.csv", index=False)

    write_report(rows_before, tx, rejected, exact_dup, n_neg, n_zero, n_dev, n_loc,
                 changed, cu_before, len(cu), me_before, len(me), cu, me)
    print(f"Rows before: {rows_before:,} | removed: {len(rej):,} | after: {len(tx):,}")
    print(rej["reject_reason"].value_counts().to_string())
    print(f"Corrections: missing device={n_dev}, missing location={n_loc}, text fixes={changed}")


def write_report(before, tx, rejected, exact_dup, n_neg, n_zero, n_dev, n_loc,
                 changed, cu_b, cu_a, me_b, me_a, cu, me):
    removed = sum(len(d) for d, _ in rejected)
    rej_rows = "\n".join(
        f"| {r} | {len(d):,} | {int(d['fraud_label'].astype(int).sum()):,} |"
        for d, r in rejected)
    fix_rows = "\n".join(
        f"| Standardized `{c}` (trim/casing) | {n:,} |" for c, n in changed.items() if n)
    ref_cu = tx["customer_id"].isin(cu["customer_id"]).all()
    ref_me = tx["merchant_id"].isin(me["merchant_id"]).all()
    dtypes = "\n".join(f"| {c} | {t} |" for c, t in tx.dtypes.astype(str).items())
    REPORT.write_text(f"""# Cleaning Report

*Data is synthetic. The data-quality problems cleaned here were deliberately injected by `src/generate_data.py`.*

## Row counts
| Metric | Rows |
|---|---|
| Transactions before cleaning | {before:,} |
| Rows removed | {removed:,} |
| Rows corrected (kept) | see corrections table |
| Transactions after cleaning | {len(tx):,} |

Check: {before:,} - {removed:,} = {before - removed:,} (matches rows after: {before - removed == len(tx)}).
Customers: {cu_b:,} -> {cu_a:,}. Merchants: {me_b:,} -> {me_a:,}.

## Rows removed, by reason
Each row is counted once, under the first rule it failed (rules applied in this order). Removed rows are kept in `data/processed/rejected_transactions.csv` with a `reject_reason` column.

| Reason | Rows removed | Of which fraud_label=1 |
|---|---|---|
{rej_rows}

Decisions:
- **Duplicates:** the same `transaction_id` appearing again; the first occurrence is kept. Exact full-row duplicates found: {exact_dup:,}.
- **Invalid amounts:** {n_neg:,} negative and {n_zero:,} zero amounts. Refunds are a separate `transaction_type`, so a negative purchase amount is treated as an error, not a refund. Rows are removed rather than guessed.
- **Orphan customers:** the customer does not exist in the customer table, so the row cannot be linked and is removed.
- **Fraud rows removed:** where the last column above is non-zero, fraud labels were lost with the bad rows. This slightly changes the fraud rate.

## Rows corrected (kept)
| Correction | Rows |
|---|---|
| Missing `device_id` set to `UNKNOWN` (flag `device_missing`=1) | {n_dev:,} |
| Missing `location` set to `UNKNOWN` (flag `location_missing`=1) | {n_loc:,} |
{fix_rows}

Missing values were flagged rather than dropped because the other fields on those rows are valid, and a missing device or location can itself be informative.

## Referential integrity after cleaning
- Every `customer_id` in transactions exists in customers: **{ref_cu}**
- Every `merchant_id` in transactions exists in merchants: **{ref_me}**
- Duplicate `transaction_id` remaining: **{int(tx['transaction_id'].duplicated().sum())}**
- Amounts <= 0 remaining: **{int((tx['amount'] <= 0).sum())}**
- Missing values remaining (all columns): **{int(tx.isna().sum().sum())}**
- Fraud rate after cleaning: **{tx['fraud_label'].mean():.2%}**

## Data types after cleaning (transactions)
| Column | Type |
|---|---|
{dtypes}

(`timestamp` is saved to CSV as `YYYY-MM-DD HH:MM:SS` and parsed as datetime when loaded.)
""", encoding="utf-8")


if __name__ == "__main__":
    main()
