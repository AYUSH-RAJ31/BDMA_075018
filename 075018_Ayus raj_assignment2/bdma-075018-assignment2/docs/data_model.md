# Data model, relationships and sample documents

## Collections

| Collection | Documents | One document represents |
| --- | ---: | --- |
| `bdma_a2.orders` | 11,972 | One customer order placed in 2024, with its customer snapshot, item lines and payment summary embedded |
| `bdma_a2.products` | 160 | One product in the catalogue, with its current category and list price |

## Relationship diagram

```mermaid
erDiagram
    ORDERS ||--|| CUSTOMER_SNAPSHOT : "embeds one"
    ORDERS ||--|{ ORDER_ITEMS : "embeds 1-3"
    ORDERS ||--|| PAYMENT : "embeds one"
    ORDER_ITEMS }o--|| PRODUCTS : "items.product_id references product_id"
```

```text
orders (aggregate root)
├── customer            embedded 1:1 snapshot of customer_id, state, city
├── items[]             embedded 1:N line items
│     └── product_id ─────────────► products.product_id   (referenced)
├── payment             embedded 1:1 summary
└── review_score        scalar attribute of the order
```

## Why this shape

| Decision | Choice | Reason |
| --- | --- | --- |
| Payment summary | **Embed** | Exactly one per order, small, and every cancellation query needs it in the same read as `status`. Referencing it would add a `$lookup` to the hot path for no benefit. |
| Order items | **Embed** | Bounded at 1–3 rows per order and always read with the order. Embedding keeps the order self-contained and avoids a join for revenue and product-category checks. |
| Product catalogue | **Reference** | Shared by thousands of orders and owned independently of any order. One product document is updated in one place; orders keep the price actually charged. The 160-product collection is also used to validate `items.product_id`. |
| Customer attributes | **Embed snapshot** | The delivery question needs the customer's state *at order time*. A snapshot avoids a join and is historically correct if a customer later moves. The cost is that there is no customer collection to query for lifetime behaviour — a choice, because neither problem needs it. |
| Item category | **Embed snapshot, reconciled to product** | Keeps category available without a join. The cleaning step maps it to the canonical value and reconciles it to `products.category` so the two cannot disagree. |

There is deliberately **no `customers` collection**. `customer.customer_id` is a logical identifier, not a foreign key to a stored entity, because neither business problem asks a customer-history question. Adding a collection the queries never use would be modelling theatre, not modelling.

## Sample order document (cleaned data)

`ORD-2024-000022` — a delivered, on-time order:

```json
{
  "order_id": "ORD-2024-000022",
  "customer": {
    "customer_id": "CUST-00906",
    "state": "SP",
    "city": "Campinas"
  },
  "order_date": "2024-10-11",
  "estimated_date": "2024-10-14",
  "delivered_date": "2024-10-14",
  "status": "delivered",
  "items": [
    {
      "product_id": "P0113",
      "category": "fashion",
      "quantity": 3,
      "unit_price": 563.59,
      "freight": 38.99
    },
    {
      "product_id": "P0119",
      "category": "fashion",
      "quantity": 3,
      "unit_price": 327.64,
      "freight": 58.3
    }
  ],
  "payment": {
    "type": "credit_card",
    "installments": 2,
    "total": 2770.98
  },
  "review_score": 4,
  "quality_flags": []
}
```

Check: `3 × 563.59 + 38.99 + 3 × 327.64 + 58.30 = 2,770.98`, which equals `payment.total`.

A product document:

```json
{
  "product_id": "P0113",
  "name": "Fashion Product 13",
  "category": "fashion",
  "list_price": 563.59,
  "weight_g": 4300,
  "active": true
}
```

## Access patterns the model supports

| Query | Collections touched | Path |
| --- | --- | --- |
| Late-delivery rate by state | `orders` only | `customer.state`, `delivered_date`, `estimated_date`, `status` |
| Late vs on-time review score | `orders` only | same fields + `review_score` |
| Cancellation rate by installment band | `orders` only | `payment.type`, `payment.installments`, `payment.total`, `status` |
| Broken product references | `orders` + `products` | `items.product_id` → `product_id` |
| Revenue by product category | `orders` only (embedded snapshot) | `items.category`, `items.unit_price`, `items.quantity` |

Both business problems are answered from `orders` alone. `products` exists for referential validation and category master data, which is why the relationship is documented but not joined into the main pipelines.

## Date representation

Dates are stored as ISO 8601 strings (`YYYY-MM-DD`), not BSON dates. This was a deliberate choice: the raw extract uses strings, ISO strings sort and compare correctly lexicographically, and the cleaning step standardised all values. The aggregate pipelines compare `delivered_date > estimated_date` as strings, which is valid for this format. If the collection were extended with time-of-day or multiple time zones, the field should become a BSON date; `$toDate` is already used where a day difference is computed.
