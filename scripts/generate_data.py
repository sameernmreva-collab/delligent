"""Generate deterministic synthetic e-commerce CSV datasets.

Usage:
    python scripts/generate_data.py --rows 500
"""
from __future__ import annotations

import argparse
import csv
import random
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List

from faker import Faker

DATA_DIR = Path("data")
DEFAULT_ROWS = 500
RANDOM_SEED = 42


def _iso(dt: date) -> str:
    return dt.isoformat()


def build_customers(fake: Faker, approx_orders: int) -> List[Dict[str, str]]:
    target = max(50, approx_orders // 2)
    customers: List[Dict[str, str]] = []
    for customer_id in range(1, target + 1):
        signup_date = fake.date_between(start_date="-2y", end_date="-30d")
        customers.append(
            {
                "customer_id": customer_id,
                "name": fake.name(),
                "email": f"customer{customer_id}@example.com",
                "signup_date": _iso(signup_date),
            }
        )
    return customers


def build_products(fake: Faker, approx_orders: int) -> List[Dict[str, str]]:
    target = max(50, approx_orders // 5)
    categories = [
        "Electronics",
        "Home",
        "Outdoors",
        "Fitness",
        "Toys",
        "Beauty",
        "Clothing",
    ]
    products: List[Dict[str, str]] = []
    for product_id in range(1, target + 1):
        category = random.choice(categories)
        price = round(random.uniform(5.0, 500.0), 2)
        products.append(
            {
                "product_id": product_id,
                "name": f"{category} Item {product_id}",
                "category": category,
                "price": price,
                "stock": random.randint(0, 500),
            }
        )
    return products


def build_orders(
    fake: Faker,
    customers: List[Dict[str, str]],
    products: List[Dict[str, str]],
    approx_orders: int,
) -> Dict[str, List[Dict[str, str]]]:
    orders: List[Dict[str, str]] = []
    order_items: List[Dict[str, str]] = []
    order_item_id = 1
    for order_id in range(1, approx_orders + 1):
        customer = random.choice(customers)
        signup_date = datetime.fromisoformat(customer["signup_date"]).date()
        order_date = fake.date_between(start_date=signup_date, end_date="today")
        num_items = random.randint(1, 5)
        product_choices = random.sample(products, k=min(num_items, len(products)))
        total_amount = 0.0
        for product in product_choices:
            quantity = random.randint(1, 3)
            item_price = float(product["price"])
            total_amount += quantity * item_price
            order_items.append(
                {
                    "order_item_id": order_item_id,
                    "order_id": order_id,
                    "product_id": product["product_id"],
                    "quantity": quantity,
                    "item_price": round(item_price, 2),
                }
            )
            order_item_id += 1
        orders.append(
            {
                "order_id": order_id,
                "customer_id": customer["customer_id"],
                "order_date": _iso(order_date),
                "total_amount": round(total_amount, 2),
            }
        )
    return {"orders": orders, "order_items": order_items}


def build_reviews(
    fake: Faker,
    customers: List[Dict[str, str]],
    products: List[Dict[str, str]],
) -> List[Dict[str, str]]:
    reviews: List[Dict[str, str]] = []
    review_id = 1
    for product in products:
        if random.random() < 0.5:
            reviewers = random.sample(customers, k=min(random.randint(1, 5), len(customers)))
            for customer in reviewers:
                signup_date = datetime.fromisoformat(customer["signup_date"]).date()
                review_date = fake.date_between(start_date=signup_date, end_date="today")
                reviews.append(
                    {
                        "review_id": review_id,
                        "product_id": product["product_id"],
                        "customer_id": customer["customer_id"],
                        "rating": random.randint(1, 5),
                        "review_text": fake.sentence(nb_words=12),
                        "review_date": _iso(review_date),
                    }
                )
                review_id += 1
    return reviews


def write_csv(filename: Path, rows: List[Dict[str, str]]) -> None:
    if not rows:
        return
    filename.parent.mkdir(parents=True, exist_ok=True)
    with filename.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic ecommerce CSV data")
    parser.add_argument("--rows", type=int, default=DEFAULT_ROWS, help="Approximate number of orders to create")
    args = parser.parse_args()

    random.seed(RANDOM_SEED)
    fake = Faker()
    fake.seed_instance(RANDOM_SEED)

    customers = build_customers(fake, args.rows)
    products = build_products(fake, args.rows)
    order_payload = build_orders(fake, customers, products, args.rows)
    reviews = build_reviews(fake, customers, products)

    datasets = {
        "customers.csv": customers,
        "products.csv": products,
        "orders.csv": order_payload["orders"],
        "order_items.csv": order_payload["order_items"],
        "reviews.csv": reviews,
    }

    for name, rows in datasets.items():
        write_csv(DATA_DIR / name, rows)

    print(f"Generated {len(customers)} customers, {len(products)} products, {len(order_payload['orders'])} orders, "
          f"{len(order_payload['order_items'])} order items, {len(reviews)} reviews.")


if __name__ == "__main__":
    main()
