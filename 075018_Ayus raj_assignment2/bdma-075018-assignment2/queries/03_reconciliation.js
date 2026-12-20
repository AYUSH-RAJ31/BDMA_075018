// 03_reconciliation.js — reconcile every headline number used in the write-up
// against the cleaned collection and against the item arithmetic.
// Run: mongosh "mongodb://127.0.0.1:27017" --quiet --file queries/03_reconciliation.js
const d = db.getSiblingDB("bdma_a2");
const out = {};

const VALID_DELIVERY = {
  status: "delivered",
  delivered_date: { $ne: null },
  estimated_date: { $ne: null },
};
const VALID_PAYMENT = {
  "payment.total": { $gt: 0 },
  "payment.installments": { $gte: 1 },
};

out.order_counts = {
  total_orders: d.orders.countDocuments(),
  status_group_sum: d.orders.aggregate([
    { $group: { _id: null, n: { $sum: 1 } } },
    { $project: { _id: 0, n: 1 } },
  ]).toArray()[0].n,
  delivered_orders: d.orders.countDocuments({ status: "delivered" }),
  cancelled_orders: d.orders.countDocuments({ status: "cancelled" }),
};

out.p1_delivery_rate = {
  population: d.orders.countDocuments(VALID_DELIVERY),
  late_orders: d.orders.countDocuments({
    ...VALID_DELIVERY,
    $expr: { $gt: ["$delivered_date", "$estimated_date"] },
  }),
  rate_from_counts_pct: Number(
    (
      (d.orders.countDocuments({
        ...VALID_DELIVERY,
        $expr: { $gt: ["$delivered_date", "$estimated_date"] },
      }) /
        d.orders.countDocuments(VALID_DELIVERY)) *
      100
    ).toFixed(2)
  ),
  state_group_population_sum: d.orders.aggregate([
    { $match: VALID_DELIVERY },
    { $group: { _id: "$customer.state", n: { $sum: 1 } } },
    { $group: { _id: null, n: { $sum: "$n" } } },
    { $project: { _id: 0, n: 1 } },
  ]).toArray()[0].n,
  state_group_late_sum: d.orders.aggregate([
    { $match: VALID_DELIVERY },
    {
      $group: {
        _id: "$customer.state",
        late: { $sum: { $cond: [{ $gt: ["$delivered_date", "$estimated_date"] }, 1, 0] } },
      },
    },
    { $group: { _id: null, n: { $sum: "$late" } } },
    { $project: { _id: 0, n: 1 } },
  ]).toArray()[0].n,
  delivered_excluded_from_population: d.orders.aggregate([
    { $match: { status: "delivered" } },
    {
      $group: {
        _id: null,
        delivered: { $sum: 1 },
        missing_delivered_date: {
          $sum: { $cond: [{ $eq: ["$delivered_date", null] }, 1, 0] },
        },
        missing_estimated_date: {
          $sum: { $cond: [{ $eq: ["$estimated_date", null] }, 1, 0] },
        },
      },
    },
    {
      $project: {
        _id: 0,
        delivered: 1,
        missing_delivered_date: 1,
        missing_estimated_date: 1,
        excluded: { $subtract: ["$delivered", d.orders.countDocuments(VALID_DELIVERY)] },
      },
    },
  ]).toArray()[0],
};

out.p2_cancellation_rate = {
  population: d.orders.countDocuments(VALID_PAYMENT),
  cancelled_orders: d.orders.countDocuments({
    ...VALID_PAYMENT,
    status: "cancelled",
  }),
  rate_from_counts_pct: Number(
    (
      (d.orders.countDocuments({ ...VALID_PAYMENT, status: "cancelled" }) /
        d.orders.countDocuments(VALID_PAYMENT)) *
      100
    ).toFixed(2)
  ),
  payment_type_population_sum: d.orders.aggregate([
    { $match: VALID_PAYMENT },
    { $group: { _id: "$payment.type", n: { $sum: 1 } } },
    { $group: { _id: null, n: { $sum: "$n" } } },
    { $project: { _id: 0, n: 1 } },
  ]).toArray()[0].n,
  payment_type_cancelled_sum: d.orders.aggregate([
    { $match: VALID_PAYMENT },
    {
      $group: {
        _id: "$payment.type",
        cancelled: { $sum: { $cond: [{ $eq: ["$status", "cancelled"] }, 1, 0] } },
      },
    },
    { $group: { _id: null, n: { $sum: "$cancelled" } } },
    { $project: { _id: 0, n: 1 } },
  ]).toArray()[0].n,
  band_population_sum: d.orders.aggregate([
    { $match: VALID_PAYMENT },
    {
      $bucket: {
        groupBy: "$payment.installments",
        boundaries: [1, 2, 4, 7, 11],
        default: "other",
        output: { n: { $sum: 1 } },
      },
    },
    { $group: { _id: null, n: { $sum: "$n" } } },
    { $project: { _id: 0, n: 1 } },
  ]).toArray()[0].n,
  band_cancelled_sum: d.orders.aggregate([
    { $match: VALID_PAYMENT },
    {
      $bucket: {
        groupBy: "$payment.installments",
        boundaries: [1, 2, 4, 7, 11],
        default: "other",
        output: {
          cancelled: { $sum: { $cond: [{ $eq: ["$status", "cancelled"] }, 1, 0] } },
        },
      },
    },
    { $group: { _id: null, n: { $sum: "$cancelled" } } },
    { $project: { _id: 0, n: 1 } },
  ]).toArray()[0].n,
  orders_excluded_from_population:
    d.orders.countDocuments() - d.orders.countDocuments(VALID_PAYMENT),
};

out.money = {
  payment_total_sum: d.orders.aggregate([
    { $group: { _id: null, v: { $sum: "$payment.total" } } },
    { $project: { _id: 0, v: { $round: ["$v", 2] } } },
  ]).toArray()[0].v,
  item_arithmetic_sum: d.orders.aggregate([
    { $unwind: "$items" },
    {
      $group: {
        _id: null,
        v: {
          $sum: {
            $add: [
              { $multiply: ["$items.quantity", "$items.unit_price"] },
              "$items.freight",
            ],
          },
        },
      },
    },
    { $project: { _id: 0, v: { $round: ["$v", 2] } } },
  ]).toArray()[0].v,
  cancelled_payment_value: d.orders.aggregate([
    { $match: { status: "cancelled" } },
    { $group: { _id: null, v: { $sum: "$payment.total" } } },
    { $project: { _id: 0, v: { $round: ["$v", 2] } } },
  ]).toArray()[0].v,
};

out.money.payment_equals_item_arithmetic =
  Math.abs(out.money.payment_total_sum - out.money.item_arithmetic_sum) < 0.01;

out.products = {
  product_documents: d.products.countDocuments(),
  distinct_product_ids: d.products.distinct("product_id").length,
  referenced_product_ids: d.orders.distinct("items.product_id").length,
};

print(JSON.stringify(out, null, 2));
