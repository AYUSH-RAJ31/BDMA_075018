#!/usr/bin/env python3
"""
Generate a synthetic e-commerce order dataset for BDMA Assignment 2.

The data is fully synthetic. It is NOT a sample of any real company's orders.
Generation rules are documented in data/README.md and in the manifest file this
script writes next to the raw data.

Confirmed defects are injected on purpose so that the cleaning log has real
findings to report (duplicates, category/state variants, invalid values, broken
product references, inconsistent date formats and corrupted payment totals).

Run:  python scripts/generate_data.py
"""

import json
import random
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

SEED = 20241213
N_ORDERS = 12_000
N_CUSTOMERS = 3_200
START = date(2024, 1, 1)
END = date(2024, 12, 30)

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

rng = random.Random(SEED)

# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------

CATEGORY_PRICE = {
    "electronics": (300, 2500),
    "furniture": (400, 3000),
    "sports": (80, 900),
    "beauty": (40, 400),
    "toys": (60, 500),
    "fashion": (50, 600),
    "home_garden": (80, 800),
    "auto": (100, 1200),
}
CATEGORY_WEIGHTS = {
    "electronics": 18,
    "furniture": 9,
    "sports": 11,
    "beauty": 14,
    "toys": 10,
    "fashion": 17,
    "home_garden": 13,
    "auto": 8,
}

STATE_WEIGHTS = {
    "SP": 32, "RJ": 13, "MG": 11, "RS": 7, "PR": 6,
    "SC": 5, "BA": 5, "DF": 4, "GO": 3, "PE": 3,
    "CE": 3, "PA": 2.5, "ES": 2, "MT": 1.5, "AM": 1,
}
STATE_LATE_FACTOR = {
    "SP": 0.85, "RJ": 1.00, "MG": 0.95, "RS": 0.90, "PR": 0.90,
    "SC": 0.85, "BA": 1.20, "DF": 0.85, "GO": 1.05, "PE": 1.35,
    "CE": 1.45, "PA": 1.60, "ES": 1.00, "MT": 1.25, "AM": 1.70,
}
STATE_CITIES = {
    "SP": ["Sao Paulo", "Campinas", "Santos"],
    "RJ": ["Rio de Janeiro", "Niteroi"],
    "MG": ["Belo Horizonte", "Uberlandia"],
    "RS": ["Porto Alegre", "Caxias do Sul"],
    "PR": ["Curitiba", "Londrina"],
    "SC": ["Florianopolis", "Joinville"],
    "BA": ["Salvador", "Feira de Santana"],
    "DF": ["Brasilia"],
    "GO": ["Goiania"],
    "PE": ["Recife", "Olinda"],
    "CE": ["Fortaleza"],
    "PA": ["Belem"],
    "ES": ["Vitoria"],
    "MT": ["Cuiaba"],
    "AM": ["Manaus"],
}
PAYMENT_WEIGHTS = {
    "credit_card": 55,
    "boleto": 22,
    "voucher": 8,
    "debit_card": 15,
}
INSTALLMENT_WEIGHTS = {
    1: 55, 2: 15, 3: 11, 4: 6, 5: 4, 6: 4, 7: 2, 8: 2, 10: 1,
}


def weighted_choice(mapping):
    return rng.choices(list(mapping), weights=list(mapping.values()))[0]


def round2(value):
    return round(float(value) + 1e-9, 2)


def cancellation_probability(installments, payment_type):
    if installments == 1:
        base = 0.045
    elif installments <= 3:
        base = 0.065
    elif installments <= 6:
        base = 0.095
    else:
        base = 0.13
    type_factor = {
        "credit_card": 1.00,
        "boleto": 1.25,
        "voucher": 0.80,
        "debit_card": 0.70,
    }[payment_type]
    return min(base * type_factor, 0.35)


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

products = []
product_by_category = {}
p = 1
for category in CATEGORY_PRICE:
    low, high = CATEGORY_PRICE[category]
    ids = []
    for k in range(1, 21):
        product_id = f"P{p:04d}"
        p += 1
        products.append({
            "product_id": product_id,
            "name": f"{category.replace('_', ' ').title()} Product {k:02d}",
            "category": category,
            "list_price": round2(rng.uniform(low, high)),
            "weight_g": rng.randrange(200, 15000, 50),
            "active": rng.random() > 0.05,
        })
        ids.append(product_id)
    product_by_category[category] = ids

product_ids = {prod["product_id"]: prod for prod in products}
PRODUCT_CONTAMINATION_RATE = 25  # number of products with category variants


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------

customers = []
for c in range(1, N_CUSTOMERS + 1):
    state = weighted_choice(STATE_WEIGHTS)
    customers.append({
        "customer_id": f"CUST-{c:05d}",
        "state": state,
        "city": rng.choice(STATE_CITIES[state]),
    })


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

orders = []
span_days = (END - START).days

for i in range(1, N_ORDERS + 1):
    order_id = f"ORD-2024-{i:06d}"
    customer = rng.choice(customers)
    order_date = START + timedelta(days=rng.randrange(span_days + 1))

    # Payment is generated before status because installment band drives the
    # cancellation probability in this synthetic process.
    payment_type = weighted_choice(PAYMENT_WEIGHTS)
    if payment_type == "credit_card":
        installments = weighted_choice(INSTALLMENT_WEIGHTS)
    else:
        installments = 1

    n_items = rng.choices([1, 2, 3], weights=[60, 27, 13])[0]
    items = []
    for _ in range(n_items):
        category = weighted_choice(CATEGORY_WEIGHTS)
        product = product_ids[rng.choice(product_by_category[category])]
        quantity = rng.choices([1, 2, 3], weights=[70, 22, 8])[0]
        unit_price = round2(product["list_price"] * rng.uniform(0.85, 1.15))
        freight = round2(rng.uniform(15, 90))
        items.append({
            "product_id": product["product_id"],
            "category": category,
            "quantity": quantity,
            "unit_price": unit_price,
            "freight": freight,
        })

    payment_total = round2(sum(
        item["quantity"] * item["unit_price"] + item["freight"] for item in items
    ))

    if order_date >= date(2024, 12, 15):
        status = rng.choices(
            ["shipped", "processing", "cancelled", "unavailable"],
            weights=[45, 40, 10, 5],
        )[0]
    else:
        p_cancel = cancellation_probability(installments, payment_type)
        p_unavailable = 0.030
        p_shipped = 0.055
        p_processing = 0.050
        p_delivered = 1 - (p_cancel + p_unavailable + p_shipped + p_processing)
        status = rng.choices(
            ["delivered", "cancelled", "unavailable", "shipped", "processing"],
            weights=[p_delivered * 100, p_cancel * 100,
                     p_unavailable * 100, p_shipped * 100, p_processing * 100],
        )[0]

    estimated_date = order_date + timedelta(days=rng.randint(3, 12))
    delivered_date = None
    is_late = False
    if status == "delivered":
        p_late = min(0.60, 0.22 * STATE_LATE_FACTOR[customer["state"]])
        if rng.random() < p_late:
            delay = rng.choices(
                [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 18],
                weights=[28, 20, 15, 11, 8, 6, 4, 3, 2, 2, 1],
            )[0]
            is_late = True
        else:
            delay = -rng.randint(0, 3)
        delivered_date = estimated_date + timedelta(days=delay)

    review_score = None
    if status == "delivered":
        if rng.random() < 0.82:
            if is_late:
                review_score = rng.choices([1, 2, 3, 4, 5], weights=[18, 16, 24, 22, 20])[0]
            else:
                review_score = rng.choices([1, 2, 3, 4, 5], weights=[4, 5, 10, 27, 54])[0]
    elif status == "cancelled" and rng.random() < 0.10:
        review_score = rng.choices([1, 2, 3, 4, 5], weights=[30, 25, 20, 15, 10])[0]

    orders.append({
        "order_id": order_id,
        "customer": {
            "customer_id": customer["customer_id"],
            "state": customer["state"],
            "city": customer["city"],
        },
        "order_date": order_date.isoformat(),
        "estimated_date": estimated_date.isoformat(),
        "delivered_date": delivered_date.isoformat() if delivered_date else None,
        "status": status,
        "items": items,
        "payment": {
            "type": payment_type,
            "installments": installments,
            "total": payment_total,
        },
        "review_score": review_score,
        "quality_flags": [],
    })

assert len({o["order_id"] for o in orders}) == N_ORDERS

# ---------------------------------------------------------------------------
# Inject confirmed data-quality defects (documented in the manifest)
# ---------------------------------------------------------------------------

injected = {}


def pick(k, pool=None):
    return rng.sample(pool if pool is not None else list(range(N_ORDERS)), k)


def bump(name, k):
    injected[name] = injected.get(name, 0) + k


# 1. Status whitespace / casing
for idx in pick(100):
    orders[idx]["status"] = rng.choice(
        [orders[idx]["status"] + "  ", " " + orders[idx]["status"]]
    )
bump("status_whitespace", 100)

# 2. Order id whitespace
for idx in pick(80):
    oid = orders[idx]["order_id"].strip()
    orders[idx]["order_id"] = (" " + oid) if rng.random() < 0.5 else (oid + "  ")
bump("order_id_whitespace", 80)

# 3. State variants
STATE_VARIANTS = {
    "SP": ["Sao Paulo", "sao paulo", " S P ", "SP "],
    "RJ": ["Rio de Janeiro", "rio de janeiro", "RJ "],
    "MG": ["Minas Gerais", "mg", "MG "],
    "RS": ["Rio Grande do Sul", "RS "],
    "BA": ["Bahia", "BA "],
    "PE": ["Pernambuco", "pe"],
    "CE": ["Ceara", "ce"],
    "PA": ["Para", "pa"],
    "DF": ["Distrito Federal", "df"],
}
for idx in pick(200):
    state = orders[idx]["customer"]["state"]
    if state in STATE_VARIANTS:
        orders[idx]["customer"]["state"] = rng.choice(STATE_VARIANTS[state])
bump("state_variants", 200)

# 4. Date format variants (DD/MM/YYYY)
date_fmt_idx = pick(120)
for idx in date_fmt_idx:
    d = date.fromisoformat(orders[idx]["order_date"])
    orders[idx]["order_date"] = d.strftime("%d/%m/%Y")
bump("order_date_dd_mm_yyyy", 120)

delivered_idx = [i for i, o in enumerate(orders) if o["status"] == "delivered"]
for idx in rng.sample(delivered_idx, 30):
    d = date.fromisoformat(orders[idx]["delivered_date"])
    orders[idx]["delivered_date"] = d.strftime("%d/%m/%Y")
bump("delivered_date_dd_mm_yyyy", 30)

# 5. Category casing variants in items and products
CATEGORY_VARIANTS = {
    "electronics": ["Electronics", "electronics ", "elecronics"],
    "home_garden": ["Home & Garden", "home_garden ", "Home_Garden"],
    "fashion": ["Fashion", "fashion ", "Fashon"],
    "sports": ["Sports", "sports "],
    "beauty": ["Beauty", "beauty "],
    "toys": ["Toys", "toys "],
    "furniture": ["Furniture", "furniture "],
    "auto": ["Auto", "auto "],
}
item_slots = [(i, j) for i, o in enumerate(orders) for j in range(len(o["items"]))]
for i, j in rng.sample(item_slots, 250):
    cat = orders[i]["items"][j]["category"]
    if cat in CATEGORY_VARIANTS:
        orders[i]["items"][j]["category"] = rng.choice(CATEGORY_VARIANTS[cat])
bump("item_category_variants", 250)

for idx in rng.sample(range(len(products)), PRODUCT_CONTAMINATION_RATE):
    cat = products[idx]["category"]
    if cat in CATEGORY_VARIANTS:
        products[idx]["category"] = rng.choice(CATEGORY_VARIANTS[cat])
bump("product_category_variants", PRODUCT_CONTAMINATION_RATE)

# 6. Missing item category
for i, j in rng.sample(item_slots, 12):
    orders[i]["items"][j]["category"] = None
bump("missing_item_category", 12)

# 7. Invalid quantity
for idx in pick(30):
    j = rng.randrange(len(orders[idx]["items"]))
    orders[idx]["items"][j]["quantity"] = rng.choice([0, -1, -2])
bump("invalid_quantity", 30)

# 8. Negative unit price
for idx in pick(20):
    j = rng.randrange(len(orders[idx]["items"]))
    orders[idx]["items"][j]["unit_price"] = -abs(orders[idx]["items"][j]["unit_price"])
bump("negative_unit_price", 20)

# 9. Broken product references
for i, j in rng.sample(item_slots, 15):
    orders[i]["items"][j]["product_id"] = "P9999"
bump("broken_product_reference", 15)

# 10. Delivered before ordered
def parse_any_date(value):
    if "/" in value:
        day, month, year = value.split("/")
        return date(int(year), int(month), int(day))
    return date.fromisoformat(value)


candidates = [i for i in delivered_idx if orders[i]["delivered_date"]]
for idx in rng.sample(candidates, 20):
    ordered = parse_any_date(orders[idx]["order_date"])
    orders[idx]["delivered_date"] = (
        ordered - timedelta(days=rng.randint(1, 5))
    ).isoformat()
bump("delivered_before_order", 20)

# 11. Review score out of range
review_idx = [i for i, o in enumerate(orders) if o["review_score"] is not None]
for idx in rng.sample(review_idx, 15):
    orders[idx]["review_score"] = rng.choice([0, 6])
bump("review_score_out_of_range", 15)

# 12. Zero installments
for idx in pick(18):
    orders[idx]["payment"]["installments"] = 0
bump("zero_installments", 18)

# 13. Missing estimated date on delivered orders
for idx in rng.sample(delivered_idx, 30):
    orders[idx]["estimated_date"] = None
bump("missing_estimated_date", 30)

# 14. Delivered status with no delivered date
for idx in rng.sample(delivered_idx, 20):
    orders[idx]["delivered_date"] = None
bump("missing_delivered_date", 20)

# 15. Payment total does not match item arithmetic
for idx in pick(50):
    delta = rng.choice([-1, 1]) * rng.uniform(5, 60)
    orders[idx]["payment"]["total"] = round2(orders[idx]["payment"]["total"] + delta)
bump("payment_total_mismatch", 50)

# 16. Exact duplicate documents (same order_id and same content)
dup_sources = rng.sample(orders, 150)
raw_orders = orders + [deepcopy(o) for o in dup_sources]
rng.shuffle(raw_orders)
bump("duplicate_documents", 150)

manifest = {
    "dataset": "synthetic e-commerce orders",
    "seed": SEED,
    "generated_at": "2024-12-31",
    "period": "2024-01-01 to 2024-12-30",
    "records": {
        "orders_raw_documents": len(raw_orders),
        "orders_unique_intended": N_ORDERS,
        "products_documents": len(products),
        "customers_in_pool": N_CUSTOMERS,
    },
    "generation_rules": {
        "order_id": "ORD-2024-NNNNNN, sequential",
        "order_date": "uniform over 2024-01-01..2024-12-30",
        "status": "delivered/cancelled/unavailable/shipped/processing; orders after 2024-12-15 cannot be delivered",
        "delivery": "estimated = order + 3..12 days; ~22% base late probability scaled by state factor (1.7 north, 0.85 southeast)",
        "review_score": "1..5, lower distribution when late; ~18% missing on delivered orders",
        "items": "1..3 per order, product sampled from 8 categories, quantity 1..3, price = list price x 0.85..1.15",
        "payment": "type weighted credit_card 55, boleto 22, voucher 8, debit_card 15; installments 1..10 on credit card only",
        "cancellation": "probability rises with installment band (4.5% -> 13%) and varies by payment type",
        "payment_total": "sum(quantity * unit_price + freight)",
    },
    "injected_defects": injected,
    "note": "Counts above are the number of records deliberately touched. Observed counts after cleaning may differ where one record was touched twice.",
}
(RAW_DIR / "_generation_manifest.json").write_text(
    json.dumps(manifest, indent=2), encoding="utf-8"
)
(RAW_DIR / "orders_raw.json").write_text(
    json.dumps(raw_orders, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
)
(RAW_DIR / "products_raw.json").write_text(
    json.dumps(products, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
)

print(f"raw orders: {len(raw_orders)} documents")
print(f"raw products: {len(products)} documents")
print(f"injected defects: {sum(injected.values())} record touches")
