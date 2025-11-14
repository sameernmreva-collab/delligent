"""Run analytical queries against the ecommerce SQLite database."""
from __future__ import annotations

import argparse
import csv
import sqlite3
from pathlib import Path
from typing import List, Sequence, Tuple

DATA_DIR = Path("data")
DEFAULT_DB = DATA_DIR / "ecommerce.sqlite3"

CUSTOMER_SQL = """
-- customer_aggregates
SELECT
  c.customer_id,
  c.name,
  c.email,
  COUNT(DISTINCT o.order_id) AS num_orders,
  COALESCE(SUM(oi.quantity * oi.item_price), 0) AS total_spent,
  CASE WHEN COUNT(DISTINCT o.order_id) = 0 THEN 0 ELSE ROUND(COALESCE(SUM(oi.quantity * oi.item_price),0) * 1.0 / COUNT(DISTINCT o.order_id), 2) END AS avg_order_value,
  (SELECT p.category
   FROM order_items oi2
   JOIN orders o2 ON o2.order_id = oi2.order_id
   JOIN products p ON p.product_id = oi2.product_id
   WHERE o2.customer_id = c.customer_id
   GROUP BY p.category
   ORDER BY SUM(oi2.quantity) DESC
   LIMIT 1) AS most_purchased_category,
  MAX(o.order_date) AS last_order_date
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.customer_id
LEFT JOIN order_items oi ON oi.order_id = o.order_id
GROUP BY c.customer_id, c.name, c.email
ORDER BY total_spent DESC;
"""

PRODUCT_SQL = """
SELECT
  p.product_id,
  p.name,
  p.category,
  COALESCE(SUM(oi.quantity), 0) AS units_sold,
  COALESCE(SUM(oi.quantity * oi.item_price), 0) AS revenue,
  ROUND(COALESCE(AVG(r.rating), 0), 2) AS avg_rating,
  COUNT(DISTINCT r.review_id) AS review_count
FROM products p
LEFT JOIN order_items oi ON oi.product_id = p.product_id
LEFT JOIN reviews r ON r.product_id = p.product_id
GROUP BY p.product_id, p.name, p.category
ORDER BY revenue DESC;
"""


class QueryRunner:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def execute(self, sql: str) -> Tuple[List[str], List[Sequence]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(sql)
            headers = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
            return headers, rows


def write_csv(path: Path, headers: List[str], rows: List[Sequence]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        for row in rows:
            writer.writerow(list(row))
    return len(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run ecommerce analytics queries")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite database path")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    runner = QueryRunner(args.db)

    customer_headers, customer_rows = runner.execute(CUSTOMER_SQL)
    product_headers, product_rows = runner.execute(PRODUCT_SQL)

    customer_path = DATA_DIR / "customer_aggregates.csv"
    product_path = DATA_DIR / "product_performance.csv"

    customer_count = write_csv(customer_path, customer_headers, customer_rows)
    product_count = write_csv(product_path, product_headers, product_rows)

    print(f"Wrote {customer_count} rows to {customer_path}")
    print(f"Wrote {product_count} rows to {product_path}")


if __name__ == "__main__":
    main()
