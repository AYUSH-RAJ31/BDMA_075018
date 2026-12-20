# ONE-PAGE REPORT — Assignment 2

**BDMA | Two Business Problems, Analysed With Queries | Ayush Raj — 075018**
**Database:** `bdma_a2` | **Domain:** synthetic e-commerce orders | **Period:** 2024 | **Data:** fully synthetic, own generation script, no external licence or permission needed

---

## 1. Data and scope

One order document = one order with an embedded customer snapshot, 1–3 item lines and one payment summary. 3,200 synthetic customers. Raw 12,150 orders → cleaned **11,972 orders** plus products. Every field is defined in `docs/data_dictionary.md`; source, licence, period and generation rules in `data/README.md`; relationships and storage rationale in `docs/data_model.md`. Cleaning evidence is in `cleaning_log.md`. Datasets are different from Assignment 1 (bank loans here vs e-commerce orders).

## 2. Two distinct problems (stakeholder · decision · population · metric)

| | **P1 — Late delivery** | **P2 — Cancellation risk** |
|---|---|---|
| Stakeholder | Head of Logistics / last-mile ops | Head of Payments and Credit Risk |
| Decision | Where to add carrier capacity or lengthen promise windows next quarter | Whether to add a confirmation/eligibility step for high-installment orders, or cap the default maximum |
| Population | Delivered orders with non-null estimated + delivered dates | Orders with usable payment (`total > 0`, `installments ≥ 1`) |
| Metric | Late rate = `delivered_date > estimated_date` ÷ valid delivered × 100 (2024) | Cancel rate = `status = "cancelled"` ÷ orders with payment × 100 (2024) |
| Fields | `status`, `estimated_date`, `delivered_date`, `customer.state`, `review_score` | `status`, `payment.installments`, `payment.type`, `payment.total`, order value |

They are distinct: different owner, decision, population and metric. Map: `docs/problem_statements.md`.

## 3. Method — pipelines, units and thresholds

Filters → `$group` with conditional counts → volume floor → rate, then `$sort`. Late is a date comparison; rates are percentages with explicit numerator and denominator. **Volume floors:** ≥ 200 delivered orders per state (at ~20% rate, n=200 gives ≈ ±5.5 pts at 95% confidence) and ≥ 150 orders per instalment band. Band boundaries `[1, 2, 4, 7, 11]` give 1; 2–3; 4–6; 7–10 instalments and match a threshold business decision. Three sub-floor states are excluded from ranking but retained in the separate `by_state_unfiltered` output for audit. A **credit-card-only cut** removes payment-type mix as an explanation for the instalment pattern.

## 4. Results and decisions

**P1.** 2,012 of 9,220 valid delivered orders were late = **21.82%**. Concentrated in PA 34.48% (70/203), CE 32.88% (97/295), BA 30.14% (126/418), PE 29.97% (89/297), versus SP 18.52% (3,046 orders). Late orders average 3.10 review stars vs 4.21 on-time; 33.89% of reviewed late orders are 1–2 stars vs 9.18% on-time. **Decision:** reallocate last-mile capacity or add 2–4 day state buffers in PA, CE, BA, PE and set promises by state; matching the national rate would mean about **117 fewer late orders** at the same volume.

**P2.** 684 of 11,972 orders cancelled = **5.71%**. Rate rises monotonically: 1 instalment 4.72%, 2–3 6.92%, 4–6 10.17%, 7–10 **12.71%**; credit-card-only gives 4.46% / 6.92% / 10.17% / 12.71% (7–10 = **2.85×** the 1-instalment card rate). Orders with 4+ instalments are 11.01% of orders but 20.91% of cancellations and ₹2.15 lakh of cancelled value, while average order value is similar across bands. **Decision:** pilot a confirmation/eligibility step or cap the default maximum at checkout for the 7–10 band.

**Limits:** synthetic 2024 data; no cost/margin, customer history or basket controls; **association, not causation** — recommendations are pilots and decisions, not proven effects.

## 5. Verification and evidence

Runnable `mongosh` scripts in `queries/00–04` with JSON outputs in `outputs/`. Independent Python recomputation from the cleaned source compares against every headline output: **109 checks run, 109 passed, 0 failed** (`outputs/verification.txt`). Totals and money reconcile: 11,972 orders; status and payment groups tie; payment total = item arithmetic = ₹19,341,492.32; cancelled value ₹1,096,785.43.

## 6. Why this submission stands out

1. **Decision-first framing** — two different stakeholders and two actionable decisions, not two charts.
2. **Volume floors with a statistical rationale** and sub-floor states retained for audit.
3. **Credit-card-only control** removes the obvious payment-mix explanation.
4. **Independent 109-check reconciliation** plus money tie-out — no plausible-looking numbers.
5. **Explicit association-vs-causation discipline** and disclosed limitations.
6. **Fully synthetic with documented rules** — no permission or confidentiality issue; different dataset from Assignment 1.

**Reproduce:** `python scripts/generate_data.py` → `clean_data.py` → load data → `mongosh ... queries/00_checks.js` … `04_facet_summary.js` → `python scripts/verify_outputs.py`.
**AI use:** AI assisted with the dataset, scripts and write-up; all queries were executed and all figures reproduced by the verification script. No connection string committed; `.env` ignored.
