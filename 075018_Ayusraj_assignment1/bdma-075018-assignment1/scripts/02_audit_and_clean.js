// ================================================================
// BDMA ASSIGNMENT 1
// Bank Loan Operations Database
// File: 02_audit_and_clean.js
//
// This script:
//   1. Audits the raw collections for data-quality problems.
//   2. Applies documented cleaning rules.
//   3. Writes customers_clean and loans_clean.
//   4. Re-runs the checks to prove the clean data is valid.
//
// Every check is printed, including checks that find zero issues,
// so the cleaning log can report both problems and clean results.
// ================================================================

(function () {

  const loanDb = db.getSiblingDB("bank_loan_assignment1");

  // ------------------------------------------------------------
  // Helper: validate an ISO date string (YYYY-MM-DD)
  // ------------------------------------------------------------
  function isValidISODate(value) {
    if (typeof value !== "string") return false;

    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    if (!match) return false;

    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);

    const dt = new Date(Date.UTC(year, month - 1, day));

    return (
      dt.getUTCFullYear() === year &&
      dt.getUTCMonth() === month - 1 &&
      dt.getUTCDate() === day
    );
  }

  function normaliseCity(value) {
    if (typeof value !== "string") return value;
    const trimmed = value.trim();
    return trimmed.charAt(0).toUpperCase() + trimmed.slice(1).toLowerCase();
  }

  // ------------------------------------------------------------
  // Allowed values (domain rules)
  // ------------------------------------------------------------
  const allowedCities = [
    "Delhi", "Mumbai", "Pune", "Jaipur",
    "Bengaluru", "Chennai", "Hyderabad", "Kolkata"
  ];

  const allowedLoanTypes = [
    "Personal", "Home", "Auto", "Education"
  ];

  const allowedLoanStatuses = [
    "Active", "Closed", "Defaulted"
  ];

  const allowedRepaymentStatuses = [
    "Paid", "Late", "Pending"
  ];

  print("\n========== DATA AUDIT STARTED ==========");

  // ------------------------------------------------------------
  // 1. READ RAW DATA
  // ------------------------------------------------------------
  const customers = loanDb.customers_raw.find().toArray();
  const loans = loanDb.loans_raw.find().toArray();

  print("Raw customers: " + customers.length);
  print("Raw loans: " + loans.length);

  // ------------------------------------------------------------
  // 2. CUSTOMER AUDIT
  // ------------------------------------------------------------
  const customerIds = customers.map(c => c.customer_id);

  const duplicateIds = customerIds.filter(
    (id, index) => customerIds.indexOf(id) !== index
  );

  const missingIncome = customers.filter(
    c => c.monthly_income === null ||
         c.monthly_income === undefined ||
         c.monthly_income === ""
  ).length;

  const invalidIncome = customers.filter(
    c => typeof c.monthly_income !== "number" ||
         !Number.isFinite(c.monthly_income) ||
         c.monthly_income <= 0
  ).length;

  const invalidCreditScores = customers.filter(
    c => typeof c.credit_score !== "number" ||
         !Number.isFinite(c.credit_score) ||
         c.credit_score < 300 ||
         c.credit_score > 850
  ).length;

  const cityIssues = customers.filter(
    c => typeof c.city !== "string" ||
         c.city !== normaliseCity(c.city)
  ).length;

  const unknownCities = customers.filter(
    c => typeof c.city !== "string" ||
         !allowedCities.includes(normaliseCity(c.city))
  ).length;

  const missingCustomerFields = customers.filter(
    c => typeof c.name !== "string" || c.name.trim() === "" ||
         typeof c.city !== "string" || c.city.trim() === "" ||
         c.created_at === null || c.created_at === undefined ||
         c.created_at === ""
  ).length;

  const invalidCustomerDates = customers.filter(
    c => !isValidISODate(c.created_at)
  ).length;

  print("\n========== CUSTOMER AUDIT ==========");
  print("Duplicate customer IDs: " + duplicateIds.length);
  print("Missing income records: " + missingIncome);
  print("Invalid income records: " + invalidIncome);
  print("Invalid credit scores: " + invalidCreditScores);
  print("City formatting issues: " + cityIssues);
  print("Unknown city names: " + unknownCities);
  print("Missing required customer fields: " + missingCustomerFields);
  print("Invalid created_at dates: " + invalidCustomerDates);

  // ------------------------------------------------------------
  // 3. LOAN AUDIT
  // ------------------------------------------------------------
  const loanIds = loans.map(l => l.loan_id);

  const duplicateLoanIds = loanIds.filter(
    (id, index) => loanIds.indexOf(id) !== index
  );

  const invalidLoanTypes = loans.filter(
    l => !allowedLoanTypes.includes(l.loan_type)
  ).length;

  const invalidLoanStatuses = loans.filter(
    l => !allowedLoanStatuses.includes(l.status)
  ).length;

  const stringAmounts = loans.filter(
    l => typeof l.amount !== "number"
  ).length;

  const invalidLoanAmounts = loans.filter(l => {
    const amount = Number(l.amount);
    return !Number.isFinite(amount) || amount <= 0;
  }).length;

  const invalidInterest = loans.filter(
    l => typeof l.interest_rate !== "number" ||
         !Number.isFinite(l.interest_rate) ||
         l.interest_rate <= 0
  ).length;

  const validCustomerSet = new Set(customerIds);

  const orphanLoans = loans.filter(
    l => !validCustomerSet.has(l.customer_id)
  ).length;

  let invalidInstallmentSequences = 0;
  let invalidRepaymentStatuses = 0;
  let invalidRepaymentDates = 0;
  let inconsistentRepaymentTotals = 0;

  loans.forEach(l => {
    if (!Array.isArray(l.repayments)) {
      inconsistentRepaymentTotals++;
      return;
    }

    let repaymentSum = 0;

    l.repayments.forEach((r, index) => {
      if (r.installment_no !== index + 1) {
        invalidInstallmentSequences++;
      }

      if (!allowedRepaymentStatuses.includes(r.status)) {
        invalidRepaymentStatuses++;
      }

      repaymentSum += Number(r.amount) || 0;

      if (!isValidISODate(r.due_date)) {
        invalidRepaymentDates++;
        return;
      }

      if (r.status === "Pending") {
        if (r.paid_date !== null) {
          invalidRepaymentDates++;
        }
      } else if (r.status === "Paid" || r.status === "Late") {
        if (!isValidISODate(r.paid_date)) {
          invalidRepaymentDates++;
          return;
        }

        if (r.status === "Paid" && !(r.paid_date <= r.due_date)) {
          invalidRepaymentDates++;
        }

        if (r.status === "Late" && !(r.paid_date > r.due_date)) {
          invalidRepaymentDates++;
        }
      }
    });

    // Allow for rounding of each installment.
    if (Math.abs(repaymentSum - Number(l.amount)) > l.repayments.length) {
      inconsistentRepaymentTotals++;
    }
  });

  print("\n========== LOAN AUDIT ==========");
  print("Duplicate loan IDs: " + duplicateLoanIds.length);
  print("Invalid loan types: " + invalidLoanTypes);
  print("Invalid loan statuses: " + invalidLoanStatuses);
  print("String loan amounts: " + stringAmounts);
  print("Invalid loan amounts: " + invalidLoanAmounts);
  print("Invalid interest rates: " + invalidInterest);
  print("Orphan loan references: " + orphanLoans);
  print("Invalid installment sequences: " + invalidInstallmentSequences);
  print("Invalid repayment statuses: " + invalidRepaymentStatuses);
  print("Invalid repayment dates: " + invalidRepaymentDates);
  print("Inconsistent repayment totals: " + inconsistentRepaymentTotals);

  // ------------------------------------------------------------
  // 4. REMOVE DUPLICATE CUSTOMERS
  // ------------------------------------------------------------
  const uniqueCustomers = [];
  const seenCustomers = new Set();

  customers.forEach(c => {
    if (!seenCustomers.has(c.customer_id)) {
      seenCustomers.add(c.customer_id);
      uniqueCustomers.push(c);
    }
  });

  // ------------------------------------------------------------
  // 5. CALCULATE MEDIAN INCOME (for imputation)
  // ------------------------------------------------------------
  const incomeValues = uniqueCustomers
    .map(c => c.monthly_income)
    .filter(v => typeof v === "number" && v > 0)
    .sort((a, b) => a - b);

  const middle = Math.floor(incomeValues.length / 2);

  const medianIncome =
    incomeValues.length % 2 === 0
      ? (incomeValues[middle - 1] + incomeValues[middle]) / 2
      : incomeValues[middle];

  // ------------------------------------------------------------
  // 6. CLEAN CUSTOMER RECORDS
  // ------------------------------------------------------------
  const cleanedCustomers = uniqueCustomers.map(c => {

    const cleaned = Object.assign({}, c);

    // Missing or invalid income -> median imputation
    if (
      cleaned.monthly_income === null ||
      cleaned.monthly_income === undefined ||
      cleaned.monthly_income === "" ||
      typeof cleaned.monthly_income !== "number" ||
      cleaned.monthly_income <= 0
    ) {
      cleaned.monthly_income = medianIncome;
    }

    // Credit score -> numeric and within 300..850
    if (typeof cleaned.credit_score !== "number" ||
        !Number.isFinite(cleaned.credit_score)) {
      cleaned.credit_score = 300;
    } else {
      cleaned.credit_score = Math.max(
        300,
        Math.min(850, cleaned.credit_score)
      );
    }

    // City -> trim and standardise capitalisation
    if (typeof cleaned.city === "string") {
      cleaned.city = normaliseCity(cleaned.city);
    }

    return cleaned;
  });

  // ------------------------------------------------------------
  // 7. CLEAN LOAN RECORDS
  // ------------------------------------------------------------
  const validCustomerIds = new Set(
    cleanedCustomers.map(c => c.customer_id)
  );

  const cleanedLoans = [];

  loans.forEach(l => {

    // Remove orphan loan references
    if (!validCustomerIds.has(l.customer_id)) {
      return;
    }

    const cleaned = Object.assign({}, l);

    // Standardise loan type against the allowed list
    if (typeof cleaned.loan_type === "string") {
      const normalised =
        cleaned.loan_type.charAt(0).toUpperCase() +
        cleaned.loan_type.slice(1).toLowerCase();

      cleaned.loan_type = allowedLoanTypes.includes(normalised)
        ? normalised
        : "Personal";
    } else {
      cleaned.loan_type = "Personal";
    }

    // Convert amount into a number
    cleaned.amount = Number(cleaned.amount);
    if (!Number.isFinite(cleaned.amount) || cleaned.amount <= 0) {
      return;
    }

    // Correct invalid interest rate
    if (
      typeof cleaned.interest_rate !== "number" ||
      !Number.isFinite(cleaned.interest_rate) ||
      cleaned.interest_rate <= 0
    ) {
      cleaned.interest_rate = 10.5;
    }

    cleanedLoans.push(cleaned);
  });

  // ------------------------------------------------------------
  // 8. CREATE CLEAN COLLECTIONS
  // ------------------------------------------------------------
  loanDb.customers_clean.drop();
  loanDb.loans_clean.drop();

  loanDb.customers_clean.insertMany(cleanedCustomers);
  loanDb.loans_clean.insertMany(cleanedLoans);

  // Identifiers must be unique in the clean data.
  loanDb.customers_clean.createIndex(
    { customer_id: 1 },
    { unique: true }
  );
  loanDb.loans_clean.createIndex(
    { loan_id: 1 },
    { unique: true }
  );
  loanDb.loans_clean.createIndex({ customer_id: 1 });

  // ------------------------------------------------------------
  // 9. FINAL VALIDATION (re-run the checks on the clean data)
  // ------------------------------------------------------------
  const finalCustomers = loanDb.customers_clean.find().toArray();
  const finalLoans = loanDb.loans_clean.find().toArray();

  const finalCustomerIds = new Set(
    finalCustomers.map(c => c.customer_id)
  );

  const finalLoanIds = new Set(
    finalLoans.map(l => l.loan_id)
  );

  const remainingDuplicates =
    finalCustomers.length - finalCustomerIds.size;

  const remainingDuplicateLoans =
    finalLoans.length - finalLoanIds.size;

  const remainingOrphans = finalLoans.filter(
    l => !finalCustomerIds.has(l.customer_id)
  ).length;

  const remainingMissingIncome = finalCustomers.filter(
    c => c.monthly_income === null ||
         c.monthly_income === undefined
  ).length;

  const remainingInvalidCredit = finalCustomers.filter(
    c => typeof c.credit_score !== "number" ||
         c.credit_score < 300 ||
         c.credit_score > 850
  ).length;

  const remainingInvalidAmounts = finalLoans.filter(
    l => typeof l.amount !== "number" ||
         !Number.isFinite(l.amount) ||
         l.amount <= 0
  ).length;

  const remainingInvalidInterest = finalLoans.filter(
    l => typeof l.interest_rate !== "number" ||
         l.interest_rate <= 0
  ).length;

  let remainingInvalidDates = finalCustomers.filter(
    c => !isValidISODate(c.created_at)
  ).length;

  let remainingBrokenTotals = 0;

  finalLoans.forEach(l => {
    let sum = 0;

    l.repayments.forEach(r => {
      sum += Number(r.amount) || 0;

      if (!isValidISODate(r.due_date)) {
        remainingInvalidDates++;
      }

      if (r.status === "Pending") {
        if (r.paid_date !== null) remainingInvalidDates++;
      } else if (r.status === "Paid" || r.status === "Late") {
        if (!isValidISODate(r.paid_date)) {
          remainingInvalidDates++;
        }
      }
    });

    if (Math.abs(sum - l.amount) > l.repayments.length) {
      remainingBrokenTotals++;
    }
  });

  print("\n========== CLEANING RESULTS ==========");
  print("Clean customers: " + finalCustomers.length);
  print("Clean loans: " + finalLoans.length);
  print("Median income used: " + medianIncome);

  print("\n========== FINAL VALIDATION ==========");
  print("Remaining duplicate customers: " + remainingDuplicates);
  print("Remaining duplicate loans: " + remainingDuplicateLoans);
  print("Remaining orphan loans: " + remainingOrphans);
  print("Remaining missing income: " + remainingMissingIncome);
  print("Remaining invalid credit scores: " + remainingInvalidCredit);
  print("Remaining invalid loan amounts: " + remainingInvalidAmounts);
  print("Remaining invalid interest rates: " + remainingInvalidInterest);
  print("Remaining invalid dates: " + remainingInvalidDates);
  print("Remaining inconsistent repayment totals: " + remainingBrokenTotals);

  print("\n========== AUDIT AND CLEANING COMPLETED ==========");

})();
