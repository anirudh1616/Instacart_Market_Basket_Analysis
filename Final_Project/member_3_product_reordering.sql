-- MEMBER 3: PRODUCT POPULARITY AND REORDERING

-- BASIC 1: Which products appear in the most observed order lines?
SELECT p.product_id, p.product_name, COUNT(*) AS product_lines
FROM order_products AS op
JOIN products AS p ON p.product_id = op.product_id
GROUP BY p.product_id, p.product_name
ORDER BY product_lines DESC, p.product_id
LIMIT 10;

-- BASIC 2: How many product lines are first-time purchases and reorders?
SELECT reordered, COUNT(*) AS product_lines
FROM order_products
WHERE reordered IN (0, 1)
GROUP BY reordered
ORDER BY reordered;

-- ADVANCED 1: Which commonly purchased products have the highest reorder rate?
-- The 100-line minimum is an illustrative threshold.
WITH product_stats AS (
    SELECT product_id, COUNT(*) AS product_lines, SUM(reordered) AS reorder_lines
    FROM order_products
    WHERE reordered IN (0, 1)
    GROUP BY product_id
    HAVING COUNT(*) >= 100
)
SELECT p.product_id, p.product_name, s.product_lines, s.reorder_lines,
       ROUND(100.0 * s.reorder_lines / s.product_lines, 2) AS reorder_pct,
       RANK() OVER (ORDER BY s.reorder_lines / s.product_lines DESC) AS reorder_rate_rank
FROM product_stats AS s
JOIN products AS p ON p.product_id = s.product_id
ORDER BY reorder_rate_rank, s.product_lines DESC, p.product_id
LIMIT 20;

-- ADVANCED 2: Rank the most purchased products within each aisle.
WITH product_counts AS (
    SELECT p.aisle_id, p.product_id, p.product_name, COUNT(*) AS product_lines
    FROM order_products AS op
    JOIN products AS p ON p.product_id = op.product_id
    GROUP BY p.aisle_id, p.product_id, p.product_name
), ranked AS (
    SELECT aisle_id, product_id, product_name, product_lines,
           DENSE_RANK() OVER (PARTITION BY aisle_id ORDER BY product_lines DESC) AS aisle_rank
    FROM product_counts
)
SELECT a.aisle, r.product_name, r.product_lines, r.aisle_rank
FROM ranked AS r
JOIN aisles AS a ON a.aisle_id = r.aisle_id
WHERE r.aisle_rank <= 3
ORDER BY a.aisle, r.aisle_rank, r.product_name;

-- ADVANCED 3: How much does each product contribute to its aisle's order lines?
WITH product_counts AS (
    SELECT p.aisle_id, p.product_id, p.product_name, COUNT(*) AS product_lines
    FROM order_products AS op
    JOIN products AS p ON p.product_id = op.product_id
    GROUP BY p.aisle_id, p.product_id, p.product_name
)
SELECT a.aisle, pc.product_name, pc.product_lines,
       ROUND(100.0 * pc.product_lines / SUM(pc.product_lines) OVER (PARTITION BY pc.aisle_id), 2) AS pct_of_aisle_lines
FROM product_counts AS pc
JOIN aisles AS a ON a.aisle_id = pc.aisle_id
ORDER BY pc.product_lines DESC, pc.product_id
LIMIT 20;

-- ADVANCED 4: Compare each aisle's reorder rate with the overall rate.
WITH aisle_stats AS (
    SELECT p.aisle_id, COUNT(*) AS product_lines, SUM(op.reordered) AS reorder_lines
    FROM order_products AS op
    JOIN products AS p ON p.product_id = op.product_id
    WHERE op.reordered IN (0, 1)
    GROUP BY p.aisle_id
)
SELECT a.aisle, s.product_lines,
       ROUND(100.0 * s.reorder_lines / s.product_lines, 2) AS aisle_reorder_pct,
       ROUND(100.0 * SUM(s.reorder_lines) OVER () / SUM(s.product_lines) OVER (), 2) AS overall_reorder_pct
FROM aisle_stats AS s
JOIN aisles AS a ON a.aisle_id = s.aisle_id
ORDER BY aisle_reorder_pct DESC, a.aisle;

-- ADVANCED 5: Which products are purchased by the most distinct customers?
WITH product_customers AS (
    SELECT op.product_id, COUNT(DISTINCT o.user_id) AS customers,
           COUNT(*) AS product_lines
    FROM order_products AS op
    JOIN orders AS o ON o.order_id = op.order_id
    GROUP BY op.product_id
)
SELECT p.product_name, pc.customers, pc.product_lines,
       ROUND(pc.product_lines / NULLIF(pc.customers, 0), 2) AS lines_per_customer,
       DENSE_RANK() OVER (ORDER BY pc.customers DESC) AS customer_reach_rank
FROM product_customers AS pc
JOIN products AS p ON p.product_id = pc.product_id
ORDER BY customer_reach_rank, p.product_id
LIMIT 20;
