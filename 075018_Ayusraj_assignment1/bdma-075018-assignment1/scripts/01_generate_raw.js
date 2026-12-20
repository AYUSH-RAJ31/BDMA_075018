// ============================================================
// BDMA ASSIGNMENT 1
// Bank Loan Operations Database
// File: 01_generate_raw.js
//
// DATASET STATUS: SYNTHETIC
// Every customer, loan and repayment record is fabricated by this
// script. It does not describe real people, real banks or real
// transactions.
//
// GENERATION RULES
//   Seed             : 20261212 (Lehmer LCG: seed = seed * 16807 % 2147483647)
//   Customers        : 50 unique + 1 deliberate duplicate = 51 raw documents
//   Loans            : 79 generated + 1 deliberate orphan = 80 raw documents
//   customer_id      : "C" + zero-padded sequence 001..050
//   loan_id          : "L" + zero-padded sequence 001..080
//   name             : random first name + random last name
//   city             : one of Delhi, Mumbai, Pune, Jaipur, Bengaluru,
//                      Chennai, Hyderabad, Kolkata
//   monthly_income   : integer, 20,000 .. 200,000 INR per month
//   credit_score     : integer, 300 .. 850
//   created_at       : fixed ISO date "2026-01-01"
//   loan_type        : Personal, Home, Auto, Education
//   amount           : integer, 150,000 .. 2,500,000 INR
//   interest_rate    : 7.50 .. 15.00 percent per annum
//   status           : Active, Closed, Defaulted
//   repayments       : 2 .. 5 embedded installments per loan
//   installment_no   : 1 .. n
//   due_date         : 15th of month 02 .. 06, 2026 (ISO string)
//   repayment amount : round(loan amount / number of installments)
//   repayment status : Paid, Late, Pending
//   paid_date        : Paid -> due date minus 1 day
//                      Late -> due date plus 3 days
//                      Pending -> null
//
// INTENTIONALLY INJECTED DATA-QUALITY ISSUES (for the audit)
//   C005  city stored as "delhi"              (category/capitalisation variant)
//   C012  credit_score = 950                 (invalid range, max is 850)
//   C018  monthly_income = null              (missing value)
//   C027  monthly_income = null              (missing value)
//   C001  duplicated document                (duplicate key)
//   L007  loan_type = "home"                 (category variant)
//   L019  loan_type = "PERSONAL"             (category variant)
//   L031  amount stored as a string          (inconsistent type)
//   L044  interest_rate = -2.5               (invalid range)
//   L080  customer_id = "C999"               (broken reference / orphan)
// ============================================================

const loanDb = db.getSiblingDB("bank_loan_assignment1");

// Reproducible pseudo-random number generator
let seed = 20261212;

function rand() {
  seed = (seed * 16807) % 2147483647;
  return (seed - 1) / 2147483646;
}

function randInt(min, max) {
  return Math.floor(rand() * (max - min + 1)) + min;
}

function pick(arr) {
  return arr[Math.floor(rand() * arr.length)];
}

// Master data
const firstNames = [
  "Aarav", "Rohan", "Priya", "Ananya", "Rahul",
  "Neha", "Karan", "Simran", "Arjun", "Isha",
  "Vikram", "Pooja", "Amit", "Kavya", "Nikhil"
];

const lastNames = [
  "Sharma", "Verma", "Gupta", "Singh", "Mehta",
  "Patel", "Kumar", "Malhotra", "Jain", "Reddy"
];

const cities = [
  "Delhi", "Mumbai", "Pune", "Jaipur",
  "Bengaluru", "Chennai", "Hyderabad", "Kolkata"
];

const loanTypes = [
  "Personal", "Home", "Auto", "Education"
];

const loanStatuses = [
  "Active", "Closed", "Defaulted"
];

const repaymentStatuses = [
  "Paid", "Late", "Pending"
];

// ============================================================
// 1. GENERATE CUSTOMERS
// ============================================================

const customers = [];

for (let i = 1; i <= 50; i++) {
  const customer = {
    customer_id: "C" + String(i).padStart(3, "0"),
    name: pick(firstNames) + " " + pick(lastNames),
    city: pick(cities),
    monthly_income: randInt(20000, 200000),
    credit_score: randInt(300, 850),
    created_at: "2026-01-01"
  };

  customers.push(customer);
}

// --- Deliberate customer data-quality issues ---

customers.find(c => c.customer_id === "C005").city = "delhi";

customers.find(c => c.customer_id === "C012").credit_score = 950;

customers.find(c => c.customer_id === "C018").monthly_income = null;

customers.find(c => c.customer_id === "C027").monthly_income = null;

// Deliberate duplicate of C001
customers.push(Object.assign({}, customers[0]));

// ============================================================
// 2. GENERATE LOANS
// ============================================================

const loans = [];

// First 50 customer documents are the unique customers C001..C050.
const validCustomerIds = customers
  .slice(0, 50)
  .map(c => c.customer_id);

for (let j = 1; j <= 79; j++) {

  const loanId = "L" + String(j).padStart(3, "0");

  const customerId = pick(validCustomerIds);

  let loanType = pick(loanTypes);

  let amount = randInt(150000, 2500000);

  let interestRate = Number(
    (7.5 + rand() * 7.5).toFixed(2)
  );

  const status = pick(loanStatuses);

  // --- Deliberate loan data-quality issues ---

  if (j === 7) loanType = "home";

  if (j === 19) loanType = "PERSONAL";

  if (j === 31) amount = String(amount);

  if (j === 44) interestRate = -2.5;

  // Generate embedded repayment installments
  const repCount = randInt(2, 5);

  const repayments = [];

  for (let k = 1; k <= repCount; k++) {

    const repaymentStatus = pick(repaymentStatuses);

    const month = String(Math.min(k + 1, 9)).padStart(2, "0");

    const dueDate = `2026-${month}-15`;

    let paidDate = null;

    if (repaymentStatus === "Paid") {
      paidDate = `2026-${month}-14`;
    }

    if (repaymentStatus === "Late") {
      paidDate = `2026-${month}-18`;
    }

    repayments.push({
      installment_no: k,
      due_date: dueDate,
      amount: Math.round(Number(amount) / repCount),
      status: repaymentStatus,
      paid_date: paidDate
    });
  }

  loans.push({
    loan_id: loanId,
    customer_id: customerId,
    loan_type: loanType,
    amount: amount,
    interest_rate: interestRate,
    status: status,
    repayments: repayments
  });
}

// --- Deliberate broken reference (orphan loan) ---
loans.push({
  loan_id: "L080",
  customer_id: "C999",
  loan_type: "Personal",
  amount: 500000,
  interest_rate: 10.5,
  status: "Active",
  repayments: [
    {
      installment_no: 1,
      due_date: "2026-02-15",
      amount: 250000,
      status: "Pending",
      paid_date: null
    },
    {
      installment_no: 2,
      due_date: "2026-03-15",
      amount: 250000,
      status: "Pending",
      paid_date: null
    }
  ]
});

// ============================================================
// 3. INSERT RAW DATA INTO MONGODB
// ============================================================

loanDb.customers_raw.deleteMany({});
loanDb.loans_raw.deleteMany({});

loanDb.customers_raw.insertMany(customers);
loanDb.loans_raw.insertMany(loans);

// Helpful non-unique indexes for the raw collections.
// (These are not unique because the raw data deliberately contains duplicates.)
loanDb.customers_raw.createIndex({ customer_id: 1 });
loanDb.loans_raw.createIndex({ customer_id: 1 });
loanDb.loans_raw.createIndex({ loan_id: 1 });

// ============================================================
// 4. DISPLAY RESULTS
// ============================================================

print("==================================");
print("RAW DATA GENERATION COMPLETED");
print("==================================");

print("Customers inserted: " +
  loanDb.customers_raw.countDocuments());

print("Loans inserted: " +
  loanDb.loans_raw.countDocuments());

print("Database: bank_loan_assignment1");
print("Seed: 20261212");
print("Dataset label: SYNTHETIC (not real bank data)");
print("==================================");
