# Data source, licence and generation rules

## What this data is — and is not

This is a **fully synthetic** e-commerce order dataset generated for this assignment. It is **not** a sample of Amazon, Flipkart, Olist or any real company's orders, and no real customer data was used. Every finding in the submission describes *this generated dataset*; none should be read as a fact about a real market.

**Why synthetic data was chosen**

1. Public e-commerce datasets either require account acceptance (Kaggle), carry unclear redistribution terms, or contain fields that do not support both a delivery-rate question and an installment-risk question.
2. A generated dataset makes the data-generating process inspectable: the pipeline, the injected defects and the expected relationships are all reproducible from a seed.
3. The course requires synthetic data to be labelled and its generation rules documented. That is done here.

**Licence:** the data and scripts in this folder are released with the submission for marking, under a CC0-style public-domain dedication. There are no privacy, consent or commercial restrictions because there are no real people or transactions.

## Identity and scope

| Item | Value |
| --- | --- |
| Generator | `scripts/generate_data.py` |
| Seed | `20241213` (reproducible) |
| Period | Orders placed 2024-01-01 to 2024-12-30; deliveries may fall in January 2025 |
| Raw order documents | 12,150 (12,000 unique orders + 150 exact duplicates) |
| Products | 160 (20 per category, 8 categories) |
| Customer pool | 3,200 synthetic customers |
| Currency | Indian rupees (INR) |
| One order record | One order with embedded customer snapshot, 1–3 item lines and one payment summary |

## Generation rules

| Element | Rule |
| --- | --- |
| `order_id` | Sequential `ORD-2024-NNNNNN` |
| `order_date` | Uniform over the 2024 period |
| `customer` | Sampled from 3,200 customers; state distribution weighted toward SP, RJ, MG, RS, PR |
| `items` | 1–3 lines; product sampled from 8 categories; quantity 1–3; unit price = list price × 0.85–1.15; freight ₹15–90 |
| `payment.type` | credit_card 55%, boleto 22%, debit_card 15%, voucher 8% |
| `payment.installments` | 1–10 on credit cards (weighted toward 1); 1 for all other instruments |
| `payment.total` | Σ(quantity × unit_price + freight) |
| `status` | Delivered / cancelled / unavailable / shipped / processing. Orders placed after 2024-12-15 cannot yet be delivered |
| Delivery dates | Promise = order + 3–12 days; late probability ≈ 22% × state factor (1.7 in AM/PA, 0.85 in SP/SC); late by 1–18 days |
| `review_score` | 1–5; lower distribution when late; ~18% missing on delivered orders; most non-delivered orders have no review |
| Cancellation | Probability rises with installment band: 4.5% at 1, 6.5% at 2–3, 9.5% at 4–6, 13% at 7–10, then adjusted by payment type |

The generator writes these rules and the injected-defect counts to `data/raw/_generation_manifest.json`.

## Deliberate defects (so cleaning is a real exercise)

Confirmed issues are injected into the raw files, then documented and repaired in `cleaning_log.md`:

| Defect | Records touched (intended) |
| --- | ---: |
| Exact duplicate documents (same `order_id`) | 150 |
| Order IDs with leading/trailing spaces | 80 |
| Status values with extra spaces | 100 |
| State stored as a name or variant (`"Sao Paulo"`, `" S P "`) | 200 |
| `order_date` in DD/MM/YYYY | 120 |
| `delivered_date` in DD/MM/YYYY | 30 |
| Item category casing/spelling variants | 250 |
| Product category variants | 25 |
| Item category missing | 12 |
| Quantity below 1 | 30 |
| Unit price ≤ 0 | 20 |
| Product reference not in catalogue | 15 |
| Delivered date before order date | 20 |
| Review score outside 1–5 | 15 |
| Zero installments | 18 |
| Missing estimated date on a delivered order | 30 |
| Missing delivered date on a delivered order | 20 |
| `payment.total` inconsistent with items | 50 |

Observed counts differ slightly from intended counts where a record was touched twice or was duplicated; the observed counts are what `cleaning_log.md` reports. No real errors were invented after the fact: every row in the log is measured by the cleaning script.

## Files

```text
data/
├── raw/
│   ├── orders_raw.json               12,150 documents, defects included
│   ├── products_raw.json             160 documents, category variants included
│   └── _generation_manifest.json     seed, rules, injected-defect counts
├── clean/
│   ├── orders.json                   11,972 cleaned documents (MongoDB import source)
│   ├── products.json                 160 cleaned products
│   └── _clean_summary.json           totals used in the write-up
└── README.md                         this file
```

The raw files are committed so the marker can re-run the cleaning and compare before/after counts. Nothing in this dataset is confidential.

## Regenerate from scratch

```bash
python scripts/generate_data.py
python scripts/clean_data.py
```

The seed makes the output byte-for-byte reproducible on the same Python version. The cleaned files are what `scripts/load_data.py` (or `mongoimport`) loads into MongoDB.
