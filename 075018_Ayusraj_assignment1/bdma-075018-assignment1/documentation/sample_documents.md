# Sample Documents

## Bank Loan Operations Database

This file shows real documents exported from MongoDB after the scripts were run.
The data is **synthetic** and does not describe real people or banks.
The internal `_id` field is omitted for readability.

One document in `customers_clean` represents **one customer**.
One document in `loans_clean` represents **one loan**, with its repayment
installments **embedded** in the `repayments` array.

---

## 1. Clean customer document (`customers_clean`, C001)

```json
{
  "customer_id": "C001",
  "name": "Arjun Sharma",
  "city": "Bengaluru",
  "monthly_income": 120211,
  "credit_score": 820,
  "created_at": "2026-01-01"
}
```

---

## 2. Clean loan document with embedded repayments (`loans_clean`, L001)

```json
{
  "loan_id": "L001",
  "customer_id": "C015",
  "loan_type": "Auto",
  "amount": 500875,
  "interest_rate": 10.71,
  "status": "Defaulted",
  "repayments": [
    {
      "installment_no": 1,
      "due_date": "2026-02-15",
      "amount": 100175,
      "status": "Paid",
      "paid_date": "2026-02-14"
    },
    {
      "installment_no": 2,
      "due_date": "2026-03-15",
      "amount": 100175,
      "status": "Late",
      "paid_date": "2026-03-18"
    },
    {
      "installment_no": 3,
      "due_date": "2026-04-15",
      "amount": 100175,
      "status": "Late",
      "paid_date": "2026-04-18"
    },
    {
      "installment_no": 4,
      "due_date": "2026-05-15",
      "amount": 100175,
      "status": "Late",
      "paid_date": "2026-05-18"
    },
    {
      "installment_no": 5,
      "due_date": "2026-06-15",
      "amount": 100175,
      "status": "Pending",
      "paid_date": null
    }
  ]
}
```

The `customer_id` field is the logical reference to `customers_clean`.
The `repayments` array is embedded because the installments belong to this loan.

---

## 3. Raw documents showing the deliberately injected problems

### 3.1 City category variant (`C005`, city = "delhi")

```json
{
  "customer_id": "C005",
  "name": "Amit Patel",
  "city": "delhi",
  "monthly_income": 32999,
  "credit_score": 716,
  "created_at": "2026-01-01"
}
```

### 3.2 Credit score outside the allowed range (`C012`, 950 > 850)

```json
{
  "customer_id": "C012",
  "name": "Vikram Jain",
  "city": "Pune",
  "monthly_income": 37914,
  "credit_score": 950,
  "created_at": "2026-01-01"
}
```

### 3.3 Missing monthly income (`C018`, null)

```json
{
  "customer_id": "C018",
  "name": "Isha Reddy",
  "city": "Pune",
  "monthly_income": null,
  "credit_score": 849,
  "created_at": "2026-01-01"
}
```

### 3.4 Duplicate customer key (C001 appears 2 times in `customers_raw`)

The duplicate is an exact copy of the first C001 document. The cleaning script
keeps the first occurrence and removes the second.

### 3.5 Loan type category variants

`L007` stores `"home"` and `L019` stores `"PERSONAL"`:

```json
{
  "L007": {
    "loan_id": "L007",
    "customer_id": "C048",
    "loan_type": "home",
    "amount": 295170,
    "interest_rate": 9.35,
    "status": "Active",
    "repayments": [
      {
        "installment_no": 1,
        "due_date": "2026-02-15",
        "amount": 147585,
        "status": "Late",
        "paid_date": "2026-02-18"
      },
      {
        "installment_no": 2,
        "due_date": "2026-03-15",
        "amount": 147585,
        "status": "Late",
        "paid_date": "2026-03-18"
      }
    ]
  },
  "L019": {
    "loan_id": "L019",
    "customer_id": "C043",
    "loan_type": "PERSONAL",
    "amount": 1257232,
    "interest_rate": 13.72,
    "status": "Defaulted",
    "repayments": [
      {
        "installment_no": 1,
        "due_date": "2026-02-15",
        "amount": 314308,
        "status": "Pending",
        "paid_date": null
      },
      {
        "installment_no": 2,
        "due_date": "2026-03-15",
        "amount": 314308,
        "status": "Late",
        "paid_date": "2026-03-18"
      },
      {
        "installment_no": 3,
        "due_date": "2026-04-15",
        "amount": 314308,
        "status": "Late",
        "paid_date": "2026-04-18"
      },
      {
        "installment_no": 4,
        "due_date": "2026-05-15",
        "amount": 314308,
        "status": "Late",
        "paid_date": "2026-05-18"
      }
    ]
  }
}
```

### 3.6 Amount stored as a string (`L031`)

```json
{
  "loan_id": "L031",
  "customer_id": "C045",
  "loan_type": "Auto",
  "amount": "870175",
  "interest_rate": 12.23,
  "status": "Closed",
  "repayments": [
    {
      "installment_no": 1,
      "due_date": "2026-02-15",
      "amount": 174035,
      "status": "Pending",
      "paid_date": null
    },
    {
      "installment_no": 2,
      "due_date": "2026-03-15",
      "amount": 174035,
      "status": "Pending",
      "paid_date": null
    },
    {
      "installment_no": 3,
      "due_date": "2026-04-15",
      "amount": 174035,
      "status": "Pending",
      "paid_date": null
    },
    {
      "installment_no": 4,
      "due_date": "2026-05-15",
      "amount": 174035,
      "status": "Paid",
      "paid_date": "2026-05-14"
    },
    {
      "installment_no": 5,
      "due_date": "2026-06-15",
      "amount": 174035,
      "status": "Paid",
      "paid_date": "2026-06-14"
    }
  ]
}
```

### 3.7 Invalid interest rate (`L044`, -2.5)

```json
{
  "loan_id": "L044",
  "customer_id": "C020",
  "loan_type": "Education",
  "amount": 1898975,
  "interest_rate": -2.5,
  "status": "Closed",
  "repayments": [
    {
      "installment_no": 1,
      "due_date": "2026-02-15",
      "amount": 949488,
      "status": "Paid",
      "paid_date": "2026-02-14"
    },
    {
      "installment_no": 2,
      "due_date": "2026-03-15",
      "amount": 949488,
      "status": "Pending",
      "paid_date": null
    }
  ]
}
```

### 3.8 Broken reference / orphan (`L080`, customer_id = "C999")

```json
{
  "loan_id": "L080",
  "customer_id": "C999",
  "loan_type": "Personal",
  "amount": 500000,
  "interest_rate": 10.5,
  "status": "Active",
  "repayments": [
    {
      "installment_no": 1,
      "due_date": "2026-02-15",
      "amount": 250000,
      "status": "Pending",
      "paid_date": null
    },
    {
      "installment_no": 2,
      "due_date": "2026-03-15",
      "amount": 250000,
      "status": "Pending",
      "paid_date": null
    }
  ]
}
```

`C999` does not exist in `customers_raw`, so this loan is removed during cleaning.
