-- MEMBER 1: ORDER TIMING AND SHOPPING PATTERNS
-- Research topic: grocery shopping patterns and product reordering behavior
-- The weekday is kept as the dataset's numeric code (0-6).
-- 30 days represents 30 or more days, so averages are capped.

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
WITH hourly_counts AS (
    SELECT order_hour_of_day, COUNT(*) AS total_orders
    FROM orders
    GROUP BY order_hour_of_day
)
SELECT order_hour_of_day, total_orders,
       LAG(total_orders) OVER (ORDER BY order_hour_of_day) AS previous_hour_orders,
       total_orders - LAG(total_orders) OVER (ORDER BY order_hour_of_day) AS difference
FROM hourly_counts
ORDER BY order_hour_of_day;

-- ADVANCED 3: Which hour is most popular within each day code?
WITH day_hour_counts AS (
    SELECT order_dow, order_hour_of_day, COUNT(*) AS total_orders
    FROM orders
    GROUP BY order_dow, order_hour_of_day
), ranked AS (
    SELECT order_dow, order_hour_of_day, total_orders,
           RANK() OVER (PARTITION BY order_dow ORDER BY total_orders DESC) AS hour_rank
    FROM day_hour_counts
)
SELECT order_dow, order_hour_of_day, total_orders
FROM ranked
WHERE hour_rank = 1
ORDER BY order_dow, order_hour_of_day;

-- ADVANCED 4: How do ordering gaps vary by time of day?
WITH time_groups AS (
    SELECT days_since_prior_order,
           CASE WHEN order_hour_of_day < 6 THEN '1. Overnight (00-05)'
                WHEN order_hour_of_day < 12 THEN '2. Morning (06-11)'
                WHEN order_hour_of_day < 18 THEN '3. Afternoon (12-17)'
                ELSE '4. Evening (18-23)' END AS time_group
    FROM orders
    WHERE days_since_prior_order IS NOT NULL
)
SELECT time_group, COUNT(*) AS repeat_orders,
       ROUND(AVG(days_since_prior_order), 2) AS avg_days_between_orders
FROM time_groups
GROUP BY time_group
ORDER BY time_group;

-- ADVANCED 5: For each customer, which hour has the most orders?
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
