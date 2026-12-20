#!/usr/bin/env python3
"""Load the cleaned JSON into MongoDB using the official Python driver.

This is the loader used to produce outputs/. The README also documents the
equivalent mongoimport commands for a marker who prefers the standard tools.

Run:  python scripts/load_data.py
Env:  MONGO_URI (default mongodb://127.0.0.1:27017)
      MONGO_DB  (default bdma_a2)
"""

import json
import os
from pathlib import Path

from pymongo import ASCENDING, MongoClient

from env_utils import load_env

load_env()

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
URI = os.environ.get("MONGO_URI", "mongodb://127.0.0.1:27017")
DB_NAME = os.environ.get("MONGO_DB", "bdma_a2")


def main():
    client = MongoClient(URI, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client[DB_NAME]

    orders = json.loads((CLEAN / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((CLEAN / "products.json").read_text(encoding="utf-8"))

    db.orders.drop()
    db.products.drop()
    db.orders.insert_many(orders, ordered=False)
    db.products.insert_many(products, ordered=False)

    db.orders.create_index([("order_id", ASCENDING)], unique=True, name="uniq_order_id")
    db.orders.create_index([("status", ASCENDING)], name="status_1")
    db.orders.create_index([("customer.state", ASCENDING)], name="state_1")
    db.orders.create_index(
        [("payment.type", ASCENDING), ("payment.installments", ASCENDING)],
        name="payment_type_installments_1",
    )
    db.products.create_index([("product_id", ASCENDING)], unique=True, name="uniq_product_id")

    print(f"database      : {DB_NAME}")
    print(f"orders loaded : {db.orders.count_documents({}):,}")
    print(f"products      : {db.products.count_documents({}):,}")
    print(f"json orders   : {len(orders):,}")
    print(f"json products : {len(products):,}")
    assert db.orders.count_documents({}) == len(orders)
    assert db.products.count_documents({}) == len(products)
    client.close()


if __name__ == "__main__":
    main()
