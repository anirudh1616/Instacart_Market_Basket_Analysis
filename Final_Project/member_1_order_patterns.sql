-- MEMBER 1: ORDER TIMING AND SHOPPING PATTERNS
-- Research topic: grocery shopping patterns and product reordering behavior
-- The weekday is kept as the dataset's numeric code (0-6).
-- 30 days represents 30 or more days, so averages are capped.
-- Techniques: GROUP BY, CTEs, window functions (RANK, LAG, running SUM),
-- correlated subquery, scalar subquery.

-- BASIC 1: How many orders occur on each day code?
SELECT order_dow, COUNT(*) AS total_orders
FROM orders
GROUP BY order_dow
ORDER BY order_dow;

-- BASIC 2: At what hours are orders placed most often?
SELECT order_hour_of_day, COUNT(*) AS total_orders
FROM orders
GROUP BY order_hour_of_day
ORDER BY order_hour_of_day;

-- ADVANCED 1: Rank day codes by order volume.
-- Technique: CTE + window functions (SUM OVER, RANK).
WITH daily_counts AS (
    SELECT order_dow, COUNT(*) AS total_orders
    FROM orders
    GROUP BY order_dow
)
SELECT order_dow, total_orders,
       ROUND(100.0 * total_orders / SUM(total_orders) OVER (), 2) AS pct_of_orders,
       RANK() OVER (ORDER BY total_orders DESC) AS volume_rank
FROM daily_counts
ORDER BY volume_rank, order_dow;

-- ADVANCED 2: Compare each hour's volume with the previous hour.
-- Technique: window functions applied directly to GROUP BY results (no CTE).
-- LAG compares each hour with the one before; a running SUM gives the
-- cumulative share of the day's orders placed by the end of each hour.
SELECT order_hour_of_day,
       COUNT(*) AS total_orders,
       LAG(COUNT(*)) OVER (ORDER BY order_hour_of_day) AS previous_hour_orders,
       COUNT(*) - LAG(COUNT(*)) OVER (ORDER BY order_hour_of_day) AS difference,
       ROUND(100.0 * SUM(COUNT(*)) OVER (ORDER BY order_hour_of_day)
                   / SUM(COUNT(*)) OVER (), 2) AS cumulative_pct_of_orders
FROM orders
GROUP BY order_hour_of_day
ORDER BY order_hour_of_day;

-- ADVANCED 3: Which hour is most popular within each day code?
-- Technique: correlated subquery. For each day/hour row, the inner query
-- finds the highest hourly count for that same day (peak.order_dow = dh.order_dow).
-- Ties return multiple hours.
SELECT dh.order_dow, dh.order_hour_of_day, dh.total_orders
FROM (SELECT order_dow, order_hour_of_day, COUNT(*) AS total_orders
      FROM orders
      GROUP BY order_dow, order_hour_of_day) AS dh
WHERE dh.total_orders = (
    SELECT MAX(peak.total_orders)
    FROM (SELECT order_dow, COUNT(*) AS total_orders
          FROM orders
          GROUP BY order_dow, order_hour_of_day) AS peak
    WHERE peak.order_dow = dh.order_dow
)
ORDER BY dh.order_dow, dh.order_hour_of_day;

-- ADVANCED 4: How do ordering gaps vary by time of day?
-- Technique: CASE grouping + scalar subquery (overall average gap),
-- so each time group is compared with the overall average.
SELECT CASE WHEN order_hour_of_day < 6 THEN '1. Overnight (00-05)'
            WHEN order_hour_of_day < 12 THEN '2. Morning (06-11)'
            WHEN order_hour_of_day < 18 THEN '3. Afternoon (12-17)'
            ELSE '4. Evening (18-23)' END AS time_group,
       COUNT(*) AS repeat_orders,
       ROUND(AVG(days_since_prior_order), 2) AS avg_days_between_orders,
       ROUND(AVG(days_since_prior_order)
             - (SELECT AVG(days_since_prior_order) FROM orders), 2) AS diff_from_overall_avg
FROM orders
WHERE days_since_prior_order IS NOT NULL
GROUP BY time_group
ORDER BY time_group;

-- ADVANCED 5: For each customer, which hour has the most orders?
-- Technique: chained CTEs + window functions with PARTITION BY.
-- Ties return multiple hours. Only customers with at least 10 observed orders.
WITH customer_hours AS (
    SELECT user_id, order_hour_of_day, COUNT(*) AS hour_orders
    FROM orders
    GROUP BY user_id, order_hour_of_day
), ranked AS (
    SELECT user_id, order_hour_of_day, hour_orders,
           SUM(hour_orders) OVER (PARTITION BY user_id) AS total_orders,
           RANK() OVER (PARTITION BY user_id ORDER BY hour_orders DESC) AS hour_rank
    FROM customer_hours
)
SELECT user_id, order_hour_of_day, hour_orders, total_orders
FROM ranked
WHERE hour_rank = 1 AND total_orders >= 10
ORDER BY total_orders DESC, user_id, order_hour_of_day
LIMIT 50;