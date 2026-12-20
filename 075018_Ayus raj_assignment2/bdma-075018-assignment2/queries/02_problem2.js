// 02_problem2.js — P2: Does cancellation risk rise with payment installments?
// Run: mongosh "mongodb://127.0.0.1:27017" --quiet --file queries/02_problem2.js
const d = db.getSiblingDB("bdma_a2");
const out = {};

// Population: every order that carries a usable payment summary.
// Numerator: status = "cancelled". "unavailable" is a separate outcome and is
// kept in the denominator but not counted as a cancellation.
const VALID_PAYMENT = {
  "payment.total": { $gt: 0 },
  "payment.installments": { $gte: 1 },
};

out.population = d.orders.aggregate([
  { $match: VALID_PAYMENT },
  {
    $group: {
      _id: null,
      orders_with_payment: { $sum: 1 },
      cancelled_orders: {
        $sum: { $cond: [{ $eq: ["$status", "cancelled"] }, 1, 0] },
      },
      unavailable_orders: {
        $sum: { $cond: [{ $eq: ["$status", "unavailable"] }, 1, 0] },
      },
      total_payment_value: { $sum: "$payment.total" },
      cancelled_value: {
        $sum: {
          $cond: [{ $eq: ["$status", "cancelled"] }, "$payment.total", 0],
        },
      },
    },
  },
  {
    $project: {
      _id: 0,
      orders_with_payment: 1,
      cancelled_orders: 1,
      cancellation_rate_pct: {
        $round: [
          {
            $multiply: [
              { $divide: ["$cancelled_orders", "$orders_with_payment"] },
              100,
            ],
          },
          2,
        ],
      },
      unavailable_orders: 1,
      total_payment_value: { $round: ["$total_payment_value", 2] },
      cancelled_value: { $round: ["$cancelled_value", 2] },
    },
  },
]).toArray();

// Cancellation rate by payment type. Floor: 200 orders.
out.by_payment_type = d.orders.aggregate([
  { $match: VALID_PAYMENT },
  {
    $group: {
      _id: "$payment.type",
      orders: { $sum: 1 },
      cancelled: {
        $sum: { $cond: [{ $eq: ["$status", "cancelled"] }, 1, 0] },
      },
      total_value: { $sum: "$payment.total" },
      cancelled_value: {
        $sum: {
          $cond: [{ $eq: ["$status", "cancelled"] }, "$payment.total", 0],
        },
      },
    },
  },
  { $match: { orders: { $gte: 200 } } },
  {
    $project: {
      _id: 0,
      payment_type: "$_id",
      orders: 1,
      cancelled: 1,
      cancellation_rate_pct: {
        $round: [
          { $multiply: [{ $divide: ["$cancelled", "$orders"] }, 100] },
          2,
        ],
      },
      total_value: { $round: ["$total_value", 2] },
      cancelled_value: { $round: ["$cancelled_value", 2] },
      cancelled_value_share_pct: {
        $round: [
          {
            $multiply: [
              { $divide: ["$cancelled_value", "$total_value"] },
              100,
            ],
          },
          2,
        ],
      },
    },
  },
  { $sort: { cancellation_rate_pct: -1, orders: -1 } },
]).toArray();

// Cancellation rate by installment band, all payment types, floor 150.
out.by_installment_band = d.orders.aggregate([
  { $match: VALID_PAYMENT },
  {
    $bucket: {
      groupBy: "$payment.installments",
      boundaries: [1, 2, 4, 7, 11],
      default: "other",
      output: {
        orders: { $sum: 1 },
        cancelled: {
          $sum: { $cond: [{ $eq: ["$status", "cancelled"] }, 1, 0] },
        },
        total_value: { $sum: "$payment.total" },
        cancelled_value: {
          $sum: {
            $cond: [{ $eq: ["$status", "cancelled"] }, "$payment.total", 0],
          },
        },
      },
    },
  },
  { $match: { orders: { $gte: 150 } } },
  {
    $project: {
      _id: 0,
      band_low: "$_id",
      band: {
        $switch: {
          branches: [
            { case: { $eq: ["$_id", 1] }, then: "1 installment" },
            { case: { $eq: ["$_id", 2] }, then: "2-3 installments" },
            { case: { $eq: ["$_id", 4] }, then: "4-6 installments" },
            { case: { $eq: ["$_id", 7] }, then: "7-10 installments" },
          ],
          default: "other",
        },
      },
      orders: 1,
      cancelled: 1,
      cancellation_rate_pct: {
        $round: [
          { $multiply: [{ $divide: ["$cancelled", "$orders"] }, 100] },
          2,
        ],
      },
      total_value: { $round: ["$total_value", 2] },
      cancelled_value: { $round: ["$cancelled_value", 2] },
      cancelled_value_share_pct: {
        $round: [
          {
            $multiply: [
              { $divide: ["$cancelled_value", "$total_value"] },
              100,
            ],
          },
          2,
        ],
      },
    },
  },
  { $sort: { band_low: 1 } },
]).toArray();

// Controlled view: credit card only, so payment type cannot explain the band
// difference. Same bands and floor.
out.credit_card_by_band = d.orders.aggregate([
  { $match: { ...VALID_PAYMENT, "payment.type": "credit_card" } },
  {
    $bucket: {
      groupBy: "$payment.installments",
      boundaries: [1, 2, 4, 7, 11],
      default: "other",
      output: {
        orders: { $sum: 1 },
        cancelled: {
          $sum: { $cond: [{ $eq: ["$status", "cancelled"] }, 1, 0] },
        },
      },
    },
  },
  { $match: { orders: { $gte: 150 } } },
  {
    $project: {
      _id: 0,
      band_low: "$_id",
      band: {
        $switch: {
          branches: [
            { case: { $eq: ["$_id", 1] }, then: "1 installment" },
            { case: { $eq: ["$_id", 2] }, then: "2-3 installments" },
            { case: { $eq: ["$_id", 4] }, then: "4-6 installments" },
            { case: { $eq: ["$_id", 7] }, then: "7-10 installments" },
          ],
          default: "other",
        },
      },
      orders: 1,
      cancelled: 1,
      cancellation_rate_pct: {
        $round: [
          { $multiply: [{ $divide: ["$cancelled", "$orders"] }, 100] },
          2,
        ],
      },
    },
  },
  { $sort: { band_low: 1 } },
]).toArray();

print(JSON.stringify(out, null, 2));
