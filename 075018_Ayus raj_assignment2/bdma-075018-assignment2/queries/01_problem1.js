// 01_problem1.js — P1: Which states have the highest late-delivery rate,
// and is lateness associated with lower review scores?
// Run: mongosh "mongodb://127.0.0.1:27017" --quiet --file queries/01_problem1.js
const d = db.getSiblingDB("bdma_a2");
const out = {};

// Population: delivered orders whose actual and promised dates are both usable.
const VALID_DELIVERY = {
  status: "delivered",
  delivered_date: { $ne: null },
  estimated_date: { $ne: null },
};

out.population = d.orders.aggregate([
  { $match: VALID_DELIVERY },
  {
    $group: {
      _id: null,
      delivered_orders_with_valid_dates: { $sum: 1 },
      late_orders: {
        $sum: {
          $cond: [{ $gt: ["$delivered_date", "$estimated_date"] }, 1, 0],
        },
      },
    },
  },
  {
    $project: {
      _id: 0,
      delivered_orders_with_valid_dates: 1,
      late_orders: 1,
      late_rate_pct: {
        $round: [
          {
            $multiply: [
              { $divide: ["$late_orders", "$delivered_orders_with_valid_dates"] },
              100,
            ],
          },
          2,
        ],
      },
    },
  },
]).toArray();

// All states, no volume floor: shows which states the floor will exclude.
out.by_state_unfiltered = d.orders.aggregate([
  { $match: VALID_DELIVERY },
  {
    $group: {
      _id: "$customer.state",
      delivered_orders: { $sum: 1 },
      late_orders: {
        $sum: { $cond: [{ $gt: ["$delivered_date", "$estimated_date"] }, 1, 0] },
      },
    },
  },
  { $match: { delivered_orders: { $lt: 200 } } },
  { $sort: { delivered_orders: 1 } },
  { $project: { _id: 0, state: "$_id", delivered_orders: 1, late_orders: 1 } },
]).toArray();

// Ranked late-delivery rate by state, volume floor = 200 delivered orders.
out.by_state = d.orders.aggregate([
  { $match: VALID_DELIVERY },
  {
    $group: {
      _id: "$customer.state",
      delivered_orders: { $sum: 1 },
      late_orders: {
        $sum: { $cond: [{ $gt: ["$delivered_date", "$estimated_date"] }, 1, 0] },
      },
      avg_days_late: {
        $avg: {
          $cond: [
            { $gt: ["$delivered_date", "$estimated_date"] },
            {
              $divide: [
                {
                  $subtract: [
                    { $toDate: "$delivered_date" },
                    { $toDate: "$estimated_date" },
                  ],
                },
                86400000,
              ],
            },
            null,
          ],
        },
      },
    },
  },
  { $match: { delivered_orders: { $gte: 200 } } },
  {
    $project: {
      _id: 0,
      state: "$_id",
      delivered_orders: 1,
      late_orders: 1,
      late_rate_pct: {
        $round: [
          {
            $multiply: [
              { $divide: ["$late_orders", "$delivered_orders"] },
              100,
            ],
          },
          2,
        ],
      },
      avg_days_late: { $round: ["$avg_days_late", 2] },
    },
  },
  { $sort: { late_rate_pct: -1, delivered_orders: -1 } },
]).toArray();

// Monthly trend across the same population.
out.monthly = d.orders.aggregate([
  { $match: VALID_DELIVERY },
  {
    $group: {
      _id: { $substr: ["$order_date", 0, 7] },
      delivered_orders: { $sum: 1 },
      late_orders: {
        $sum: { $cond: [{ $gt: ["$delivered_date", "$estimated_date"] }, 1, 0] },
      },
    },
  },
  {
    $project: {
      _id: 0,
      month: "$_id",
      delivered_orders: 1,
      late_orders: 1,
      late_rate_pct: {
        $round: [
          {
            $multiply: [
              { $divide: ["$late_orders", "$delivered_orders"] },
              100,
            ],
          },
          2,
        ],
      },
    },
  },
  { $sort: { month: 1 } },
]).toArray();

// Late vs on-time review scores. $avg skips null reviews, so the reviewed
// count is reported explicitly to keep the denominator visible.
out.review_comparison = d.orders.aggregate([
  { $match: VALID_DELIVERY },
  {
    $group: {
      _id: {
        $cond: [{ $gt: ["$delivered_date", "$estimated_date"] }, "late", "on_time"],
      },
      orders: { $sum: 1 },
      reviewed_orders: {
        $sum: { $cond: [{ $ne: ["$review_score", null] }, 1, 0] },
      },
      avg_review_score: { $avg: "$review_score" },
      low_reviews: {
        $sum: {
          $cond: [
            {
              $and: [
                { $ne: ["$review_score", null] },
                { $lte: ["$review_score", 2] },
              ],
            },
            1, 0,
          ],
        },
      },
    },
  },
  {
    $project: {
      _id: 0,
      outcome: "$_id",
      orders: 1,
      reviewed_orders: 1,
      avg_review_score: { $round: ["$avg_review_score", 3] },
      low_reviews: 1,
      low_review_rate_pct: {
        $round: [
          {
            $multiply: [
              { $divide: ["$low_reviews", "$reviewed_orders"] },
              100,
            ],
          },
          2,
        ],
      },
    },
  },
  { $sort: { outcome: 1 } },
]).toArray();

print(JSON.stringify(out, null, 2));
