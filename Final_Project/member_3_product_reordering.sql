-- MEMBER 3: PRODUCT POPULARITY AND REORDERING
-- Techniques: JOINs, GROUP BY, CTEs, window functions (RANK, DENSE_RANK),
-- GROUP BY WITH ROLLUP, derived tables (subqueries in FROM).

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
-- Technique: CTE + HAVING + window function (RANK).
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
-- Technique: chained CTEs + window function (DENSE_RANK with PARTITION BY).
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

-- ADVANCED 3: How much does each aisle contribute to its department and to all
-- product lines, with department subtotals and a grand total?
-- Technique: GROUP BY ... WITH ROLLUP over the 3NF hierarchy
-- (products -> aisles -> departments). ROLLUP adds one subtotal row per
-- department (aisle = NULL) and one grand-total row (department = NULL).
-- The derived table first reduces 33.8 million lines to 134 aisle rows.
SELECT CASE WHEN d.department IS NULL THEN '== ALL DEPARTMENTS ==' ELSE d.department END AS department,
       CASE WHEN d.department IS NULL THEN ''
            WHEN a.aisle IS NULL THEN '-- department total --'
            ELSE a.aisle END AS aisle,
       SUM(s.product_lines) AS product_lines,
       ROUND(100.0 * SUM(s.product_lines) / (SELECT COUNT(*) FROM order_products), 2) AS pct_of_all_lines,
       ROUND(100.0 * SUM(s.reorder_lines) / SUM(s.product_lines), 2) AS reorder_pct
FROM (SELECT p.aisle_id, COUNT(*) AS product_lines, SUM(op.reordered) AS reorder_lines
      FROM order_products AS op
      JOIN products AS p ON p.product_id = op.product_id
      GROUP BY p.aisle_id) AS s
JOIN aisles AS a ON a.aisle_id = s.aisle_id
JOIN departments AS d ON d.department_id = a.department_id
GROUP BY d.department, a.aisle WITH ROLLUP;

-- ADVANCED 4: Compare each aisle's reorder rate with the overall rate.
-- Technique: derived tables (subqueries in FROM) + CROSS JOIN.
-- One derived table holds per-aisle totals; a one-row derived table holds the
-- overall rate, which the CROSS JOIN attaches to every aisle row.
SELECT a.aisle, s.product_lines,
       ROUND(100.0 * s.reorder_lines / s.product_lines, 2) AS aisle_reorder_pct,
       ROUND(overall.overall_pct, 2) AS overall_reorder_pct,
       CASE WHEN 100.0 * s.reorder_lines / s.product_lines > overall.overall_pct
            THEN 'Above overall' ELSE 'At or below overall' END AS vs_overall
FROM (SELECT p.aisle_id, COUNT(*) AS product_lines, SUM(op.reordered) AS reorder_lines
      FROM order_products AS op
      JOIN products AS p ON p.product_id = op.product_id
      WHERE op.reordered IN (0, 1)
      GROUP BY p.aisle_id) AS s
JOIN aisles AS a ON a.aisle_id = s.aisle_id
CROSS JOIN (SELECT 100.0 * SUM(reordered) / COUNT(*) AS overall_pct
            FROM order_products
            WHERE reordered IN (0, 1)) AS overall
ORDER BY aisle_reorder_pct DESC, a.aisle;

-- ADVANCED 5: Which products are purchased by the most distinct customers?
-- Technique: CTE + COUNT(DISTINCT) + window function (DENSE_RANK).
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