// 00_checks.js — validation checks re-run on the CLEANED data.
// Run: mongosh "mongodb://127.0.0.1:27017" --quiet --file queries/00_checks.js
const d = db.getSiblingDB("bdma_a2");
const out = {};

out.counts = {
  orders: d.orders.countDocuments(),
  products: d.products.countDocuments(),
};

out.duplicate_order_ids = d.orders.aggregate([
  { $group: { _id: "$order_id", n: { $sum: 1 } } },
  { $match: { n: { $gt: 1 } } },
  { $count: "order_ids_with_duplicates" },
]).toArray();

out.missing_values = d.orders.aggregate([
  {
    $group: {
      _id: null,
      total: { $sum: 1 },
      missing_delivered_date: { $sum: { $cond: [{ $eq: ["$delivered_date", null] }, 1, 0] } },
      missing_estimated_date: { $sum: { $cond: [{ $eq: ["$estimated_date", null] }, 1, 0] } },
      missing_review_score: { $sum: { $cond: [{ $eq: ["$review_score", null] }, 1, 0] } },
      delivered_missing_delivered_date: {
        $sum: {
          $cond: [
            { $and: [{ $eq: ["$status", "delivered"] }, { $eq: ["$delivered_date", null] }] },
            1, 0,
          ],
        },
      },
    },
  },
  { $project: { _id: 0 } },
]).toArray();

out.status_distribution = d.orders.aggregate([
  { $group: { _id: "$status", orders: { $sum: 1 } } },
  { $sort: { orders: -1, _id: 1 } },
  { $project: { _id: 0, status: "$_id", orders: 1 } },
]).toArray();

out.invalid_values = d.orders.aggregate([
  { $unwind: "$items" },
  {
    $group: {
      _id: null,
      item_rows: { $sum: 1 },
      quantity_below_one: { $sum: { $cond: [{ $lt: ["$items.quantity", 1] }, 1, 0] } },
      unit_price_not_positive: { $sum: { $cond: [{ $lte: ["$items.unit_price", 0] }, 1, 0] } },
      negative_freight: { $sum: { $cond: [{ $lt: ["$items.freight", 0] }, 1, 0] } },
    },
  },
  { $project: { _id: 0 } },
]).toArray();

out.review_out_of_range = d.orders.countDocuments({
  review_score: { $ne: null, $not: { $gte: 1, $lte: 5 } },
});

out.invalid_installments = d.orders.countDocuments({
  "payment.installments": { $lt: 1 },
});

out.delivered_before_order = d.orders.countDocuments({
  status: "delivered",
  delivered_date: { $ne: null },
  $expr: { $lt: ["$delivered_date", "$order_date"] },
});

out.broken_product_references = d.orders.aggregate([
  { $unwind: "$items" },
  {
    $lookup: {
      from: "products",
      localField: "items.product_id",
      foreignField: "product_id",
      as: "product",
    },
  },
  { $match: { product: { $size: 0 } } },
  { $count: "item_rows_without_product" },
]).toArray();

out.payment_total_mismatches = d.orders.aggregate([
  {
    $addFields: {
      computed_total: {
        $sum: {
          $map: {
            input: "$items",
            as: "i",
            in: {
              $add: [
                { $multiply: ["$$i.quantity", "$$i.unit_price"] },
                "$$i.freight",
              ],
            },
          },
        },
      },
    },
  },
  {
    $match: {
      $expr: { $gt: [{ $abs: { $subtract: ["$computed_total", "$payment.total"] } }, 0.01] },
    },
  },
  { $count: "orders_with_mismatch" },
]).toArray();

out.date_format_issues = d.orders.countDocuments({
  $expr: {
    $or: [
      { $not: { $regexMatch: { input: "$order_date", regex: "^\\d{4}-\\d{2}-\\d{2}$" } } },
      {
        $and: [
          { $ne: ["$delivered_date", null] },
          { $not: { $regexMatch: { input: "$delivered_date", regex: "^\\d{4}-\\d{2}-\\d{2}$" } } },
        ],
      },
    ],
  },
});

out.categories = d.orders.distinct("items.category").sort();
out.states = d.orders.distinct("customer.state").sort();
out.payment_types = d.orders.distinct("payment.type").sort();

out.status_count_reconciliation = d.orders.aggregate([
  { $group: { _id: null, status_sum: { $sum: 1 } } },
  { $project: { _id: 0, status_sum: 1 } },
]).toArray();

print(JSON.stringify(out, null, 2));
