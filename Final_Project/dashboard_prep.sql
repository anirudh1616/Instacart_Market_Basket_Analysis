-- DASHBOARD SUMMARY TABLES
-- MySQL 8+. Run after views.sql and indexes.sql. Safe to run again.
-- The dashboard never scans the 33.8 million-row order_products table. These
-- small dash_ tables hold the results of the heavy queries and keep the columns
-- that the dashboard filters need (day, hour, department).
-- Use the mysql command line: MySQL Workbench may time out on the long steps.

USE instacart_normalized;

-- Read without row locks on the base tables (faster, and nothing else is changing them).
SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;

-- Why STRAIGHT_JOIN and IGNORE INDEX appear below: by default MySQL starts from
-- products and then jumps around order_products millions of times. Reading
-- order_products once in primary key order gives the same rows much faster.

-- MEMBER 1: orders and order gaps for every day code and hour (168 rows).
-- Gap sum and count are stored, not the average, so any filter gives a correct average.
DROP TABLE IF EXISTS dash_day_hour;
CREATE TABLE dash_day_hour AS
SELECT order_dow, order_hour_of_day,
       COUNT(*) AS total_orders,
       COUNT(days_since_prior_order) AS repeat_orders,
       SUM(days_since_prior_order) AS gap_days_sum
FROM orders
GROUP BY order_dow, order_hour_of_day;
ALTER TABLE dash_day_hour ADD PRIMARY KEY (order_dow, order_hour_of_day);

-- MEMBER 2: one row per customer (206,209 rows).
-- early_gap and recent_gap follow Member 2 ADVANCED 2: early = orders 2-6,
-- recent = latest 5 orders, and at least 15 orders with 5 known gaps in each period.
-- Customers who do not qualify get NULL in both columns.
DROP TABLE IF EXISTS dash_customer;
CREATE TABLE dash_customer AS
WITH numbered AS (
    SELECT user_id, order_number, days_since_prior_order,
           ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY order_number DESC, order_id DESC) AS rev_order_no
    FROM orders
), per_user AS (
    SELECT user_id, COUNT(*) AS total_orders,
           AVG(days_since_prior_order) AS avg_gap_days,
           AVG(CASE WHEN order_number BETWEEN 2 AND 6 THEN days_since_prior_order END) AS early_gap,
           AVG(CASE WHEN rev_order_no <= 5 THEN days_since_prior_order END) AS recent_gap,
           COUNT(CASE WHEN order_number BETWEEN 2 AND 6 THEN days_since_prior_order END) AS early_gaps,
           COUNT(CASE WHEN rev_order_no <= 5 THEN days_since_prior_order END) AS recent_gaps
    FROM numbered
    GROUP BY user_id
)
SELECT user_id, total_orders, avg_gap_days,
       CASE WHEN total_orders >= 15 AND early_gaps = 5 AND recent_gaps = 5 THEN early_gap END AS early_gap,
       CASE WHEN total_orders >= 15 AND early_gaps = 5 AND recent_gaps = 5 THEN recent_gap END AS recent_gap
FROM per_user;
ALTER TABLE dash_customer ADD PRIMARY KEY (user_id);

-- MEMBER 2 (ADVANCED 3): product lines and reordered lines per customer.
-- The CTE from ADVANCED 3 without HAVING, so the dashboard slider applies the minimum.
DROP TABLE IF EXISTS dash_customer_reorder;
CREATE TABLE dash_customer_reorder AS
SELECT o.user_id, COUNT(*) AS product_lines, SUM(op.reordered) AS reordered_lines
FROM orders AS o
JOIN order_products AS op ON op.order_id = o.order_id
WHERE op.reordered IN (0, 1)
GROUP BY o.user_id;
ALTER TABLE dash_customer_reorder ADD PRIMARY KEY (user_id);

-- MEMBER 3: one row per purchased product.
DROP TABLE IF EXISTS dash_product;
CREATE TABLE dash_product AS
WITH product_stats AS (
    SELECT product_id, COUNT(*) AS product_lines, SUM(reordered) AS reorder_lines
    FROM order_products IGNORE INDEX (fk_order_products_product)
    WHERE reordered IN (0, 1)
    GROUP BY product_id
)
SELECT p.product_id, p.product_name, a.aisle_id, a.aisle,
       d.department_id, d.department, s.product_lines, s.reorder_lines
FROM product_stats AS s
JOIN products AS p ON p.product_id = s.product_id
JOIN aisles AS a ON a.aisle_id = p.aisle_id
JOIN departments AS d ON d.department_id = a.department_id;
ALTER TABLE dash_product
    ADD PRIMARY KEY (product_id),
    ADD KEY idx_dash_product_aisle (aisle_id),
    ADD KEY idx_dash_product_department (department_id);

-- MEMBER 4: product lines per department, day code and hour. Uses the view.
DROP TABLE IF EXISTS dash_dept_day_hour;
CREATE TABLE dash_dept_day_hour AS
SELECT v.department_id, o.order_dow, o.order_hour_of_day,
       COUNT(*) AS product_lines, SUM(v.reordered) AS reorder_lines
FROM orders AS o
STRAIGHT_JOIN v_order_lines_dept AS v ON v.order_id = o.order_id
GROUP BY v.department_id, o.order_dow, o.order_hour_of_day;
ALTER TABLE dash_dept_day_hour
    ADD PRIMARY KEY (department_id, order_dow, order_hour_of_day);

-- Helper for the basket tables: one row per basket (3,346,083 rows).
-- dept_mask has one bit per department in the basket. BIT_OR sets a bit once
-- however many products repeat it, so it does the same job as SELECT DISTINCT
-- order_id, department_id in Member 4 ADVANCED 3.
DROP TEMPORARY TABLE IF EXISTS stg_basket;
CREATE TEMPORARY TABLE stg_basket AS
SELECT op.order_id, COUNT(*) AS product_lines, SUM(op.reordered) AS reorder_lines,
       BIT_OR(1 << a.department_id) AS dept_mask
FROM order_products AS op
STRAIGHT_JOIN products AS p ON p.product_id = op.product_id
STRAIGHT_JOIN aisles AS a ON a.aisle_id = p.aisle_id
GROUP BY op.order_id;

-- MEMBER 2: baskets and product lines per order number, day code and hour.
DROP TABLE IF EXISTS dash_order_number;
CREATE TABLE dash_order_number AS
SELECT o.order_number, o.order_dow, o.order_hour_of_day,
       COUNT(*) AS number_of_orders, SUM(b.product_lines) AS product_lines
FROM stg_basket AS b
JOIN orders AS o ON o.order_id = b.order_id
GROUP BY o.order_number, o.order_dow, o.order_hour_of_day;
ALTER TABLE dash_order_number
    ADD PRIMARY KEY (order_number, order_dow, order_hour_of_day);

-- MEMBER 4: baskets per basket size, day code and hour.
DROP TABLE IF EXISTS dash_basket_size;
CREATE TABLE dash_basket_size AS
SELECT b.product_lines AS basket_size, o.order_dow, o.order_hour_of_day,
       COUNT(*) AS baskets, SUM(b.reorder_lines) AS reorder_lines
FROM stg_basket AS b
JOIN orders AS o ON o.order_id = b.order_id
GROUP BY b.product_lines, o.order_dow, o.order_hour_of_day;
ALTER TABLE dash_basket_size
    ADD PRIMARY KEY (basket_size, order_dow, order_hour_of_day);

-- MEMBER 4: baskets that contain both departments of a pair, per day code and hour.
-- Baskets with the same mask are counted first, then each mask is split into pairs.
DROP TABLE IF EXISTS dash_dept_pair;
CREATE TABLE dash_dept_pair AS
WITH masks AS (
    SELECT o.order_dow, o.order_hour_of_day, b.dept_mask, COUNT(*) AS baskets
    FROM stg_basket AS b
    JOIN orders AS o ON o.order_id = b.order_id
    GROUP BY o.order_dow, o.order_hour_of_day, b.dept_mask
)
SELECT d1.department_id AS dept1, d2.department_id AS dept2,
       m.order_dow, m.order_hour_of_day, SUM(m.baskets) AS baskets_together
FROM masks AS m
JOIN departments AS d1 ON (m.dept_mask & (1 << d1.department_id)) > 0
JOIN departments AS d2 ON (m.dept_mask & (1 << d2.department_id)) > 0
                      AND d1.department_id < d2.department_id
GROUP BY d1.department_id, d2.department_id, m.order_dow, m.order_hour_of_day;
ALTER TABLE dash_dept_pair
    ADD PRIMARY KEY (dept1, dept2, order_dow, order_hour_of_day);

DROP TEMPORARY TABLE IF EXISTS stg_basket;

-- KPI ROW: one row for the whole database.
-- Built from the tables above, so it needs no extra full scan.
DROP TABLE IF EXISTS dash_kpi;
CREATE TABLE dash_kpi AS
SELECT (SELECT COUNT(*) FROM dash_customer) AS customers,
       (SELECT SUM(total_orders) FROM dash_day_hour) AS orders,
       (SELECT SUM(product_lines) FROM dash_product) AS product_lines,
       (SELECT SUM(reorder_lines) FROM dash_product) AS reorder_lines;

-- CHECKS: product_lines should be 33,819,106 in every row.
SELECT 'dash_kpi' AS source, product_lines FROM dash_kpi
UNION ALL SELECT 'dash_dept_day_hour', SUM(product_lines) FROM dash_dept_day_hour
UNION ALL SELECT 'dash_order_number', SUM(product_lines) FROM dash_order_number
UNION ALL SELECT 'dash_basket_size', SUM(basket_size * baskets) FROM dash_basket_size;
