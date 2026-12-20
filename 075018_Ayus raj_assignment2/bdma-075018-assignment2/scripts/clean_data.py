#!/usr/bin/env python3
"""
Clean and validate the raw synthetic e-commerce data for BDMA Assignment 2.

Inputs : data/raw/orders_raw.json, data/raw/products_raw.json
Outputs: data/clean/orders.json, data/clean/products.json,
         data/clean/_clean_summary.json, cleaning_log.md

Every change is counted and written to cleaning_log.md. The script never
invents findings: if a check has zero matches, it reports zero.
Run:  python scripts/clean_data.py
"""

import json
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)

ALLOWED_STATUS = ["delivered", "cancelled", "unavailable", "shipped", "processing"]
STATUS_MAP = {s: s for s in ALLOWED_STATUS}
PAYMENT_TYPES = ["credit_card", "boleto", "voucher", "debit_card"]
STATE_CODES = ["SP", "RJ", "MG", "RS", "PR", "SC", "BA", "DF", "GO",
               "PE", "CE", "PA", "ES", "MT", "AM"]
STATE_ALIASES = {
    "sao paulo": "SP", "s p": "SP", "sao paulo sp": "SP",
    "rio de janeiro": "RJ",
    "minas gerais": "MG",
    "rio grande do sul": "RS",
    "bahia": "BA",
    "distrito federal": "DF",
    "pernambuco": "PE",
    "ceara": "CE",
    "para": "PA",
}
CATEGORY_CANONICAL = ["electronics", "furniture", "sports", "beauty",
                      "toys", "fashion", "home_garden", "auto"]
CATEGORY_ALIASES = {
    "electronics": "electronics", "elecronics": "electronics",
    "furniture": "furniture",
    "sports": "sports",
    "beauty": "beauty",
    "toys": "toys",
    "fashion": "fashion", "fashon": "fashion",
    "home_garden": "home_garden", "home_and_garden": "home_garden",
    "auto": "auto",
}


def round2(value):
    return round(float(value) + 1e-9, 2)


def norm_space(value):
    return " ".join(str(value).strip().split())


def normalise_state(value):
    if value is None:
        return None
    key = norm_space(value).lower()
    if not key:
        return None
    compact = key.replace(" ", "").replace(".", "")
    if compact.upper() in STATE_CODES:
        return compact.upper()
    return STATE_ALIASES.get(key)


def normalise_category(value):
    if value is None:
        return None
    key = norm_space(value).lower().replace("&", "and")
    key = key.replace("-", "_").replace(" ", "_")
    while "__" in key:
        key = key.replace("__", "_")
    return CATEGORY_ALIASES.get(key)


def parse_date(value):
    """Return (iso_date, was_dd_mm_yyyy). None when unparseable/absent."""
    if value is None:
        return None, False
    text = str(value).strip()
    if not text:
        return None, False
    if "/" in text:
        try:
            day, month, year = text.split("/")
            return date(int(year), int(month), int(day)).isoformat(), True
        except (ValueError, TypeError):
            return None, True
    if "-" in text:
        parts = text.split("-")
        if len(parts) == 3 and len(parts[0]) == 4:
            try:
                return date(int(parts[0]), int(parts[1]), int(parts[2])).isoformat(), False
            except ValueError:
                return None, False
        if len(parts) == 3 and len(parts[2]) == 4:
            try:
                return date(int(parts[2]), int(parts[1]), int(parts[0])).isoformat(), True
            except ValueError:
                return None, False
    try:
        return date.fromisoformat(text).isoformat(), False
    except ValueError:
        return None, False


def item_total(items):
    return round2(sum(
        float(i["quantity"]) * float(i["unit_price"]) + float(i["freight"])
        for i in items
    ))


# ---------------------------------------------------------------------------
# Inspection (used both before and after cleaning)
# ---------------------------------------------------------------------------

def inspect(orders, products):
    product_ids = {str(p["product_id"]).strip() for p in products}
    product_cat = {str(p["product_id"]).strip(): p["category"] for p in products}
    result = Counter()

    id_counts = Counter(str(o.get("order_id", "")).strip() for o in orders)
    result["duplicate_order_id_extras"] = sum(n - 1 for n in id_counts.values() if n > 1)
    result["order_id_with_whitespace"] = sum(
        1 for o in orders if str(o.get("order_id", "")) != str(o.get("order_id", "")).strip()
    )
    result["noncanonical_status"] = sum(
        1 for o in orders if o.get("status") not in STATUS_MAP
    )
    result["noncanonical_state"] = sum(
        1 for o in orders if o.get("customer", {}).get("state") not in STATE_CODES
    )
    result["non_iso_order_date"] = sum(
        1 for o in orders if "/" in str(o.get("order_date", "")) or len(str(o.get("order_date", ""))) != 10
    )
    result["non_iso_delivered_date"] = sum(
        1 for o in orders
        if o.get("delivered_date") and
        ("/" in str(o["delivered_date"]) or len(str(o["delivered_date"])) != 10)
    )
    result["noncanonical_item_category"] = sum(
        1 for o in orders for i in (o.get("items") or [])
        if i.get("category") is not None and i.get("category") not in CATEGORY_CANONICAL
    )
    result["missing_item_category"] = sum(
        1 for o in orders for i in (o.get("items") or [])
        if i.get("category") is None or str(i.get("category")).strip() == ""
    )
    result["noncanonical_product_category"] = sum(
        1 for p in products if p.get("category") not in CATEGORY_CANONICAL
    )
    result["invalid_quantity_rows"] = sum(
        1 for o in orders for i in (o.get("items") or [])
        if not isinstance(i.get("quantity"), (int, float)) or i["quantity"] < 1
    )
    result["invalid_price_rows"] = sum(
        1 for o in orders for i in (o.get("items") or [])
        if not isinstance(i.get("unit_price"), (int, float)) or i["unit_price"] <= 0
    )
    result["broken_product_ref_rows"] = sum(
        1 for o in orders for i in (o.get("items") or [])
        if str(i.get("product_id", "")).strip() not in product_ids
    )
    result["orders_with_no_items"] = sum(1 for o in orders if not (o.get("items") or []))

    delivered_before = 0
    missing_est = 0
    missing_del = 0
    for o in orders:
        if o.get("status") != "delivered":
            continue
        od, _ = parse_date(o.get("order_date"))
        dd, _ = parse_date(o.get("delivered_date"))
        ed, _ = parse_date(o.get("estimated_date"))
        if dd is None:
            missing_del += 1
        if ed is None:
            missing_est += 1
        if od and dd and dd < od:
            delivered_before += 1
    result["delivered_before_order"] = delivered_before
    result["missing_estimated_date_on_delivered"] = missing_est
    result["missing_delivered_date_on_delivered"] = missing_del

    result["review_out_of_range"] = sum(
        1 for o in orders if o.get("review_score") is not None and
        (not isinstance(o["review_score"], (int, float)) or not 1 <= o["review_score"] <= 5)
    )
    result["invalid_installments"] = sum(
        1 for o in orders
        if not isinstance(o.get("payment", {}).get("installments"), (int, float))
        or o["payment"]["installments"] < 1
    )

    mismatch = 0
    for o in orders:
        items = o.get("items") or []
        if not items:
            continue
        try:
            expected = item_total(items)
            stored = float(o.get("payment", {}).get("total"))
        except (TypeError, ValueError):
            mismatch += 1
            continue
        if abs(stored - expected) > 0.01:
            mismatch += 1
    result["payment_total_mismatch"] = mismatch

    # Category disagreements only meaningful when both sides are canonical.
    result["item_vs_product_category_mismatch"] = sum(
        1 for o in orders for i in (o.get("items") or [])
        if normalise_category(i.get("category")) is not None
        and i.get("product_id") in product_cat
        and normalise_category(i.get("category")) != product_cat[i.get("product_id")]
    )
    return result


# ---------------------------------------------------------------------------
# Cleaning
# ---------------------------------------------------------------------------

def clean_products(raw_products):
    stats = Counter()
    cleaned = []
    seen = set()
    for p in raw_products:
        pid = str(p.get("product_id", "")).strip()
        if not pid:
            stats["dropped_missing_product_id"] += 1
            continue
        if pid in seen:
            stats["duplicate_product_id_removed"] += 1
            continue
        seen.add(pid)

        raw_cat = p.get("category")
        cat = normalise_category(raw_cat)
        if cat is None:
            cat = "unknown"
            stats["unknown_product_category"] += 1
        elif cat != str(raw_cat).strip():
            stats["product_category_normalised"] += 1

        price = p.get("list_price")
        if not isinstance(price, (int, float)) or price <= 0:
            price = None
            stats["invalid_product_price_nullified"] += 1
        else:
            price = round2(price)

        weight = p.get("weight_g")
        if not isinstance(weight, (int, float)) or weight <= 0:
            weight = None
            stats["invalid_product_weight_nullified"] += 1

        cleaned.append({
            "product_id": pid,
            "name": str(p.get("name", "")).strip(),
            "category": cat,
            "list_price": price,
            "weight_g": weight,
            "active": bool(p.get("active", True)),
        })
    cleaned.sort(key=lambda x: x["product_id"])
    return cleaned, stats


def clean_orders(raw_orders, products):
    product_cat = {p["product_id"]: p["category"] for p in products}
    stats = Counter()
    cleaned = []
    seen_ids = set()

    for o in raw_orders:
        oid = str(o.get("order_id", "")).strip()
        if not oid:
            stats["dropped_missing_order_id"] += 1
            continue
        if oid in seen_ids:
            stats["duplicate_order_id_removed"] += 1
            continue
        seen_ids.add(oid)

        raw_status = str(o.get("status", ""))
        status = STATUS_MAP.get(raw_status.strip().lower())
        if status is None:
            stats["dropped_unknown_status"] += 1
            continue
        if raw_status != status:
            stats["status_normalised"] += 1

        order_date, fmt_order = parse_date(o.get("order_date"))
        if order_date is None:
            stats["dropped_unparseable_order_date"] += 1
            continue
        if fmt_order:
            stats["order_date_reformatted_dd_mm_yyyy"] += 1

        estimated_date, fmt_est = parse_date(o.get("estimated_date"))
        if fmt_est:
            stats["estimated_date_reformatted_dd_mm_yyyy"] += 1
        delivered_date, fmt_del = parse_date(o.get("delivered_date"))
        if fmt_del:
            stats["delivered_date_reformatted_dd_mm_yyyy"] += 1

        customer = o.get("customer") or {}
        raw_state = customer.get("state")
        state = normalise_state(raw_state)
        if state is None:
            stats["unknown_state_left_null"] += 1
        elif state != norm_space(raw_state):
            stats["state_normalised"] += 1

        new_items = []
        for item in o.get("items") or []:
            pid = str(item.get("product_id", "")).strip()
            if pid not in product_cat:
                stats["item_rows_removed_broken_product_ref"] += 1
                continue

            qty = item.get("quantity")
            if not isinstance(qty, (int, float)) or qty < 1:
                stats["item_rows_removed_invalid_quantity"] += 1
                continue
            qty = int(qty)

            price = item.get("unit_price")
            if not isinstance(price, (int, float)) or price <= 0:
                stats["item_rows_removed_invalid_price"] += 1
                continue
            price = round2(price)

            freight = item.get("freight")
            if not isinstance(freight, (int, float)) or freight < 0:
                freight = 0.0
                stats["item_freight_reset_to_zero"] += 1
            else:
                freight = round2(freight)

            raw_cat = item.get("category")
            cat = normalise_category(raw_cat)
            if raw_cat is None or str(raw_cat).strip() == "":
                cat = product_cat[pid]
                stats["missing_item_category_filled_from_product"] += 1
            elif cat is None:
                cat = product_cat[pid]
                stats["unknown_item_category_filled_from_product"] += 1
            elif cat != str(raw_cat).strip():
                stats["item_category_normalised"] += 1
            if cat != product_cat[pid]:
                cat = product_cat[pid]
                stats["item_category_reconciled_to_product"] += 1

            new_items.append({
                "product_id": pid,
                "category": cat,
                "quantity": qty,
                "unit_price": price,
                "freight": freight,
            })

        if not new_items:
            stats["order_dropped_no_valid_items"] += 1
            continue

        flags = []
        if status == "delivered":
            if delivered_date is None:
                flags.append("missing_delivered_date")
            elif delivered_date < order_date:
                stats["delivered_before_order_date_nullified"] += 1
                flags.append("delivered_before_order")
                delivered_date = None
            if estimated_date is None:
                flags.append("missing_estimated_date")
        else:
            if delivered_date is not None:
                stats["non_delivered_date_removed"] += 1
                delivered_date = None

        payment = o.get("payment") or {}
        ptype = str(payment.get("type", "")).strip().lower()
        if ptype not in PAYMENT_TYPES:
            stats["unknown_payment_type"] += 1
        installments = payment.get("installments")
        if not isinstance(installments, (int, float)) or installments < 1:
            installments = 1
            stats["installments_repaired_to_one"] += 1
        if float(installments) != int(installments):
            stats["fractional_installments_truncated"] += 1
        installments = int(installments)
        computed_total = item_total(new_items)
        stored_total = payment.get("total")
        try:
            stored_value = float(stored_total)
        except (TypeError, ValueError):
            stored_value = None
        if stored_value is None or abs(stored_value - computed_total) > 0.01:
            stats["payment_total_recomputed"] += 1
        payment_total = computed_total

        score = o.get("review_score")
        if score is not None:
            if not isinstance(score, (int, float)) or not 1 <= score <= 5:
                score = None
                stats["review_score_nullified"] += 1
            else:
                score = int(score)

        cleaned.append({
            "order_id": oid,
            "customer": {
                "customer_id": str(customer.get("customer_id", "")).strip(),
                "state": state,
                "city": norm_space(customer.get("city")),
            },
            "order_date": order_date,
            "estimated_date": estimated_date,
            "delivered_date": delivered_date,
            "status": status,
            "items": new_items,
            "payment": {
                "type": ptype,
                "installments": installments,
                "total": payment_total,
            },
            "review_score": score,
            "quality_flags": flags,
        })

    cleaned.sort(key=lambda x: x["order_id"])
    return cleaned, stats


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

raw_orders = json.loads((RAW / "orders_raw.json").read_text(encoding="utf-8"))
raw_products = json.loads((RAW / "products_raw.json").read_text(encoding="utf-8"))

before = inspect(raw_orders, raw_products)
products, product_stats = clean_products(raw_products)
orders, order_stats = clean_orders(raw_orders, products)
after = inspect(orders, products)

(CLEAN / "orders.json").write_text(
    json.dumps(orders, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
)
(CLEAN / "products.json").write_text(
    json.dumps(products, separators=(",", ":"), ensure_ascii=False), encoding="utf-8"
)

# Summary figures used in the write-up and for reconciliation.
delivered = [o for o in orders if o["status"] == "delivered"]
p1_population = [o for o in delivered
                 if o["delivered_date"] and o["estimated_date"]]
late = [o for o in p1_population if o["delivered_date"] > o["estimated_date"]]
review_late = [o["review_score"] for o in late if o["review_score"] is not None]
review_ontime = [o["review_score"] for o in p1_population
                 if o["delivered_date"] <= o["estimated_date"] and o["review_score"] is not None]
summary = {
    "raw_order_documents": len(raw_orders),
    "clean_order_documents": len(orders),
    "clean_product_documents": len(products),
    "status_counts": dict(Counter(o["status"] for o in orders)),
    "payment_type_counts": dict(Counter(o["payment"]["type"] for o in orders)),
    "delivered_orders": len(delivered),
    "delivered_with_valid_dates": len(p1_population),
    "late_orders": len(late),
    "late_rate_pct": round(100 * len(late) / len(p1_population), 2) if p1_population else None,
    "avg_review_late": round(sum(review_late) / len(review_late), 3) if review_late else None,
    "avg_review_on_time": round(sum(review_ontime) / len(review_ontime), 3) if review_ontime else None,
    "total_payment_value": round2(sum(o["payment"]["total"] for o in orders)),
    "cancelled_orders": sum(1 for o in orders if o["status"] == "cancelled"),
    "cancelled_payment_value": round2(sum(o["payment"]["total"] for o in orders if o["status"] == "cancelled")),
    "rows_dropped_total": len(raw_orders) - len(orders),
}
(CLEAN / "_clean_summary.json").write_text(
    json.dumps(summary, indent=2), encoding="utf-8"
)


def stat_line(key, label):
    n = before.get(key, 0)
    return f"| {label} | {n} |"


changes = {
    "duplicate_order_id_extras": ("Duplicate documents sharing an order_id",
                                  "Kept the first occurrence; removed the rest",
                                  "duplicate_order_id_removed"),
    "order_id_with_whitespace": ("Order IDs with leading/trailing whitespace",
                                 "Trimmed the identifier",
                                 "order_id_whitespace_trimmed"),
    "noncanonical_status": ("Status values outside the allowed list (spacing/case)",
                            "Trimmed and mapped to canonical lower-case status",
                            "status_normalised"),
    "noncanonical_state": ("Customer states stored as names/variants instead of 2-letter codes",
                           "Mapped to the canonical state code",
                           "state_normalised"),
    "non_iso_order_date": ("order_date stored as DD/MM/YYYY instead of ISO",
                           "Reformatted to YYYY-MM-DD",
                           "order_date_reformatted_dd_mm_yyyy"),
    "non_iso_delivered_date": ("delivered_date stored as DD/MM/YYYY instead of ISO",
                               "Reformatted to YYYY-MM-DD",
                               "delivered_date_reformatted_dd_mm_yyyy"),
    "noncanonical_item_category": ("Item category names with casing, spacing or spelling variants",
                                   "Mapped to the canonical category",
                                   "item_category_normalised"),
    "missing_item_category": ("Item rows with no category value",
                              "Filled from the product master by product_id",
                              "missing_item_category_filled_from_product"),
    "noncanonical_product_category": ("Product category names with casing/spacing variants",
                                      "Mapped to the canonical category",
                                      "product_category_normalised"),
    "invalid_quantity_rows": ("Item rows with quantity < 1",
                              "Removed the item row; order total recomputed",
                              "item_rows_removed_invalid_quantity"),
    "invalid_price_rows": ("Item rows with unit_price <= 0",
                           "Removed the item row; order total recomputed",
                           "item_rows_removed_invalid_price"),
    "broken_product_ref_rows": ("Item rows referencing a product_id absent from products",
                                "Removed the item row",
                                "item_rows_removed_broken_product_ref"),
    "delivered_before_order": ("Delivered date earlier than order date",
                               "Set delivered_date to null and flagged the order",
                               "delivered_before_order_date_nullified"),
    "missing_estimated_date_on_delivered": ("Delivered orders with no estimated date",
                                            "Retained; excluded from the delivery-rate population",
                                            None),
    "missing_delivered_date_on_delivered": ("Delivered status with no delivered date",
                                            "Retained and flagged; excluded from the delivery-rate population",
                                            None),
    "review_out_of_range": ("review_score outside the allowed 1-5 range",
                            "Set the invalid score to null",
                            "review_score_nullified"),
    "invalid_installments": ("Payment installments below 1",
                             "Set to 1 (a single payment)",
                             "installments_repaired_to_one"),
    "payment_total_mismatch": ("payment.total disagrees with quantity x price + freight",
                               "Recomputed payment.total from the retained item rows",
                               "payment_total_recomputed"),
}

lines = []
lines.append("# Cleaning and Validation Log — Assignment 2\n")
lines.append("All figures in this log are produced by `scripts/clean_data.py`. "
             "The dataset is **synthetic**; see `data/README.md` for the generation rules.\n")
lines.append("## Source and scope\n")
lines.append("- **Source:** generated by `scripts/generate_data.py` (seed 20241213).")
lines.append("- **Licence:** synthetic data, released with this submission for marking (CC0-style; no real customer data).")
lines.append("- **Period:** orders placed 2024-01-01 to 2024-12-30; delivery dates may fall in January 2025.")
lines.append("- **One record:** one order document, with its customer snapshot, its item lines, and its payment summary embedded.")
lines.append("- **Collection design:** `orders` embeds `customer`, `items` and `payment`; `items.product_id` references `products.product_id`.\n")
lines.append("## Before and after counts\n")
lines.append(f"- Raw order documents: **{len(raw_orders):,}**")
lines.append(f"- Documents after identifier trim and duplicate removal: **{len(raw_orders) - order_stats['duplicate_order_id_removed']:,}**")
lines.append(f"- Orders dropped because no valid item row remained: **{order_stats['order_dropped_no_valid_items']}**")
lines.append(f"- Clean order documents: **{len(orders):,}**")
lines.append(f"- Clean product documents: **{len(products):,}**")
lines.append(f"- Total rows removed or collapsed: **{len(raw_orders) - len(orders):,}**\n")
lines.append("## Checks, findings and actions\n")
lines.append("| Check | Raw finding (records) | Action taken | After cleaning |")
lines.append("| --- | ---: | --- | ---: |")
for key, (label, action, _stat) in changes.items():
    lines.append(f"| {label} | {before.get(key, 0)} | {action} | {after.get(key, 0)} |")
lines.append(f"| Orders with no item rows at all | {before.get('orders_with_no_items', 0)} | Dropped (no measurable order value) | {after.get('orders_with_no_items', 0)} |")
lines.append("")
lines.append("**How to read the last column:** zero means the check was re-run on the cleaned data and found no remaining violations. "
             "The two date-availability checks legitimately remain non-zero because a missing delivery or estimate is retained and excluded from the delivery-rate population, not invented.\n")
lines.append("## Record-level changes\n")
lines.append("| Change | Records |")
lines.append("| --- | ---: |")
for key in sorted(order_stats):
    lines.append(f"| {key.replace('_', ' ')} | {order_stats[key]} |")
for key in sorted(product_stats):
    lines.append(f"| {key.replace('_', ' ')} | {product_stats[key]} |")
lines.append("")
lines.append("## Totals after cleaning\n")
lines.append(f"- Orders: **{summary['clean_order_documents']:,}**")
lines.append(f"- Delivered: **{summary['delivered_orders']:,}**")
lines.append(f"- Delivered with both dates usable for the delivery-rate question: **{summary['delivered_with_valid_dates']:,}**")
lines.append(f"- Late among that population: **{summary['late_orders']:,}** ({summary['late_rate_pct']}%)")
lines.append(f"- Total payment value: **{summary['total_payment_value']:,}**")
lines.append(f"- Cancelled orders: **{summary['cancelled_orders']:,}** "
             f"(value {summary['cancelled_payment_value']:,})\n")
lines.append("## Reproduce\n")
lines.append("```bash")
lines.append("python scripts/generate_data.py")
lines.append("python scripts/clean_data.py")
lines.append("```")

(ROOT / "cleaning_log.md").write_text("\n".join(lines), encoding="utf-8")

print(json.dumps(summary, indent=2))
print("\norder cleaning stats:")
for k, v in sorted(order_stats.items()):
    print(f"  {k}: {v}")
print("\nproduct cleaning stats:")
for k, v in sorted(product_stats.items()):
    print(f"  {k}: {v}")
