# Data dictionary

Dataset: synthetic e-commerce orders, 2024. Currency: Indian rupees (INR, ₹), stored as a number with two decimals. Dates: ISO 8601 strings (`YYYY-MM-DD`). Missing values are `null`.

## `orders` collection — one document = one order

| Field | Type | Unit / format | Allowed values | Missing valid? | Meaning |
| --- | --- | --- | --- | --- | --- |
| `_id` | ObjectId | — | generated | No | MongoDB primary key |
| `order_id` | string | `ORD-2024-NNNNNN` | unique, 13 chars | No | Business key for the order |
| `customer.customer_id` | string | `CUST-NNNNN` | stable logical ID | No | Identifies the customer; no separate customer collection |
| `customer.state` | string | 2-letter code | `SP RJ MG RS PR SC BA DF GO PE CE PA ES MT AM` | No | Customer's state at order time |
| `customer.city` | string | text | free text | No | Customer city snapshot |
| `order_date` | string | ISO date | 2024-01-01 … 2024-12-30 | No | Date the order was placed |
| `estimated_date` | string | ISO date | ≥ `order_date` | Yes, flagged | Promised delivery date at checkout |
| `delivered_date` | string | ISO date | ≥ `order_date` | Yes | Actual delivery date; `null` when not delivered |
| `status` | string | enum | `delivered`, `cancelled`, `unavailable`, `shipped`, `processing` | No | Final or current order state |
| `items` | array | 1–3 objects | non-empty | No | Embedded line items; orders with no valid line were removed |
| `items.product_id` | string | `P-NNNN` | must exist in `products.product_id` | No | Reference to the product catalogue |
| `items.category` | string | enum | `electronics furniture sports beauty toys fashion home_garden auto` | No | Category snapshot, reconciled to the product master |
| `items.quantity` | int | units | ≥ 1 | No | Units bought on the line |
| `items.unit_price` | double | ₹ per unit | > 0 | No | Price charged per unit (not current list price) |
| `items.freight` | double | ₹ | ≥ 0 | No | Freight charged for the line |
| `payment.type` | string | enum | `credit_card`, `boleto`, `voucher`, `debit_card` | No | Payment instrument |
| `payment.installments` | int | count | 1–10 (other types are 1) | No | Number of installments chosen |
| `payment.total` | double | ₹ | > 0, equals item arithmetic | No | Order value = Σ(quantity × unit_price + freight) |
| `review_score` | int | 1–5 stars | 1, 2, 3, 4, 5 | Yes | Customer review; `null` = not reviewed |
| `quality_flags` | array of string | — | `missing_delivered_date`, `missing_estimated_date`, `delivered_before_order` | Empty is valid | Records a known issue retained rather than repaired |

## `products` collection — one document = one catalogue product

| Field | Type | Unit / format | Allowed values | Missing valid? | Meaning |
| --- | --- | --- | --- | --- | --- |
| `_id` | ObjectId | — | generated | No | MongoDB primary key |
| `product_id` | string | `P-NNNN` | unique | No | Business key used by `orders.items.product_id` |
| `name` | string | text | free text | No | Display name |
| `category` | string | enum | same eight categories as items | No | Master category used to reconcile item snapshots |
| `list_price` | double | ₹ | > 0 | Yes, flagged by cleaning | Current catalogue price, not the price charged |
| `weight_g` | int | grams | > 0 | Yes | Shipping weight |
| `active` | bool | — | `true` / `false` | No | Whether the product is currently sold |

## Missing-value semantics

These are deliberate, and the analysis handles each explicitly:

| Missing field | Meaning | Treatment in analysis |
| --- | --- | --- |
| `delivered_date = null` for `shipped`, `processing`, `cancelled`, `unavailable` | The order has not been delivered (and may never be) | Excluded from the late-delivery population; counted in the cancellation denominator |
| `delivered_date = null` for `status = "delivered"` | Inconsistent record retained and flagged (`missing_delivered_date`) | Excluded from P1 (40 orders, 0.43% of delivered) |
| `estimated_date = null` for a delivered order | Promise date unavailable after cleaning | Excluded from P1 (30 orders) |
| `review_score = null` | No review was left, or the order was not delivered | `$avg` skips it; the reviewed-order count is reported so the denominator is visible |
| `products.list_price = null` | Catalogue price unavailable | Not used in either analysis; price charged lives on the order line |

## Validation rules applied after cleaning

The following must all evaluate to zero; `queries/00_checks.js` re-runs them and `outputs/00_checks.json` records the result.

1. `order_id` is unique.
2. Every order has at least one item row.
3. Every `items.product_id` exists in `products`.
4. `items.quantity ≥ 1`, `items.unit_price > 0`, `items.freight ≥ 0`.
5. `payment.installments ≥ 1`; `payment.total > 0`.
6. `payment.total = Σ(quantity × unit_price + freight)` within ₹0.01.
7. `review_score` is null or in 1–5.
8. Dates match `YYYY-MM-DD`; `delivered_date` is never before `order_date`.
9. `status` is one of the five allowed values.
10. `customer.state` is one of the 15 allowed codes.
11. Category values are one of the eight canonical values in both collections.

## Derived fields used in queries (not stored)

| Derived value | Definition | Used by |
| --- | --- | --- |
| `late` | `delivered_date > estimated_date` | P1 |
| `late_rate_pct` | `late_orders / delivered_orders × 100` | P1 |
| `installment_band` | `$bucket` on `payment.installments` with boundaries 1, 2, 4, 7, 11 | P2 |
| `cancellation_rate_pct` | `cancelled / orders_with_payment × 100` | P2 |
| `cancelled_value` | Σ `payment.total` where `status = "cancelled"` | P2 |
