// ================================================================
// BDMA ASSIGNMENT 1
// Bank Loan Operations Database
// File: 03_queries.js
//
// Demonstrates MongoDB basics on the CLEAN collections:
//   - find / filters
//   - projections
//   - sorting
//   - counts
//   - aggregation ($group, $avg, $sum, $size)
//   - relationship-aware queries ($lookup, $unwind)
//
// Each query is followed by a short interpretation of its output.
// ================================================================

(function () {

  const loanDb = db.getSiblingDB("bank_loan_assignment1");

  print("\n==================================");
  print("BANK LOAN DATABASE - QUERY RESULTS");
  print("==================================");

  // ------------------------------------------------------------
  // QUERY 1: Display first 5 customers
  // ------------------------------------------------------------
  print("\nQUERY 1: Display first 5 customers");
  print("Interpretation: confirms the clean customer documents and their fields.");

  printjson(
    loanDb.customers_clean.find().limit(5).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 2: Filter + projection
  // ------------------------------------------------------------
  print("\nQUERY 2: Customers from Delhi");
  print("Interpretation: filters on city and projects only the needed fields.");

  printjson(
    loanDb.customers_clean.find(
      { city: "Delhi" },
      { _id: 0, customer_id: 1, name: 1, city: 1 }
    ).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 3: Filter + sort
  // ------------------------------------------------------------
  print("\nQUERY 3: Customers with credit score above 750");
  print("Interpretation: shows high-credit customers; C012 is capped at 850 after cleaning.");

  printjson(
    loanDb.customers_clean.find(
      { credit_score: { $gt: 750 } },
      { _id: 0, customer_id: 1, name: 1, credit_score: 1 }
    ).sort({ credit_score: -1 }).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 4: Sort + limit
  // ------------------------------------------------------------
  print("\nQUERY 4: Top 5 customers by monthly income");
  print("Interpretation: ranks customers by income, highest first.");

  printjson(
    loanDb.customers_clean.find(
      {},
      { _id: 0, customer_id: 1, name: 1, monthly_income: 1 }
    ).sort({ monthly_income: -1 }).limit(5).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 5: Count
  // ------------------------------------------------------------
  print("\nQUERY 5: Total number of customers");
  print("Interpretation: should equal 50 after removing the duplicate C001.");

  print(loanDb.customers_clean.countDocuments());

  // ------------------------------------------------------------
  // QUERY 6: Filter on loan status
  // ------------------------------------------------------------
  print("\nQUERY 6: Active loans");
  print("Interpretation: returns every loan whose status is Active, including its embedded repayments.");

  printjson(
    loanDb.loans_clean.find(
      { status: "Active" }
    ).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 7: Numeric range filter + projection + sort
  // ------------------------------------------------------------
  print("\nQUERY 7: Loans above Rs. 1,500,000");
  print("Interpretation: high-value loans, largest first.");

  printjson(
    loanDb.loans_clean.find(
      { amount: { $gt: 1500000 } },
      { _id: 0, loan_id: 1, customer_id: 1, amount: 1 }
    ).sort({ amount: -1 }).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 8: Group + count
  // ------------------------------------------------------------
  print("\nQUERY 8: Loan count by status");
  print("Interpretation: the three status counts must add up to 79 clean loans.");

  printjson(
    loanDb.loans_clean.aggregate([
      {
        $group: {
          _id: "$status",
          total_loans: { $sum: 1 }
        }
      },
      {
        $sort: { total_loans: -1 }
      }
    ]).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 9: Group + average
  // ------------------------------------------------------------
  print("\nQUERY 9: Average loan amount by loan type");
  print("Interpretation: compares the average size of each loan product.");

  printjson(
    loanDb.loans_clean.aggregate([
      {
        $group: {
          _id: "$loan_type",
          average_amount: { $avg: "$amount" },
          total_loans: { $sum: 1 }
        }
      },
      {
        $sort: { average_amount: -1 }
      }
    ]).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 10: Relationship-aware join (referenced data)
  // ------------------------------------------------------------
  print("\nQUERY 10: Loans with customer information");
  print("Interpretation: $lookup joins each loan to its customer through customer_id.");

  printjson(
    loanDb.loans_clean.aggregate([
      {
        $lookup: {
          from: "customers_clean",
          localField: "customer_id",
          foreignField: "customer_id",
          as: "customer_details"
        }
      },
      {
        $unwind: "$customer_details"
      },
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
      {
        $limit: 10
      }
    ]).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 11: Embedded array + unwind + group
  // ------------------------------------------------------------
  print("\nQUERY 11: Repayment status analysis");
  print("Interpretation: $unwind expands the embedded repayments so their counts and totals can be grouped.");

  printjson(
    loanDb.loans_clean.aggregate([
      {
        $unwind: "$repayments"
      },
      {
        $group: {
          _id: "$repayments.status",
          total_repayments: { $sum: 1 },
          total_amount: { $sum: "$repayments.amount" }
        }
      },
      {
        $sort: { total_repayments: -1 }
      }
    ]).toArray()
  );

  // ------------------------------------------------------------
  // QUERY 12: Reverse relationship-aware query
  // ------------------------------------------------------------
  print("\nQUERY 12: Number of loans per customer");
  print("Interpretation: reverse $lookup counts loans per customer, including customers with zero loans.");

  printjson(
    loanDb.customers_clean.aggregate([
      {
        $lookup: {
          from: "loans_clean",
          localField: "customer_id",
          foreignField: "customer_id",
          as: "customer_loans"
        }
      },
      {
        $project: {
          _id: 0,
          customer_id: 1,
          name: 1,
          total_loans: {
            $size: "$customer_loans"
          },
          total_loan_amount: {
            $sum: "$customer_loans.amount"
          }
        }
      },
      {
        $sort: { total_loans: -1 }
      },
      {
        $limit: 10
      }
    ]).toArray()
  );

  print("\n==================================");
  print("ALL 12 QUERIES EXECUTED SUCCESSFULLY");
  print("==================================");

})();
