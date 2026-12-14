"""Regenerate the synthetic database atomically from deterministic fixture data."""

import sqlite3
import tempfile
from pathlib import Path

DATABASE = Path(__file__).resolve().parents[1] / "data" / "enterprise_ops.db"


def seed(path: Path = DATABASE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        staging = Path(directory) / path.name
        connection = sqlite3.connect(staging)
        try:
            with connection:
                connection.executescript("""
                    PRAGMA foreign_keys = ON;
                    CREATE TABLE customers (
                        customer_id INTEGER PRIMARY KEY, company_name TEXT NOT NULL, city TEXT NOT NULL
                    );
                    CREATE TABLE products (
                        sku TEXT PRIMARY KEY, product_name TEXT NOT NULL, unit_price_cents INTEGER NOT NULL
                    );
                    CREATE TABLE inventory (
                        warehouse_city TEXT NOT NULL, sku TEXT NOT NULL REFERENCES products(sku),
                        available_quantity INTEGER NOT NULL CHECK (available_quantity >= 0),
                        PRIMARY KEY (warehouse_city, sku)
                    );
                    CREATE TABLE orders (
                        order_id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
                        sku TEXT NOT NULL REFERENCES products(sku), quantity INTEGER NOT NULL CHECK (quantity > 0),
                        order_value_cents INTEGER NOT NULL, currency TEXT NOT NULL,
                        shipping_insurance_rate REAL NOT NULL, dispatch_city TEXT NOT NULL
                    );
                """)
                customers = [
                    (1, "Rainier Industrial", "Seattle"), (2, "Sound Marine", "Tacoma"),
                    (3, "Cascade Field Supply", "Portland"), (4, "Front Range Labs", "Denver"),
                    (5, "East Bay Fabrication", "Oakland"), (6, "Lake Union Works", "Seattle"),
                ]
                products = [
                    ("SKU-90210", "Rugged telemetry module", 25000),
                    ("SKU-11001", "Temperature logger", 8500),
                    ("SKU-21004", "Weatherproof enclosure", 12500),
                    ("SKU-31008", "Pallet tracking tag", 4000),
                    ("SKU-41009", "Industrial gateway", 42000),
                    ("SKU-51002", "Shielded cable assembly", 6500),
                ]
                cities = ("Seattle", "Portland", "Denver")
                connection.executemany("INSERT INTO customers VALUES (?, ?, ?)", customers)
                connection.executemany("INSERT INTO products VALUES (?, ?, ?)", products)
                connection.executemany(
                    "INSERT INTO inventory VALUES (?, ?, ?)",
                    [(city, sku, 45 + city_index * 17 + product_index * 4)
                     for city_index, city in enumerate(cities)
                     for product_index, (sku, _, _) in enumerate(products)],
                )
                connection.executemany(
                    "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [(4492 + index, 1 + index % len(customers), sku, 24 + index,
                      price * (24 + index), "USD", 0.035, cities[index % len(cities)])
                     for index, (sku, _, price) in enumerate(products)],
                )
        finally:
            connection.close()
        staging.replace(path)


if __name__ == "__main__":
    seed()
