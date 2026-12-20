# Cleaning and Validation Log

## Bank Loan Operations Database

**Student:** Ayush Raj — 075018
**Database:** `bank_loan_assignment1`
**Scripts:** `scripts/01_generate_raw.js`, `scripts/02_audit_and_clean.js`
**Full console evidence:** `outputs/02_audit_and_clean_output.txt`

This log records what was checked, what was found, what was changed, and the
counts before and after cleaning. Checks that found nothing are also recorded,
because a clean result is evidence too.

---

## 1. Dataset before and after

| Collection | Before (raw) | After (clean) | Change |
|---|---:|---:|---|
| Customers | 51 | 50 | 1 duplicate removed |
| Loans | 80 | 79 | 1 orphan loan removed |
| Embedded repayments | 274 | 272 | 2 removed with orphan loan L080 |

The raw collections keep the original problem records for comparison. All
queries use the clean collections.

---

## 2. Problems found and fixed

| # | Check | Before | What was found | Action taken | After | Reason |
|---|---|---:|---|---|---:|---|
| 1 | Duplicate customer key | 51 docs / 50 unique | C001 appeared twice (1 duplicate) | Kept the first C001, removed the second | 50 docs / 50 unique; 0 remaining | `customer_id` must be unique |
| 2 | Missing `monthly_income` | 2 records | C018 and C027 had `null` income | Replaced both with the median income, ₹114,254.50 | 0 missing | Income is required; median is robust to outliers |
| 3 | Invalid `credit_score` | 1 record | C012 had 950, above the 300–850 range | Capped at 850 | 0 outside 300–850 | Domain range is 300–850 |
| 4 | City formatting / category variant | 1 record | C005 stored `"delhi"` | Standardised to `"Delhi"` | 0 formatting issues; 0 unknown cities | Categories must match the approved list |
| 5 | Invalid `loan_type` | 2 records | L007 = `"home"`, L019 = `"PERSONAL"` | Normalised to `"Home"` and `"Personal"` | 0 invalid types | Only Personal, Home, Auto, Education are allowed |
| 6 | Inconsistent amount type | 1 record | L031 stored the amount as a string | Converted to a number | 0 string amounts; 0 invalid amounts | Amount must be numeric for comparisons and `$avg` |
| 7 | Invalid `interest_rate` | 1 record | L044 had −2.5 | Replaced with 10.5% | 0 invalid rates | Interest cannot be negative |
| 8 | Broken reference / orphan | 1 loan | L080 referenced `C999`, which does not exist | Excluded L080 from the clean loans | 0 orphan loans | Every loan must belong to a real customer |

**Summary:** 8 issue types, 10 affected records (the duplicate adds one extra
customer document), all repaired or removed. No valid records were dropped.

---

## 3. Checks that found zero problems (raw data)

These checks were run before cleaning. A zero result is recorded rather than
inventing an error.

| Check | Result |
|---|---:|
| Duplicate loan IDs | 0 |
| Invalid loan amounts (non-numeric or ≤ 0) | 0 |
| Invalid loan statuses (not Active / Closed / Defaulted) | 0 |
| Unknown city names (outside the approved list) | 0 |
| Missing required customer fields (name / city / created_at) | 0 |
| Invalid `created_at` dates | 0 |
| Invalid installment sequence numbers | 0 |
| Invalid repayment statuses (not Paid / Late / Pending) | 0 |
| Invalid repayment dates | 0 |
| Inconsistent repayment totals (sum ≠ loan amount) | 0 |

The one string amount (L031) is reported separately under inconsistent types; it
converts to a valid positive number, so it is not counted as an invalid amount.

---

## 4. Date validation

Dates are stored as ISO strings (`YYYY-MM-DD`). The audit validates them as real
calendar dates, not just text.

Rules applied:

1. `created_at` must be a valid ISO date.
2. `due_date` must be a valid ISO date.
3. If repayment status is `Pending`, `paid_date` must be `null`.
4. If status is `Paid`, `paid_date` must be valid and on or before `due_date`.
5. If status is `Late`, `paid_date` must be valid and after `due_date`.

| Check | Result before | Result after |
|---|---:|---:|
| Invalid `created_at` dates | 0 | 0 |
| Invalid repayment dates or status/date conflicts | 0 | 0 |

No date repair was needed. The rules are still enforced in the final validation.

---

## 5. Before/after reconciliation

The counts reconcile exactly:

- **Customers:** 51 raw − 1 duplicate = **50 clean**
- **Loans:** 80 raw − 1 orphan = **79 clean**
- **Query 8 (loan count by status):** 32 Defaulted + 28 Closed + 19 Active = **79**
- **Query 9 (loans by type):** 17 Auto + 21 Personal + 16 Education + 25 Home = **79**
- **Median income:** 50 unique customers − 2 missing = 48 valid incomes;
  the median is the average of the 24th and 25th sorted values = **₹114,254.50**

These totals are produced by the scripts, not typed by hand.

---

## 6. Final validation on the clean data

| Validation check | Result |
|---|---:|
| Clean customers | 50 |
| Clean loans | 79 |
| Remaining duplicate customers | 0 |
| Remaining duplicate loans | 0 |
| Remaining orphan loans | 0 |
| Remaining missing income | 0 |
| Remaining invalid credit scores | 0 |
| Remaining invalid loan amounts | 0 |
| Remaining invalid interest rates | 0 |
| Remaining invalid dates | 0 |
| Remaining inconsistent repayment totals | 0 |

---

## 7. How to reproduce

```bash
mongosh --file scripts/01_generate_raw.js
mongosh --file scripts/02_audit_and_clean.js
mongosh --file scripts/03_queries.js
```

The generator uses seed `20261212`, so it produces the same raw data every time.
The audit output is saved in `outputs/02_audit_and_clean_output.txt`.
