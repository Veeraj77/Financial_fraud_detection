"""Run the SQL analytics scripts and print each result as a table (Phase 11-12).

  .venv\\Scripts\\python src\\run_sql_analytics.py           runs sql/02 ... sql/06 (read-only queries)
  .venv\\Scripts\\python src\\run_sql_analytics.py --views   applies sql/07_powerbi_views.sql, then checks the views

SQL file convention: every query starts with a "-- Q<n>: title" comment and ends with a
semicolon at the end of a line. Other comment lines are ignored.
"""
import sys
from pathlib import Path

import pandas as pd

from db import get_db_connection

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"
ANALYTICS = ["02_data_quality.sql", "03_customer_analysis.sql", "04_merchant_analysis.sql",
             "05_fraud_risk_analysis.sql", "06_time_analysis.sql"]
VIEWS_FILE = "07_powerbi_views.sql"
VIEWS = ["vw_executive_kpis", "vw_customer_risk", "vw_merchant_risk", "vw_transaction_investigation"]
MAX_ROWS = 20


def parse_queries(path):
    """Return [(title, sql)] from one script."""
    queries, title, buf = [], None, []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            if stripped.startswith("-- Q"):
                title = stripped[3:].strip()
            continue
        if not stripped and not buf:
            continue
        buf.append(line)
        if stripped.endswith(";"):
            queries.append((title or "(untitled)", "\n".join(buf).rstrip().rstrip(";")))
            title, buf = None, []
    return queries


def run_query(cur, sql):
    cur.execute(sql)
    cols = [c[0] for c in cur.description]
    df = pd.DataFrame(cur.fetchall(), columns=cols)
    return df.apply(_decimal_to_number)


def _decimal_to_number(s):
    """MySQL returns SUM/ROUND results as Decimal; show whole numbers as int, others as float."""
    if s.dtype != object or not len(s) or not s.map(lambda v: hasattr(v, "as_tuple")).all():
        return s
    f = s.astype(float)
    return f.astype("int64") if (f == f.round()).all() else f


def show(df):
    if df.empty:
        print("(no rows)")
        return
    fmt = lambda v: f"{v:,.2f}" if abs(v) < 1e12 else str(v)
    shown = df.head(MAX_ROWS)
    print(shown.to_string(index=False, float_format=fmt))
    if len(df) > MAX_ROWS:
        print(f"... showing {MAX_ROWS} of {len(df):,} rows")


def run_file(conn, name):
    queries = parse_queries(SQL_DIR / name)
    print(f"\n{'=' * 78}\n{name}  ({len(queries)} queries)\n{'=' * 78}")
    fails = 0
    with conn.cursor() as cur:
        for title, sql in queries:
            print(f"\n{title}")
            df = run_query(cur, sql)
            show(df)
            if "status" in df.columns:
                fails += int((df["status"] == "FAIL").sum())
    if name.startswith("02_"):
        print("\nDATA QUALITY SUMMARY:", "ALL CHECKS PASS" if fails == 0 else f"{fails} CHECK(S) FAILED")
    return fails


def apply_views(conn):
    queries = parse_queries(SQL_DIR / VIEWS_FILE)
    print(f"\nApplying {VIEWS_FILE}: {len(queries)} statements")
    with conn.cursor() as cur:
        for _, sql in queries:
            cur.execute(sql)
    conn.commit()
    with conn.cursor() as cur:
        print(f"\n{'view':<32}{'rows':>10}{'columns':>10}")
        for v in VIEWS:
            cur.execute(f"SELECT COUNT(*) FROM {v}")
            rows = cur.fetchone()[0]
            cur.execute(f"SELECT * FROM {v} LIMIT 1")
            print(f"{v:<32}{rows:>10,}{len(cur.description):>10}")
        print("\nvw_executive_kpis:")
        show(run_query(cur, "SELECT * FROM vw_executive_kpis"))


def main():
    conn = get_db_connection()
    try:
        if "--views" in sys.argv:
            apply_views(conn)
        else:
            total_fails = sum(run_file(conn, f) for f in ANALYTICS)
            print(f"\nDone: {len(ANALYTICS)} scripts run, {total_fails} data-quality failures.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
