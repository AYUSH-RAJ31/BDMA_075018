#!/usr/bin/env python3
"""Independently recompute the headline metrics from data/clean/orders.json and
compare them with the MongoDB query outputs. Writes outputs/verification.txt.

This is the reconciliation evidence: if the aggregation stages had the wrong
denominator or stage order, these checks would disagree.

Run:  python scripts/verify_outputs.py
"""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
CLEAN = ROOT / "data" / "clean"

orders = json.loads((CLEAN / "orders.json").read_text(encoding="utf-8"))
q1 = json.loads((OUT / "01_problem1.json").read_text(encoding="utf-8"))
q2 = json.loads((OUT / "02_problem2.json").read_text(encoding="utf-8"))
q3 = json.loads((OUT / "03_reconciliation.json").read_text(encoding="utf-8"))
q4 = json.loads((OUT / "04_facet_summary.json").read_text(encoding="utf-8"))
summary = json.loads((CLEAN / "_clean_summary.json").read_text(encoding="utf-8"))

checks = []


def check(name, expected, actual, tol=0.011):
    ok = False
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        ok = abs(expected - actual) <= tol
    else:
        ok = expected == actual
    checks.append((name, expected, actual, ok))
    return ok


def round2(x):
    return round(x + 1e-9, 2)


# ---------------------------------------------------------------------------
# Independent computation
# ---------------------------------------------------------------------------

total_orders = len(orders)
status_counts = Counter(o["status"] for o in orders)

p1 = [
    o for o in orders
    if o["status"] == "delivered" and o["delivered_date"] and o["estimated_date"]
]
late = [o for o in p1 if o["delivered_date"] > o["estimated_date"]]
p1_population = len(p1)
late_count = len(late)
late_rate = round2(100 * late_count / p1_population)

state_rows = {}
for o in p1:
    s = o["customer"]["state"]
    row = state_rows.setdefault(s, {"delivered": 0, "late": 0})
    row["delivered"] += 1
    if o["delivered_date"] > o["estimated_date"]:
        row["late"] += 1
state_ranked = []
for s, row in state_rows.items():
    if row["delivered"] >= 200:
        state_ranked.append({
            "state": s,
            "delivered_orders": row["delivered"],
            "late_orders": row["late"],
            "late_rate_pct": round2(100 * row["late"] / row["delivered"]),
        })
state_ranked.sort(key=lambda r: (-r["late_rate_pct"], -r["delivered_orders"]))

review_late = [o["review_score"] for o in late if o["review_score"] is not None]
review_ontime = [
    o["review_score"] for o in p1
    if o["delivered_date"] <= o["estimated_date"] and o["review_score"] is not None
]
avg_review_late = round(sum(review_late) / len(review_late), 3)
avg_review_ontime = round(sum(review_ontime) / len(review_ontime), 3)
low_late = sum(1 for s in review_late if s <= 2)
low_ontime = sum(1 for s in review_ontime if s <= 2)

cancelled = [o for o in orders if o["status"] == "cancelled"]
cancel_rate = round2(100 * len(cancelled) / total_orders)
payment_total = round2(sum(o["payment"]["total"] for o in orders))
cancelled_value = round2(sum(o["payment"]["total"] for o in cancelled))

type_rows = {}
for o in orders:
    t = o["payment"]["type"]
    row = type_rows.setdefault(t, {"orders": 0, "cancelled": 0})
    row["orders"] += 1
    if o["status"] == "cancelled":
        row["cancelled"] += 1

BAND_NAMES = {1: "1 installment", 2: "2-3 installments", 4: "4-6 installments", 7: "7-10 installments"}


def band_of(installments):
    if installments == 1:
        return 1
    if 2 <= installments <= 3:
        return 2
    if 4 <= installments <= 6:
        return 4
    if 7 <= installments <= 10:
        return 7
    return "other"


band_rows = {1: {"orders": 0, "cancelled": 0},
             2: {"orders": 0, "cancelled": 0},
             4: {"orders": 0, "cancelled": 0},
             7: {"orders": 0, "cancelled": 0}}
cc_band_rows = {1: {"orders": 0, "cancelled": 0},
                2: {"orders": 0, "cancelled": 0},
                4: {"orders": 0, "cancelled": 0},
                7: {"orders": 0, "cancelled": 0}}
for o in orders:
    b = band_of(o["payment"]["installments"])
    if b in band_rows:
        band_rows[b]["orders"] += 1
        if o["status"] == "cancelled":
            band_rows[b]["cancelled"] += 1
        if o["payment"]["type"] == "credit_card":
            cc_band_rows[b]["orders"] += 1
            if o["status"] == "cancelled":
                cc_band_rows[b]["cancelled"] += 1

item_arithmetic = round2(sum(
    it["quantity"] * it["unit_price"] + it["freight"]
    for o in orders for it in o["items"]
))

# ---------------------------------------------------------------------------
# Comparisons against MongoDB output
# ---------------------------------------------------------------------------

check("order count: JSON vs 00_checks", total_orders, json.loads((OUT / "00_checks.json").read_text())["counts"]["orders"])
check("order count: JSON vs status group sum", total_orders, q3["order_counts"]["status_group_sum"])
check("delivered count: JSON vs Mongo", status_counts["delivered"], q3["order_counts"]["delivered_orders"])
check("cancelled count: JSON vs Mongo", status_counts["cancelled"], q3["order_counts"]["cancelled_orders"])

p1_out = q1["population"][0]
check("P1 population: JSON vs pipeline", p1_population, p1_out["delivered_orders_with_valid_dates"])
check("P1 late orders: JSON vs pipeline", late_count, p1_out["late_orders"])
check("P1 late rate: JSON vs pipeline", late_rate, p1_out["late_rate_pct"])
check("P1 population: JSON vs reconciliation", p1_population, q3["p1_delivery_rate"]["population"])
check("P1 late orders: JSON vs reconciliation", late_count, q3["p1_delivery_rate"]["late_orders"])
check("P1 late rate: JSON vs reconciliation", late_rate, q3["p1_delivery_rate"]["rate_from_counts_pct"])
check("P1 state population sum", p1_population, q3["p1_delivery_rate"]["state_group_population_sum"])
check("P1 state late sum", late_count, q3["p1_delivery_rate"]["state_group_late_sum"])

by_state_out = q1["by_state"]
check("P1 ranked states: row count", len(state_ranked), len(by_state_out))
for exp, act in zip(state_ranked, by_state_out):
    check(f"P1 state {exp['state']}: volume", exp["delivered_orders"], act["delivered_orders"], tol=0)
    check(f"P1 state {exp['state']}: late", exp["late_orders"], act["late_orders"], tol=0)
    check(f"P1 state {exp['state']}: rate", exp["late_rate_pct"], act["late_rate_pct"])

check("P1 avg review late", avg_review_late, q1["review_comparison"][0]["avg_review_score"], tol=0.001)
check("P1 avg review on-time", avg_review_ontime, q1["review_comparison"][1]["avg_review_score"], tol=0.001)
check("P1 low review rate late", round2(100 * low_late / len(review_late)),
      q1["review_comparison"][0]["low_review_rate_pct"])
check("P1 low review rate on-time", round2(100 * low_ontime / len(review_ontime)),
      q1["review_comparison"][1]["low_review_rate_pct"])

p2_out = q2["population"][0]
check("P2 population: JSON vs pipeline", total_orders, p2_out["orders_with_payment"])
check("P2 cancelled: JSON vs pipeline", len(cancelled), p2_out["cancelled_orders"])
check("P2 rate: JSON vs pipeline", cancel_rate, p2_out["cancellation_rate_pct"])
check("P2 population: JSON vs reconciliation", total_orders, q3["p2_cancellation_rate"]["population"])
check("P2 cancelled: JSON vs reconciliation", len(cancelled), q3["p2_cancellation_rate"]["cancelled_orders"])
check("P2 type population sum", total_orders, q3["p2_cancellation_rate"]["payment_type_population_sum"])
check("P2 type cancelled sum", len(cancelled), q3["p2_cancellation_rate"]["payment_type_cancelled_sum"])
check("P2 band population sum", total_orders, q3["p2_cancellation_rate"]["band_population_sum"])
check("P2 band cancelled sum", len(cancelled), q3["p2_cancellation_rate"]["band_cancelled_sum"])

for act in q2["by_payment_type"]:
    row = type_rows[act["payment_type"]]
    check(f"P2 type {act['payment_type']}: orders", row["orders"], act["orders"], tol=0)
    check(f"P2 type {act['payment_type']}: cancelled", row["cancelled"], act["cancelled"], tol=0)

for act in q2["by_installment_band"]:
    row = band_rows[act["band_low"]]
    check(f"P2 band {act['band']}: orders", row["orders"], act["orders"], tol=0)
    check(f"P2 band {act['band']}: cancelled", row["cancelled"], act["cancelled"], tol=0)
    check(f"P2 band {act['band']}: rate", round2(100 * row["cancelled"] / row["orders"]),
          act["cancellation_rate_pct"])

for act in q2["credit_card_by_band"]:
    row = cc_band_rows[act["band_low"]]
    check(f"P2 credit band {act['band']}: orders", row["orders"], act["orders"], tol=0)
    check(f"P2 credit band {act['band']}: cancelled", row["cancelled"], act["cancelled"], tol=0)
    check(f"P2 credit band {act['band']}: rate", round2(100 * row["cancelled"] / row["orders"]),
          act["cancellation_rate_pct"])

check("money: payment total", payment_total, q3["money"]["payment_total_sum"], tol=0.02)
check("money: item arithmetic", item_arithmetic, q3["money"]["item_arithmetic_sum"], tol=0.02)
check("money: payment equals items", True, q3["money"]["payment_equals_item_arithmetic"])
check("money: cancelled value", cancelled_value, q3["money"]["cancelled_payment_value"], tol=0.02)
check("money: clean summary total", payment_total, summary["total_payment_value"], tol=0.02)

# Facet payload must agree with the dedicated pipelines.
check("facet headline orders", total_orders, q4["headline"][0]["orders"])
check("facet late rate", late_rate, q4["delivery_rate"][0]["late_rate_pct"])
check("facet top state 1", state_ranked[0]["state"], q4["top_late_states"][0]["state"])
check("facet top state 1 rate", state_ranked[0]["late_rate_pct"], q4["top_late_states"][0]["late_rate_pct"])
check("facet top state 1 volume", state_ranked[0]["delivered_orders"], q4["top_late_states"][0]["delivered_orders"])
for act in q4["cancellation_bands"]:
    row = band_rows[act["band_low"]]
    check(f"facet band {act['band_low']}: rate", round2(100 * row["cancelled"] / row["orders"]),
          act["cancellation_rate_pct"])
check("facet avg review late", avg_review_late, q4["review_split"][0]["avg_review_score"], tol=0.001)

# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

passed = sum(1 for c in checks if c[3])
lines = []
lines.append("Independent verification: Python recomputation vs MongoDB aggregation outputs")
lines.append("=" * 78)
lines.append(f"checks run: {len(checks)}   passed: {passed}   failed: {len(checks) - passed}")
lines.append("")
for name, expected, actual, ok in checks:
    status = "PASS" if ok else "FAIL"
    lines.append(f"[{status}] {name}: python={expected}  mongo={actual}")
lines.append("")
lines.append(f"Result: {'ALL CHECKS PASSED' if passed == len(checks) else 'MISMATCHES FOUND'}")
text = "\n".join(lines)
(OUT / "verification.txt").write_text(text, encoding="utf-8")
print(text)
if passed != len(checks):
    raise SystemExit(1)
