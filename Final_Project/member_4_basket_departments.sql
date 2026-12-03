-- MEMBER 4: BASKET COMPOSITION AND DEPARTMENT BEHAVIOR
-- Research topic: grocery shopping patterns and product reordering behavior.
-- MySQL 8+. Uses the normalized products -> aisles -> departments relationship.
-- Each order-product row represents one product line, not revenue or quantity.
-- The dataset supplies products for prior/train orders, not test-order products.
-- Queries may take time on the full 33.8 million-row order_products table.

USE instacart_normalized;

-- BASIC 1: How many product lines appear in each department?
SELECT d.department, COUNT(*) AS product_lines
FROM order_products AS op
JOIN products AS p ON p.product_id = op.product_id
JOIN aisles AS a ON a.aisle_id = p.aisle_id
JOIN departments AS d ON d.department_id = a.department_id
GROUP BY d.department_id, d.department
ORDER BY product_lines DESC, d.department;

-- BASIC 2: What is the average number of product lines per observed basket?
SELECT ROUND(COUNT(*) / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS avg_lines_per_basket,
       COUNT(DISTINCT order_id) AS baskets_with_product_details
FROM order_products;

-- ADVANCED 1: What share of product lines belongs to each department?
WITH department_counts AS (
    SELECT d.department_id, d.department, COUNT(*) AS product_lines
    FROM order_products AS op
    JOIN products AS p ON p.product_id = op.product_id
    JOIN aisles AS a ON a.aisle_id = p.aisle_id
    JOIN departments AS d ON d.department_id = a.department_id
    GROUP BY d.department_id, d.department
)
SELECT department, product_lines,
       ROUND(100.0 * product_lines / SUM(product_lines) OVER (), 2) AS pct_of_product_lines,
       RANK() OVER (ORDER BY product_lines DESC) AS department_rank
FROM department_counts
ORDER BY department_rank, department;

-- ADVANCED 2: How many baskets are small, medium, or large?
-- These basket size thresholds are illustrative choices.
WITH basket_sizes AS (
    SELECT order_id, COUNT(*) AS product_lines
    FROM order_products
    GROUP BY order_id
), basket_groups AS (
    SELECT CASE WHEN product_lines <= 5 THEN '1. Small (1-5)'
                WHEN product_lines <= 15 THEN '2. Medium (6-15)'
                ELSE '3. Large (16+)' END AS basket_group,
           product_lines
    FROM basket_sizes
)
SELECT basket_group, COUNT(*) AS baskets,
       ROUND(AVG(product_lines), 2) AS avg_product_lines,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_baskets
FROM basket_groups
GROUP BY basket_group
ORDER BY basket_group;

-- ADVANCED 3: Which department pairs occur most often in the same basket?
-- DISTINCT prevents several products in one department from multiplying pairs.
WITH basket_departments AS (
    SELECT DISTINCT op.order_id, a.department_id
    FROM order_products AS op
    JOIN products AS p ON p.product_id = op.product_id
    JOIN aisles AS a ON a.aisle_id = p.aisle_id
    WHERE a.department_id IS NOT NULL
), pairs AS (
    SELECT b1.department_id AS dept1, b2.department_id AS dept2,
           COUNT(*) AS baskets_together
    FROM basket_departments AS b1
    JOIN basket_departments AS b2
      ON b1.order_id = b2.order_id AND b1.department_id < b2.department_id
    GROUP BY b1.department_id, b2.department_id
)
SELECT d1.department AS department_1, d2.department AS department_2, p.baskets_together
FROM pairs AS p
JOIN departments AS d1 ON d1.department_id = p.dept1
JOIN departments AS d2 ON d2.department_id = p.dept2
ORDER BY p.baskets_together DESC, department_1, department_2
LIMIT 10;

-- ADVANCED 4: How does reorder share vary by basket size?
WITH basket_stats AS (
    SELECT order_id, COUNT(*) AS product_lines, SUM(reordered) AS reordered_lines
    FROM order_products
    WHERE reordered IN (0, 1)
    GROUP BY order_id
), grouped AS (
    SELECT CASE WHEN product_lines <= 5 THEN '1. Small (1-5)'
                WHEN product_lines <= 15 THEN '2. Medium (6-15)'
                ELSE '3. Large (16+)' END AS basket_group,
           product_lines, reordered_lines
    FROM basket_stats
)
SELECT basket_group, COUNT(*) AS baskets,
       ROUND(100.0 * SUM(reordered_lines) / SUM(product_lines), 2) AS reorder_pct_of_lines,
       ROUND(AVG(100.0 * reordered_lines / product_lines), 2) AS avg_basket_reorder_pct
FROM grouped
GROUP BY basket_group
ORDER BY basket_group;

-- ADVANCED 5: Which department is most frequent in each customer basket?

WITH basket_department_counts AS (
    SELECT op.order_id, a.department_id, COUNT(*) AS product_lines
    FROM order_products AS op
    JOIN products AS p ON p.product_id = op.product_id
    JOIN aisles AS a ON a.aisle_id = p.aisle_id
    GROUP BY op.order_id, a.department_id
), ranked AS (
    SELECT order_id, department_id, product_lines,
           RANK() OVER (PARTITION BY order_id ORDER BY product_lines DESC) AS department_rank
    FROM basket_department_counts
)
SELECT r.order_id, d.department, r.product_lines
FROM ranked AS r
JOIN departments AS d ON d.department_id = r.department_id
WHERE r.department_rank = 1
ORDER BY r.order_id, d.department
LIMIT 50;

-- =====================================================================
-- ADDED FOR THE FINAL DASHBOARD: view, index, and late-night query.
-- Run views.sql and indexes.sql first. They create v_order_lines_dept and
-- idx_orders_hour, and indexes.sql shows EXPLAIN before and after the index.
-- =====================================================================

-- ADVANCED 6: What do customers buy late at night (hour 22 and later)?
-- Uses the view (4-table join) and the index on orders(order_hour_of_day).
-- STRAIGHT_JOIN makes MySQL start from orders. Without it, MySQL 8.0 ignored the
-- index and checked all 33.8 million product lines: 133 s instead of 9 s with a
-- 1 GB buffer pool. With the default 128 MB, this version takes about a minute.
SELECT v.department, COUNT(*) AS product_lines,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS late_night_pct,
       RANK() OVER (ORDER BY COUNT(*) DESC) AS department_rank
FROM orders AS o
STRAIGHT_JOIN v_order_lines_dept AS v ON v.order_id = o.order_id
WHERE o.order_hour_of_day >= 22
GROUP BY v.department_id, v.department
ORDER BY department_rank, v.department;

-- ADVANCED 7: How does MySQL run the late-night query?
-- In the plan, look for "Covering index range scan on o using idx_orders_hour".
EXPLAIN FORMAT=TREE
SELECT v.department, COUNT(*) AS product_lines
FROM orders AS o
STRAIGHT_JOIN v_order_lines_dept AS v ON v.order_id = o.order_id
WHERE o.order_hour_of_day >= 22
GROUP BY v.department_id, v.department;
