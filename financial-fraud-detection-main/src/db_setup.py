"""Check the Docker MySQL server and create the schema (Phase 8-9).

1. Waits until MySQL accepts connections (polls).
2. Prints the MySQL version and whether the database exists.
3. With --schema: runs sql/01_create_schema.sql and verifies tables and keys.

Credentials come from .env (never printed).

Run:  .venv\\Scripts\\python src\\db_setup.py            (connection check only)
      .venv\\Scripts\\python src\\db_setup.py --schema   (also create the schema)
"""
import os
import sys
import time
from pathlib import Path

import pymysql
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_FILE = ROOT / "sql" / "01_create_schema.sql"
EXPECTED_TABLES = ["customers", "merchants", "transactions", "transaction_features", "fraud_predictions"]


def connect(database=None):
    load_dotenv(ROOT / ".env")
    host = os.getenv("DB_HOST", "127.0.0.1")
    return pymysql.connect(
        host="127.0.0.1" if host == "localhost" else host,  # avoid IPv6 'localhost' surprises
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.environ["DB_PASSWORD"],
        database=database,
        connect_timeout=5,
    )


def wait_for_mysql(timeout=120):
    start = time.time()
    while True:
        try:
            return connect()
        except pymysql.err.OperationalError as e:
            if time.time() - start > timeout:
                raise SystemExit(f"MySQL not ready after {timeout}s (error code {e.args[0]})")
            time.sleep(3)


def run_schema(conn):
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    statements = [s.strip() for s in sql.split(";\n") if s.strip()]
    with conn.cursor() as cur:
        for stmt in statements:
            cur.execute(stmt)
    conn.commit()
    print(f"Executed {SCHEMA_FILE.name}: {len(statements)} statements")


def verify(conn, db):
    q = lambda sql, args=(): _fetch(conn, sql, args)
    tables = [r[0] for r in q("SELECT table_name FROM information_schema.tables WHERE table_schema=%s ORDER BY table_name", (db,))]
    print(f"\nTables in {db}: {tables}")
    print("All 5 expected tables present:", sorted(tables) == sorted(EXPECTED_TABLES))
    for t in EXPECTED_TABLES:
        cols = q("SELECT column_name, column_type, is_nullable FROM information_schema.columns "
                 "WHERE table_schema=%s AND table_name=%s ORDER BY ordinal_position", (db, t))
        pk = [r[0] for r in q("SELECT column_name FROM information_schema.key_column_usage "
                              "WHERE table_schema=%s AND table_name=%s AND constraint_name='PRIMARY'", (db, t))]
        print(f"\n{t}: {len(cols)} columns, PK = {pk}")
        print("  columns:", ", ".join(f"{c[0]} {c[1]}" for c in cols))
    print("\nForeign keys:")
    for r in q("SELECT table_name, column_name, referenced_table_name, referenced_column_name, constraint_name "
               "FROM information_schema.key_column_usage WHERE table_schema=%s AND referenced_table_name IS NOT NULL "
               "ORDER BY table_name", (db,)):
        print(f"  {r[0]}.{r[1]} -> {r[2]}.{r[3]}  ({r[4]})")
    print("\nIndexes (non-primary):")
    for r in q("SELECT table_name, index_name, GROUP_CONCAT(column_name ORDER BY seq_in_index) "
               "FROM information_schema.statistics WHERE table_schema=%s AND index_name<>'PRIMARY' "
               "GROUP BY table_name, index_name ORDER BY table_name, index_name", (db,)):
        print(f"  {r[0]}.{r[1]} ({r[2]})")


def _fetch(conn, sql, args=()):
    with conn.cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def main():
    db = os.getenv("DB_NAME") or (load_dotenv(ROOT / ".env") and os.getenv("DB_NAME", "fraud_detection"))
    conn = wait_for_mysql()
    version = _fetch(conn, "SELECT VERSION()")[0][0]
    port = os.getenv("DB_PORT")
    print(f"MySQL accepting connections on 127.0.0.1:{port}. SELECT VERSION() -> {version}")
    dbs = [r[0] for r in _fetch(conn, "SHOW DATABASES")]
    print(f"Database '{db}' exists: {db in dbs}")
    if db not in dbs:
        raise SystemExit("Database missing; check the container's MYSQL_DATABASE setting")
    conn.select_db(db)
    if "--schema" in sys.argv:
        run_schema(conn)
        verify(conn, db)
    conn.close()


if __name__ == "__main__":
    main()
