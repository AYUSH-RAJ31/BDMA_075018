# Problem statements

Both problems use the same cleaned collection. They are deliberately different in **stakeholder, decision, population and metric**: P1 is a delivery-operations question about a rate across states; P2 is a payments-risk question about how cancellation risk changes with installment count. Two cuts of the same "count by category" would not be two business problems.

Owner for both: **Ayush Raj, 075018** (individual assignment).

---

## P1 — Where is late delivery concentrated, and does it show up in review scores?

| Element | Definition |
| --- | --- |
| **ID** | P1 |
| **Stakeholder** | Head of Logistics / last-mile operations |
| **Decision** | Where to add carrier capacity or lengthen the promised delivery window for the next planning quarter |
| **Question** | Which customer states have the highest late-delivery rate, and is lateness associated with lower review scores? |
| **Population** | Orders with `status = "delivered"`, a non-null `delivered_date` and a non-null `estimated_date` |
| **Period** | Orders placed 2024-01-01 to 2024-12-30 |
| **Metric** | Late-delivery rate: `late_orders ÷ delivered_orders_with_valid_dates × 100`, where `late = delivered_date > estimated_date` |
| **Fields** | `status`, `delivered_date`, `estimated_date`, `customer.state`, `review_score` |
| **Volume floor** | States with **≥ 200** delivered orders in the population are ranked |
| **Outputs** | `queries/01_problem1.js` → `outputs/01_problem1.json`; summary in `queries/04_facet_summary.js` |
| **Decision supported** | Reallocate capacity or adjust promise buffers in the highest-rate states, subject to volume |

**Why a volume floor of 200?** A rate computed on a handful of orders moves wildly. At a 20% rate and n = 200, the 95% confidence interval is roughly ±5.5 percentage points, so differences smaller than that should not drive a decision. Three states fall below the floor and are excluded from the ranking: AM (106 delivered), MT (156) and ES (165). They remain visible in the unfiltered output so the exclusion is auditable. The floor is a precision guard, not proof of significance; the ranking is descriptive.

**Why the review comparison is secondary.** It uses the same population and splits it by on-time vs late. It supports the *importance* of lateness but cannot establish that lateness caused the review. Review scores are missing for some orders, so the reviewed-order count is reported next to every average.

**What would change the answer:** a different promise-date policy (the denominator), carrier-specific data, or a cost per late order. None is available here.

---

## P2 — Does cancellation risk rise with the number of installments?

| Element | Definition |
| --- | --- |
| **ID** | P2 |
| **Stakeholder** | Head of Payments and Credit Risk |
| **Decision** | Whether to add a confirmation/eligibility step for high-installment orders, or cap the default maximum |
| **Question** | How does the cancellation rate vary across installment bands, once payment type is held constant? |
| **Population** | All orders with a usable payment summary (`payment.total > 0`, `payment.installments ≥ 1`) |
| **Period** | Orders placed 2024-01-01 to 2024-12-30 |
| **Metric** | Cancellation rate: `cancelled_orders ÷ orders_with_payment × 100`, where cancelled = `status = "cancelled"` |
| **Fields** | `payment.type`, `payment.installments`, `payment.total`, `status` |
| **Bands** | 1; 2–3; 4–6; 7–10 installments (`$bucket` boundaries 1, 2, 4, 7, 11) |
| **Volume floor** | Bands with **≥ 150** orders are reported |
| **Control** | The same bands are re-run on `payment.type = "credit_card"` only, because only credit cards can carry more than one installment |
| **Outputs** | `queries/02_problem2.js` → `outputs/02_problem2.json`; summary in `queries/04_facet_summary.js` |

**Numerator and denominator are not the same population as P1.** P1 can only use delivered orders; P2 must keep every order, because a cancelled order is precisely the outcome. Filtering to cancelled orders before grouping would make the denominator equal the numerator and every rate 100%. `unavailable` (stock-out) is retained in the denominator but **not** counted as a cancellation; that definitional choice is disclosed in the results and the alternative rate is reported in the README's limitations.

**Why the credit-card-only view matters.** Band 1 contains all boleto, voucher and debit-card orders, while bands 2–10 contain only credit-card orders. Comparing bands across all payment types therefore mixes instrument and installment effects. The credit-card-only cut removes that confound. It does not remove confounds such as basket value, customer history or product category — those remain limitations.

**Why bands rather than each installment count?** Individual counts (5, 8, 10 installments) fall below a defensible volume, and the business decision is a threshold ("approve above N installments"), so grouped bands match the decision. Boundaries were chosen to keep every band above 150 orders while remaining readable.

**What would change the answer:** controlling for order value and customer tenure; refund/chargeback outcomes; a policy that already treats high-installment orders differently. None is in this dataset.

---

## Mapping from problem to fields, checks and artefacts

| Requirement | P1 | P2 |
| --- | --- | --- |
| Fields that make it answerable | `status`, `delivered_date`, `estimated_date`, `customer.state` | `status`, `payment.installments`, `payment.type`, `payment.total` |
| Validation checks needed | dates parse, delivered not before order, status allowed, state canonical | installments ≥ 1, total > 0, total = item arithmetic, status allowed |
| Cleaning impact | 40 delivered orders missing a delivered date and 30 missing an estimate excluded; 20 delivered-before-order dates nullified | 18 zero-installment records repaired to 1; 87 payment totals recomputed |
| Query artefact | `queries/01_problem1.js` | `queries/02_problem2.js` |
| Reconciliation | `outputs/03_reconciliation.json` → `p1_delivery_rate` | `outputs/03_reconciliation.json` → `p2_cancellation_rate` |
| Expected headline | 2,012 late of 9,220 = 21.82% | 684 cancelled of 11,972 = 5.71% |
| Inference | `README.md` § P1 interpretation | `README.md` § P2 interpretation |

## Two decisions, two actions

- **P1 action:** reallocate last-mile capacity or add state-specific promise buffers in PA, CE, BA and PE.
- **P2 action:** add a confirmation step for 4+ installment credit-card orders, or cap the automatic maximum at 6.

If both recommendations were collapsed into "improve operations", the submission would have one problem, not two. The queries, metrics and owners are separate on purpose.
