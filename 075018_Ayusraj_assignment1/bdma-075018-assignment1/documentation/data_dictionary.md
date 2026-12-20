# Data Dictionary

## Bank Loan Operations Database

**Student:** Ayush Raj — 075018
**Database:** `bank_loan_assignment1`
**Dataset:** Synthetic (fabricated for this assignment; not real bank data)

This dictionary describes both the raw collections (`customers_raw`,
`loans_raw`) and the cleaned collections (`customers_clean`, `loans_clean`).
The raw collections deliberately contain the data-quality problems listed in
the cleaning log. The clean collections enforce every rule below.

---

## 0. What one document represents

| Collection | One document represents |
|---|---|
| `customers_raw` / `customers_clean` | One bank customer |
| `loans_raw` / `loans_clean` | One loan, including all of its repayment installments embedded in the `repayments` array |
| `repayments` (embedded array element) | One scheduled installment of one loan |

`customer_id` is the identifier for a customer. `loan_id` is the identifier for
a loan. `customer_id` inside a loan is a logical reference (foreign key) to the
customer collection.

---

## 1. Customers collection

Collections: `customers_raw`, `customers_clean`

| Field | Type | Unit / format | Meaning | Allowed values | Missing allowed? | Notes |
|---|---|---|---|---|---|---|
| `customer_id` | String | `C` + 3 digits | Unique customer identifier | `C001`–`C050` in the clean data | No | Primary key. The raw data contains C001 twice on purpose. |
| `name` | String | Free text | Customer's full name | Non-empty text (synthetic first + last name) | No | Names are fabricated; they do not identify real people. |
| `city` | String | Category | City where the customer lives | `Delhi`, `Mumbai`, `Pune`, `Jaipur`, `Bengaluru`, `Chennai`, `Hyderabad`, `Kolkata` | No | Cleaned to title case. Raw C005 uses `"delhi"`. |
| `monthly_income` | Number (decimal) | Indian Rupees (INR) per month | Gross monthly income | Positive number. Generated values are whole rupees from 20,000–200,000; the imputed median may be ₹114,254.50 | No | Raw C018 and C027 are `null`; the clean value is the median, **₹114,254.50**. Missing income is not valid — it was repaired, not ignored. |
| `credit_score` | Number (integer) | Points | Credit bureau score | Integer 300–850 inclusive | No | Raw C012 is 950; the clean value is capped at 850. |
| `created_at` | String | ISO date `YYYY-MM-DD` | Date the customer record was created | A valid calendar date | No | Stored as an ISO date string in this project (see Limitations). All records use `2026-01-01`. |

---

## 2. Loans collection

Collections: `loans_raw`, `loans_clean`

| Field | Type | Unit / format | Meaning | Allowed values | Missing allowed? | Notes |
|---|---|---|---|---|---|---|
| `loan_id` | String | `L` + 3 digits | Unique loan identifier | `L001`–`L079` in the clean data | No | Primary key. L080 is removed because it has a broken customer reference. |
| `customer_id` | String | `C` + 3 digits | Reference to the customer who owns the loan | Must exist in the customers collection | No | Logical foreign key. Raw L080 uses `"C999"`, which does not exist. |
| `loan_type` | String | Category | Loan product | `Personal`, `Home`, `Auto`, `Education` | No | Raw L007 uses `"home"` and L019 uses `"PERSONAL"`; both are normalised. |
| `amount` | Number (integer) | Indian Rupees (INR) | Total loan principal | Positive number. In this synthetic dataset: 150,000–2,500,000 | No | Raw L031 stores the amount as a string; the clean value is numeric. |
| `interest_rate` | Number (decimal) | Percent per annum (%) | Annual interest rate | Positive number. In this synthetic dataset: 7.50–15.00 | No | Raw L044 is −2.5; the clean value is replaced with **10.5%**. |
| `status` | String | Category | Current loan status | `Active`, `Closed`, `Defaulted` | No | Every clean loan has one of these three values. |
| `repayments` | Array of documents | — | Installment schedule embedded in the loan | At least one repayment document | No | Embedded one-to-many relationship. See section 3. |

---

## 3. Embedded repayments document

`repayments` is an array inside each loan document.

| Field | Type | Unit / format | Meaning | Allowed values | Missing allowed? | Notes |
|---|---|---|---|---|---|---|
| `installment_no` | Number (integer) | Sequence number | Position of the installment in the schedule | `1` … `n`, in order | No | Checked against the array position. |
| `due_date` | String | ISO date `YYYY-MM-DD` | Date the installment is due | A valid calendar date | No | Stored as an ISO date string. |
| `amount` | Number (integer) | Indian Rupees (INR) | Amount payable for this installment | Positive number | No | `round(loan amount / number of installments)`. The sum is checked against the loan amount, allowing for rounding. |
| `status` | String | Category | Repayment state | `Paid`, `Late`, `Pending` | No | — |
| `paid_date` | String or `null` | ISO date `YYYY-MM-DD` or `null` | Date the installment was actually paid | A valid calendar date when status is `Paid` or `Late`; `null` when status is `Pending` | Yes, but **only** for `Pending` | For `Paid`, `paid_date` must be on or before `due_date`. For `Late`, it must be after `due_date`. |

---

## 4. Missing-value policy

| Situation | Is missing valid? | Treatment |
|---|---|---|
| Missing `customer_id`, `name`, `city`, `credit_score`, `created_at` | No | Record would be rejected / repaired. None were missing in this dataset. |
| Missing `monthly_income` | No | Median imputation: **₹114,254.50** (2 records). |
| Missing `customer_id`, `loan_id`, `loan_type`, `amount`, `interest_rate`, `status` on a loan | No | Record would be rejected / repaired. None were missing. |
| Missing `repayments` array | No | It is a required embedded array. None were missing. |
| Missing `paid_date` on a **Pending** installment | Yes | `null` is the documented meaning: not paid yet. |
| Missing `paid_date` on a **Paid** or **Late** installment | No | Treated as a date error. None were found. |
| Empty string `""` | No | Treated as missing. None were found. |

Null and absent values are both treated as missing. The cleaning script repairs
missing income with the median and records the number of affected rows.

---

## 5. Relationships

**Customer → Loan (one-to-many, referenced)**

- One customer can have many loans.
- Each loan belongs to exactly one customer.
- The link is the `customer_id` field in the loan document.
- MongoDB does not enforce foreign keys, so the cleaning script checks every
  loan reference against the customer collection.

**Loan → Repayments (one-to-many, embedded)**

- One loan has multiple repayment installments.
- The installments are stored inside the loan document in `repayments`.
- They are always read together with their parent loan, so embedding avoids a
  separate collection and an extra join.

See `relationship_model.md` for the diagram and the embed-vs-reference reasoning.

---

## 6. Raw versus clean collections

| Collection | Purpose | Record count |
|---|---|---:|
| `customers_raw` | Original generated data with deliberate problems | 51 |
| `loans_raw` | Original generated data with deliberate problems | 80 |
| `customers_clean` | Validated data after cleaning | 50 |
| `loans_clean` | Validated data after cleaning | 79 |

---

## 7. Data-quality rules checked

1. `customer_id` is unique.
2. `loan_id` is unique.
3. Every loan `customer_id` exists in the customers collection.
4. `monthly_income` is a positive number.
5. `credit_score` is an integer from 300 to 850.
6. `city` belongs to the approved list and uses consistent capitalisation.
7. `loan_type` belongs to the approved list.
8. `loan_type` and `status` values are valid categories.
9. `amount` is numeric and positive.
10. `interest_rate` is numeric and positive.
11. `created_at`, `due_date` and `paid_date` are valid ISO calendar dates.
12. `paid_date` agrees with the repayment `status`.
13. `installment_no` runs from 1 to n without gaps.
14. Repayment amounts add up to the loan amount, allowing for rounding.

The results of every check, including the checks that found zero problems, are
recorded in `cleaning_log.md`.
