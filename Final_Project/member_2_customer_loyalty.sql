-- MEMBER 2: CUSTOMER LOYALTY AND REPEAT BEHAVIOR
-- Ordering gaps of 30 represent 30 or more days. Results describe the
-- observed orders, not all customers' complete lifetime behavior.

-- BASIC 1: Overall customer summary.
SELECT COUNT(DISTINCT user_id) AS total_customers,
       COUNT(*) AS total_orders,
       ROUND(COUNT(*) / NULLIF(COUNT(DISTINCT user_id), 0), 2) AS avg_orders_per_customer,
       ROUND(AVG(days_since_prior_order), 2) AS avg_days_between_orders
FROM orders;

-- BASIC 2: Which customers have the most observed orders?
SELECT user_id, COUNT(*) AS total_orders,
       ROUND(AVG(days_since_prior_order), 1) AS avg_days_between_orders
FROM orders
GROUP BY user_id
ORDER BY total_orders DESC, avg_days_between_orders ASC, user_id
LIMIT 10;

-- ADVANCED 1: Group customers by their average order gap.
-- A customer without a known gap is placed in a separate group.
WITH customer_stats AS (
    SELECT user_id, COUNT(*) AS total_orders,
           AVG(days_since_prior_order) AS avg_gap_days
    FROM orders
    GROUP BY user_id
), segments AS (
    SELECT total_orders,
           CASE WHEN avg_gap_days IS NULL THEN '5. No known gap'
                WHEN avg_gap_days <= 7 THEN '1. Weekly (0-7 days)'
                WHEN avg_gap_days <= 14 THEN '2. Bi-weekly (over 7-14 days)'
                WHEN avg_gap_days <= 21 THEN '3. Occasional (over 14-21 days)'
                ELSE '4. Rare (over 21 days)' END AS customer_segment
    FROM customer_stats
)
SELECT customer_segment, COUNT(*) AS customers,
       ROUND(AVG(total_orders), 1) AS avg_orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_customers
FROM segments
GROUP BY customer_segment
ORDER BY customer_segment;

-- ADVANCED 2: Compare early and latest ordering gaps for experienced customers.
-- Early = orders 2-6; recent = latest 5 orders. A 2-day difference is a
-- chosen threshold. At least 15 orders and 5 non-NULL gaps in each period.
WITH numbered AS (
    SELECT user_id, order_number, days_since_prior_order,
           ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY order_number DESC, order_id DESC) AS rev_order_no
    FROM orders
), per_user AS (
    SELECT user_id,
           AVG(CASE WHEN order_number BETWEEN 2 AND 6 THEN days_since_prior_order END) AS early_gap,
           AVG(CASE WHEN rev_order_no <= 5 THEN days_since_prior_order END) AS recent_gap
    FROM numbered
    GROUP BY user_id
    HAVING COUNT(*) >= 15
       AND COUNT(CASE WHEN order_number BETWEEN 2 AND 6 THEN days_since_prior_order END) = 5
       AND COUNT(CASE WHEN rev_order_no <= 5 THEN days_since_prior_order END) = 5
), trends AS (
    SELECT early_gap, recent_gap,
           CASE WHEN recent_gap < early_gap - 2 THEN 'Ordering more often'
                WHEN recent_gap > early_gap + 2 THEN 'Ordering less often'
                ELSE 'About the same' END AS trend
    FROM per_user
)
SELECT trend, COUNT(*) AS customers,
       ROUND(AVG(early_gap), 1) AS avg_early_gap_days,
       ROUND(AVG(recent_gap), 1) AS avg_recent_gap_days
FROM trends
GROUP BY trend
ORDER BY customers DESC;

-- ADVANCED 3: Which customers have the highest share of reordered items?
-- Requires order_products(order_id, product_id, reordered).
-- 20 lines is an illustrative minimum; not a statistical guarantee.
WITH customer_reorders AS (
    SELECT o.user_id, COUNT(*) AS product_lines,
           SUM(op.reordered) AS reordered_lines
    FROM orders AS o
    JOIN order_products AS op ON op.order_id = o.order_id
    WHERE op.reordered IN (0, 1)
    GROUP BY o.user_id
    HAVING COUNT(*) >= 20
)
SELECT user_id, product_lines, reordered_lines,
       ROUND(100.0 * reordered_lines / product_lines, 2) AS reorder_pct,
       RANK() OVER (ORDER BY reordered_lines / product_lines DESC) AS reorder_rank
FROM customer_reorders
ORDER BY reorder_rank, product_lines DESC, user_id
LIMIT 10;

-- ADVANCED 4: How does average basket size differ by observed order number?

WITH order_sizes AS (
    SELECT o.order_id, o.order_number, COUNT(*) AS products_in_order
    FROM orders AS o
    JOIN order_products AS op ON op.order_id = o.order_id
    GROUP BY o.order_id, o.order_number
), order_averages AS (
    SELECT order_number, COUNT(*) AS number_of_orders,
           AVG(products_in_order) AS avg_products
    FROM order_sizes
    GROUP BY order_number
)
SELECT order_number, number_of_orders, ROUND(avg_products, 2) AS avg_products_per_order,
       ROUND(LAG(avg_products) OVER (ORDER BY order_number), 2) AS previous_order_number_avg
FROM order_averages
ORDER BY order_number;

-- ADVANCED 5: How does a customer's most recent observed gap compare with
-- their own earlier average?
WITH ranked AS (
    SELECT user_id, order_number, days_since_prior_order,
           ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY order_number DESC, order_id DESC) AS rn
    FROM orders
), gaps AS (
    SELECT user_id,
           MAX(CASE WHEN rn = 1 THEN days_since_prior_order END) AS latest_gap,
           AVG(CASE WHEN rn > 1 THEN days_since_prior_order END) AS earlier_avg_gap,
           COUNT(CASE WHEN rn > 1 THEN days_since_prior_order END) AS earlier_gaps
    FROM ranked
    GROUP BY user_id
)
SELECT user_id, latest_gap, ROUND(earlier_avg_gap, 1) AS earlier_avg_gap,
       ROUND(latest_gap - earlier_avg_gap, 1) AS difference_days, earlier_gaps
FROM gaps
WHERE latest_gap IS NOT NULL AND earlier_gaps >= 5
ORDER BY difference_days DESC, user_id
LIMIT 20;
