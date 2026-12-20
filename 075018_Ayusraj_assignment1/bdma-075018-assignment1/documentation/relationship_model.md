# Relationship Model

## Bank Loan Operations Database

**Student:** Ayush Raj — 075018

---

## 1. Entities and identifiers

| Entity | Collection | Identifier | What it represents |
|---|---|---|---|
| Customer | `customers_clean` | `customer_id` (e.g. `C001`) | One bank customer |
| Loan | `loans_clean` | `loan_id` (e.g. `L001`) | One loan taken by a customer |
| Repayment | Embedded array `repayments` inside a loan | `installment_no` within its loan | One scheduled installment of that loan |

`customer_id` and `loan_id` are unique identifiers. `customer_id` inside a loan
is a **logical reference** to the customer collection.

---

## 2. Relationship diagram

```text
+---------------------------+
|         CUSTOMER          |
+---------------------------+
| customer_id  (PK)         |
| name                      |
| city                      |
| monthly_income            |
| credit_score              |
| created_at                |
+---------------------------+
             |
             | 1 customer
             | owns
             | 0..* loans
             v
+---------------------------+
|           LOAN            |
+---------------------------+
| loan_id      (PK)         |
| customer_id  (FK)  ------> references CUSTOMER.customer_id
| loan_type                 |
| amount                    |
| interest_rate             |
| status                    |
| repayments   [array]      |
+---------------------------+
             |
             | contains
             | 1..* embedded documents
             v
+---------------------------+
|  REPAYMENT (embedded)     |
+---------------------------+
| installment_no            |
| due_date                  |
| amount                    |
| status                    |
| paid_date                 |
+---------------------------+
```

---

## 3. Cardinality table

| Relationship | Cardinality | Implementation | Example |
|---|---|---|---|
| Customer → Loan | One-to-many | **Referenced**: `loans_clean.customer_id` stores the customer's identifier | Customer `C001` has loans `L028`, `L050` and `L068` |
| Loan → Repayment | One-to-many | **Embedded**: `repayments` array inside the loan document | Loan `L001` has 5 installment documents |
| Loan → Customer | Many-to-one | Reverse lookup on `customer_id` | Loan `L001` belongs to customer `C015` |

A customer may have **zero or more** loans. Query 12 in `03_queries.js`
deliberately counts customers with zero loans as well.

---

## 4. Embedded versus referenced data, and why

| Data | Choice | Why |
|---|---|---|
| Customer details | **Referenced** from the loan | A customer is an independent entity shared by many loans. Storing the customer's name, city, income and credit score inside every loan would duplicate the same values many times and create update anomalies: changing a customer's city would require editing every loan. A single reference keeps one source of truth. |
| Repayment installments | **Embedded** in the loan | Repayments belong to exactly one loan, are small and bounded (2–5 per loan), and are always read together with the loan. Embedding avoids a second collection and a join, and it matches the natural "loan with its schedule" document shape. |
| Loan status, amount, rate | Stored on the loan | These describe the loan itself, not the customer. |

This is the standard MongoDB rule of thumb: **embed data that is owned by and
always accessed with its parent; reference data that is shared, large or
independently updated.**

---

## 5. MongoDB implementation

- `customers_clean` and `loans_clean` are separate collections.
- `loans_clean.customer_id` is the join key.
- Unique indexes enforce `customers_clean.customer_id` and
  `loans_clean.loan_id` in the clean data.
- `$lookup` joins loans to customers on `customer_id` (Query 10).
- A reverse `$lookup` counts loans per customer, including zero-loan customers
  (Query 12).
- `$unwind` expands the embedded `repayments` array so repayment counts and
  totals can be grouped (Query 11).

Example join (Query 10):

```javascript
db.loans_clean.aggregate([
  {
    $lookup: {
      from: "customers_clean",
      localField: "customer_id",
      foreignField: "customer_id",
      as: "customer_details"
    }
  },
  { $unwind: "$customer_details" },
  {
    $project: {
      _id: 0,
      loan_id: 1,
      loan_type: 1,
      amount: 1,
      customer_name: "$customer_details.name",
      customer_city: "$customer_details.city"
    }
  },
  { $limit: 10 }
])
```

---

## 6. Referential integrity

MongoDB does not enforce foreign keys. The cleaning script therefore:

1. Builds the set of valid customer identifiers from `customers_clean`.
2. Checks every loan `customer_id` against that set.
3. Removes loans whose customer does not exist (raw `L080` references `C999`).
4. Re-runs the orphan check on the clean data and reports **0 remaining**.

The audit found 1 broken reference, removed it, and reduced loans from 80 to 79.

---

## 7. Raw versus clean collections

| Stage | Collections | Purpose |
|---|---|---|
| Raw | `customers_raw`, `loans_raw` | Original generated data, including deliberate problems |
| Clean | `customers_clean`, `loans_clean` | Validated data used by all queries |

The relationship is identical in both stages; cleaning only removes invalid
documents and repairs field values. It does not change the model.
