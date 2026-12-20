// 04_facet_summary.js — one dashboard-ready payload for all headline figures.
// Run: mongosh "mongodb://127.0.0.1:27017" --quiet --file queries/04_facet_summary.js
const d = db.getSiblingDB("bdma_a2");

const VALID_DELIVERY = {
  status: "delivered",
  delivered_date: { $ne: null },
  estimated_date: { $ne: null },
};
const VALID_PAYMENT = {
  "payment.total": { $gt: 0 },
  "payment.installments": { $gte: 1 },
};

const result = d.orders.aggregate([
  {
    $facet: {
      headline: [
        {
          $group: {
            _id: null,
            orders: { $sum: 1 },
            delivered_orders: {
              $sum: { $cond: [{ $eq: ["$status", "delivered"] }, 1, 0] },
            },
            cancelled_orders: {
              $sum: { $cond: [{ $eq: ["$status", "cancelled"] }, 1, 0] },
            },
            revenue: { $sum: "$payment.total" },
          },
        },
        {
          $project: {
            _id: 0,
            orders: 1,
            delivered_orders: 1,
            cancelled_orders: 1,
            revenue: { $round: ["$revenue", 2] },
          },
        },
      ],
      delivery_rate: [
        { $match: VALID_DELIVERY },
        {
          $group: {
            _id: null,
            population: { $sum: 1 },
            late_orders: {
              $sum: { $cond: [{ $gt: ["$delivered_date", "$estimated_date"] }, 1, 0] },
            },
          },
        },
        {
          $project: {
            _id: 0,
            population: 1,
            late_orders: 1,
            late_rate_pct: {
              $round: [
                { $multiply: [{ $divide: ["$late_orders", "$population"] }, 100] },
                2,
              ],
            },
          },
        },
      ],
      top_late_states: [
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
          },
        },
        { $sort: { late_rate_pct: -1, delivered_orders: -1 } },
        { $limit: 5 },
      ],
      cancellation_bands: [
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
            orders: 1,
            cancelled: 1,
            cancellation_rate_pct: {
              $round: [
                { $multiply: [{ $divide: ["$cancelled", "$orders"] }, 100] },
                2,
              ],
            },
            cancelled_value: { $round: ["$cancelled_value", 2] },
          },
        },
        { $sort: { band_low: 1 } },
      ],
      review_split: [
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
          },
        },
        {
          $project: {
            _id: 0,
            outcome: "$_id",
            orders: 1,
            reviewed_orders: 1,
            avg_review_score: { $round: ["$avg_review_score", 3] },
          },
        },
        { $sort: { outcome: 1 } },
      ],
    },
  },
]).toArray()[0];

print(JSON.stringify(result, null, 2));
