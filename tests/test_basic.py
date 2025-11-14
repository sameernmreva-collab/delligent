import csv
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

DATA_DIR = Path("data")
DB_PATH = DATA_DIR / "ecommerce.sqlite3"


def run_script(args):
    subprocess.run([sys.executable, *args], check=True)


def clean_data_dir():
    if DATA_DIR.exists():
        shutil.rmtree(DATA_DIR)
    DATA_DIR.mkdir()


def test_full_pipeline(tmp_path):
    clean_data_dir()
    run_script(["scripts/generate_data.py", "--rows", "10"])

    required = ["customers.csv", "products.csv", "orders.csv", "order_items.csv", "reviews.csv"]
    for filename in required:
        path = DATA_DIR / filename
        assert path.exists(), f"Missing {path}"
        assert path.stat().st_size > 0

    run_script(["scripts/ingest_sqlite.py", "--db", str(DB_PATH)])
    assert DB_PATH.exists()

    with sqlite3.connect(DB_PATH) as conn:
        counts = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                  for table in ["customers", "products", "orders", "order_items"]}
    assert counts["orders"] == 10
    assert counts["order_items"] >= counts["orders"]

    run_script(["scripts/queries.py", "--db", str(DB_PATH)])

    customer_csv = DATA_DIR / "customer_aggregates.csv"
    product_csv = DATA_DIR / "product_performance.csv"
    for path in (customer_csv, product_csv):
        assert path.exists()
        with path.open() as fh:
            reader = csv.reader(fh)
            header = next(reader)
            assert len(header) > 0
