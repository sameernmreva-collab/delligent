"""Ingest generated CSVs into a SQLite database with strict integrity checks."""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

DATA_DIR = Path("data")
SCHEMA_PATH = Path("sql/schema.sql")
DEFAULT_DB = DATA_DIR / "ecommerce.sqlite3"

FALLBACK_SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS customers (
    customer_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    signup_date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price REAL NOT NULL,
    stock INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_date TEXT NOT NULL,
    total_amount REAL NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    item_price REAL NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS reviews (
    review_id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    review_text TEXT,
    review_date TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);
"""

TABLE_COLUMNS: Dict[str, Tuple[str, ...]] = {
    "customers": ("customer_id", "name", "email", "signup_date"),
    "products": ("product_id", "name", "category", "price", "stock"),
    "orders": ("order_id", "customer_id", "order_date", "total_amount"),
    "order_items": ("order_item_id", "order_id", "product_id", "quantity", "item_price"),
    "reviews": ("review_id", "product_id", "customer_id", "rating", "review_text", "review_date"),
}

COLUMN_CASTERS: Dict[str, Dict[str, callable]] = {
    "customers": {
        "customer_id": int,
        "name": str,
        "email": str,
        "signup_date": str,
    },
    "products": {
        "product_id": int,
        "name": str,
        "category": str,
        "price": float,
        "stock": int,
    },
    "orders": {
        "order_id": int,
        "customer_id": int,
        "order_date": str,
        "total_amount": float,
    },
    "order_items": {
        "order_item_id": int,
        "order_id": int,
        "product_id": int,
        "quantity": int,
        "item_price": float,
    },
    "reviews": {
        "review_id": int,
        "product_id": int,
        "customer_id": int,
        "rating": int,
        "review_text": str,
        "review_date": str,
    },
}

INDEX_QUERIES = [
    "CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id);",
    "CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id);",
    "CREATE INDEX IF NOT EXISTS idx_order_items_product_id ON order_items(product_id);",
    "CREATE INDEX IF NOT EXISTS idx_reviews_product_id ON reviews(product_id);",
    "CREATE INDEX IF NOT EXISTS idx_reviews_customer_id ON reviews(customer_id);",
]

FK_CHECKS = [
    (
        "orders",
        """
        SELECT o.order_id, o.customer_id
        FROM orders o
        LEFT JOIN customers c ON c.customer_id = o.customer_id
        WHERE c.customer_id IS NULL;
        """,
    ),
    (
        "order_items_orders",
        """
        SELECT oi.order_item_id, oi.order_id
        FROM order_items oi
        LEFT JOIN orders o ON o.order_id = oi.order_id
        WHERE o.order_id IS NULL;
        """,
    ),
    (
        "order_items_products",
        """
        SELECT oi.order_item_id, oi.product_id
        FROM order_items oi
        LEFT JOIN products p ON p.product_id = oi.product_id
        WHERE p.product_id IS NULL;
        """,
    ),
    (
        "reviews_products",
        """
        SELECT r.review_id, r.product_id
        FROM reviews r
        LEFT JOIN products p ON p.product_id = r.product_id
        WHERE p.product_id IS NULL;
        """,
    ),
    (
        "reviews_customers",
        """
        SELECT r.review_id, r.customer_id
        FROM reviews r
        LEFT JOIN customers c ON c.customer_id = r.customer_id
        WHERE c.customer_id IS NULL;
        """,
    ),
]


def read_csv(table: str) -> List[Dict[str, str]]:
    path = DATA_DIR / f"{table}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing CSV file: {path}")
    with path.open("r", newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        return list(reader)


def cast_row(table: str, row: Dict[str, str]) -> Tuple:
    casters = COLUMN_CASTERS[table]
    ordered = []
    for column in TABLE_COLUMNS[table]:
        value = row[column]
        if value == "" or value is None:
            ordered.append(None)
        else:
            ordered.append(casters[column](value))
    return tuple(ordered)


def load_schema(cursor: sqlite3.Cursor) -> None:
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8") if SCHEMA_PATH.exists() else ""
    if not schema_sql.strip():
        schema_sql = FALLBACK_SCHEMA
    cursor.executescript(schema_sql)
    for query in INDEX_QUERIES:
        cursor.execute(query)


def insert_table(cursor: sqlite3.Cursor, table: str, rows: Iterable[Dict[str, str]]) -> int:
    columns = TABLE_COLUMNS[table]
    placeholders = ", ".join(["?"] * len(columns))
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    casted = [cast_row(table, row) for row in rows]
    if not casted:
        return 0
    cursor.executemany(sql, casted)
    return len(casted)


def validate_foreign_keys(cursor: sqlite3.Cursor) -> None:
    for check_name, query in FK_CHECKS:
        violations = cursor.execute(query).fetchall()
        if violations:
            raise RuntimeError(
                f"Foreign key violation in {check_name}: offending rows -> {violations[:10]}"
            )


def summarize(cursor: sqlite3.Cursor) -> None:
    for table in TABLE_COLUMNS:
        count = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {count} rows")


def ingest(db_path: Path) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        cursor = conn.cursor()
        load_schema(cursor)
        csv_rows = {table: read_csv(table) for table in TABLE_COLUMNS}
        inserted = {}
        try:
            conn.execute("BEGIN;")
            for table, rows in csv_rows.items():
                inserted[table] = insert_table(cursor, table, rows)
            validate_foreign_keys(cursor)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        for table, count in inserted.items():
            print(f"Inserted {count} rows into {table}.")
        summarize(cursor)
    except sqlite3.IntegrityError as exc:
        print(f"Integrity error during ingestion: {exc}", file=sys.stderr)
        raise SystemExit(1)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
    finally:
        conn.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest CSV data into SQLite")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite database path")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    ingest(args.db)


if __name__ == "__main__":
    main()
