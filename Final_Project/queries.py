"""Every SQL query used by app.py.

Each entry has the SQL, the team query it comes from (file + heading), and the
filters it uses. Values such as :top_n are bound parameters, never f-strings.
"""

M1 = "member_1_order_patterns.sql"
M2 = "member_2_customer_loyalty.sql"
M3 = "member_3_product_reordering.sql"
M4 = "member_4_basket_departments.sql"

QUERIES = {
    # ---------------------------------------------------------------- header
    "departments": {
        "sql": "SELECT department_id, department FROM departments ORDER BY department",
    },
    "kpi": {
        "sql": """
SELECT customers, orders, product_lines,
       ROUND(100.0 * reorder_lines / product_lines, 2) AS reorder_pct
FROM dash_kpi""",
    },
    "selection": {
        "sql": """
SELECT SUM(product_lines) AS product_lines,
       ROUND(100.0 * SUM(reorder_lines) / SUM(product_lines), 2) AS reorder_pct
FROM dash_dept_day_hour
WHERE order_dow IN :days
  AND order_hour_of_day BETWEEN :hour_from AND :hour_to
  AND (:dept = 0 OR department_id = :dept)""",
    },
    # -------------------------------------------------------------- member 1
    "m1_heatmap": {
        "source": (M1, "ADVANCED 3"),
        "filters": "day, hour",
        "sql": """
SELECT order_dow, order_hour_of_day, total_orders,
       RANK() OVER (PARTITION BY order_dow ORDER BY total_orders DESC) AS hour_rank
FROM dash_day_hour
WHERE order_dow IN :days
  AND order_hour_of_day BETWEEN :hour_from AND :hour_to
ORDER BY order_dow, order_hour_of_day""",
    },
    "m1_hourly": {
        "source": (M1, "ADVANCED 2"),
        "filters": "day, hour",
        "sql": """
WITH hourly_counts AS (
    SELECT order_hour_of_day, SUM(total_orders) AS total_orders
    FROM dash_day_hour
    WHERE order_dow IN :days
      AND order_hour_of_day BETWEEN :hour_from AND :hour_to
    GROUP BY order_hour_of_day
)
SELECT order_hour_of_day, total_orders,
       LAG(total_orders) OVER (ORDER BY order_hour_of_day) AS previous_hour_orders,
       total_orders - LAG(total_orders) OVER (ORDER BY order_hour_of_day) AS difference
FROM hourly_counts
ORDER BY order_hour_of_day""",
    },
    "m1_gap": {
        "source": (M1, "ADVANCED 4"),
        "filters": "day, hour",
        "sql": """
WITH time_groups AS (
    SELECT repeat_orders, gap_days_sum,
           CASE WHEN order_hour_of_day < 6 THEN '1. Overnight (00-05)'
                WHEN order_hour_of_day < 12 THEN '2. Morning (06-11)'
                WHEN order_hour_of_day < 18 THEN '3. Afternoon (12-17)'
                ELSE '4. Evening (18-23)' END AS time_group
    FROM dash_day_hour
    WHERE order_dow IN :days
      AND order_hour_of_day BETWEEN :hour_from AND :hour_to
)
SELECT time_group, SUM(repeat_orders) AS repeat_orders,
       ROUND(SUM(gap_days_sum) / SUM(repeat_orders), 2) AS avg_days_between_orders
FROM time_groups
GROUP BY time_group
ORDER BY time_group""",
    },
    # -------------------------------------------------------------- member 2
    "m2_segments": {
        "source": (M2, "ADVANCED 1"),
        "filters": "minimum orders per customer (slider in this tab)",
        "sql": """
WITH segments AS (
    SELECT total_orders,
           CASE WHEN avg_gap_days IS NULL THEN '5. No known gap'
                WHEN avg_gap_days <= 7 THEN '1. Weekly (0-7 days)'
                WHEN avg_gap_days <= 14 THEN '2. Bi-weekly (over 7-14 days)'
                WHEN avg_gap_days <= 21 THEN '3. Occasional (over 14-21 days)'
                ELSE '4. Rare (over 21 days)' END AS customer_segment
    FROM dash_customer
    WHERE total_orders >= :min_orders
)
SELECT customer_segment, COUNT(*) AS customers,
       ROUND(AVG(total_orders), 1) AS avg_orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_customers
FROM segments
GROUP BY customer_segment
ORDER BY customer_segment""",
    },
    "m2_trend": {
        "source": (M2, "ADVANCED 2"),
        "filters": "change threshold in days (slider in this tab)",
        "sql": """
WITH trends AS (
    SELECT early_gap, recent_gap,
           CASE WHEN recent_gap < early_gap - :threshold THEN 'Ordering more often'
                WHEN recent_gap > early_gap + :threshold THEN 'Ordering less often'
                ELSE 'About the same' END AS trend
    FROM dash_customer
    WHERE early_gap IS NOT NULL AND recent_gap IS NOT NULL
)
SELECT trend, COUNT(*) AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_customers,
       ROUND(AVG(early_gap), 1) AS avg_early_gap_days,
       ROUND(AVG(recent_gap), 1) AS avg_recent_gap_days
FROM trends
GROUP BY trend
ORDER BY customers DESC""",
    },
    "m2_basket": {
        "source": (M2, "ADVANCED 4"),
        "filters": "day, hour",
        "sql": """
WITH order_averages AS (
    SELECT order_number, SUM(number_of_orders) AS number_of_orders,
           SUM(product_lines) / SUM(number_of_orders) AS avg_products
    FROM dash_order_number
    WHERE order_dow IN :days
      AND order_hour_of_day BETWEEN :hour_from AND :hour_to
    GROUP BY order_number
)
SELECT order_number, number_of_orders, ROUND(avg_products, 2) AS avg_products_per_order,
       ROUND(LAG(avg_products) OVER (ORDER BY order_number), 2) AS previous_order_number_avg
FROM order_averages
ORDER BY order_number""",
    },
    # -------------------------------------------------------------- member 3
    "m3_products": {
        "source": (M3, "ADVANCED 1"),
        "filters": "department, Top-N, minimum order lines",
        "sql": """
SELECT product_id, product_name, aisle, product_lines, reorder_lines,
       ROUND(100.0 * reorder_lines / product_lines, 2) AS reorder_pct,
       RANK() OVER (ORDER BY reorder_lines / product_lines DESC) AS reorder_rate_rank
FROM dash_product
WHERE product_lines >= :min_lines
  AND (:dept = 0 OR department_id = :dept)
ORDER BY reorder_rate_rank, product_lines DESC, product_id
LIMIT :top_n""",
    },
    "m3_aisles": {
        "source": (M3, "ADVANCED 4"),
        "filters": "department, Top-N, minimum order lines",
        "sql": """
WITH aisle_stats AS (
    SELECT aisle_id, aisle, department_id,
           SUM(product_lines) AS product_lines, SUM(reorder_lines) AS reorder_lines
    FROM dash_product
    GROUP BY aisle_id, aisle, department_id
), rates AS (
    -- The overall rate is calculated before filtering, so it stays the same.
    SELECT aisle, department_id, product_lines,
           ROUND(100.0 * reorder_lines / product_lines, 2) AS aisle_reorder_pct,
           ROUND(100.0 * SUM(reorder_lines) OVER () / SUM(product_lines) OVER (), 2) AS overall_reorder_pct
    FROM aisle_stats
), ranked AS (
    SELECT aisle, product_lines, aisle_reorder_pct, overall_reorder_pct,
           ROW_NUMBER() OVER (ORDER BY aisle_reorder_pct DESC, aisle) AS high_rank,
           ROW_NUMBER() OVER (ORDER BY aisle_reorder_pct, aisle DESC) AS low_rank
    FROM rates
    WHERE product_lines >= :min_lines
      AND (:dept = 0 OR department_id = :dept)
)
SELECT aisle, product_lines, aisle_reorder_pct, overall_reorder_pct
FROM ranked
WHERE high_rank <= :top_n OR low_rank <= :top_n
ORDER BY aisle_reorder_pct DESC, aisle""",
    },
    "m3_aisle_list": {
        "sql": """
SELECT aisle_id, aisle, SUM(product_lines) AS product_lines
FROM dash_product
WHERE (:dept = 0 OR department_id = :dept)
GROUP BY aisle_id, aisle
ORDER BY product_lines DESC""",
    },
    "m3_aisle_top3": {
        "source": (M3, "ADVANCED 2"),
        "filters": "aisle (list in this tab, limited by department)",
        "sql": """
WITH ranked AS (
    SELECT aisle, product_id, product_name, product_lines,
           ROUND(100.0 * reorder_lines / product_lines, 2) AS reorder_pct,
           DENSE_RANK() OVER (PARTITION BY aisle_id ORDER BY product_lines DESC) AS aisle_rank
    FROM dash_product
    WHERE aisle_id = :aisle_id
)
SELECT aisle, product_id, product_name, product_lines, reorder_pct, aisle_rank
FROM ranked
WHERE aisle_rank <= 3
ORDER BY aisle_rank, product_name""",
    },
    # -------------------------------------------------------------- member 4
    "m4_share": {
        "source": (M4, "ADVANCED 1"),
        "filters": "day, hour (the chosen department is highlighted)",
        "sql": """
WITH department_counts AS (
    SELECT d.department_id, d.department, SUM(s.product_lines) AS product_lines
    FROM dash_dept_day_hour AS s
    JOIN departments AS d ON d.department_id = s.department_id
    WHERE s.order_dow IN :days
      AND s.order_hour_of_day BETWEEN :hour_from AND :hour_to
    GROUP BY d.department_id, d.department
)
SELECT department_id, department, product_lines,
       ROUND(100.0 * product_lines / SUM(product_lines) OVER (), 2) AS pct_of_product_lines,
       RANK() OVER (ORDER BY product_lines DESC) AS department_rank
FROM department_counts
ORDER BY department_rank, department""",
    },
    "m4_baskets": {
        "source": (M4, "ADVANCED 2"),
        "filters": "day, hour",
        "sql": """
WITH basket_groups AS (
    SELECT CASE WHEN basket_size <= 5 THEN '1. Small (1-5)'
                WHEN basket_size <= 15 THEN '2. Medium (6-15)'
                ELSE '3. Large (16+)' END AS basket_group,
           baskets, basket_size * baskets AS product_lines, reorder_lines
    FROM dash_basket_size
    WHERE order_dow IN :days
      AND order_hour_of_day BETWEEN :hour_from AND :hour_to
)
SELECT basket_group, SUM(baskets) AS baskets,
       ROUND(SUM(product_lines) / SUM(baskets), 2) AS avg_product_lines,
       ROUND(100.0 * SUM(baskets) / SUM(SUM(baskets)) OVER (), 2) AS pct_of_baskets,
       ROUND(100.0 * SUM(reorder_lines) / SUM(product_lines), 2) AS reorder_pct_of_lines
FROM basket_groups
GROUP BY basket_group
ORDER BY basket_group""",
    },
    "m4_pairs": {
        "source": (M4, "ADVANCED 3"),
        "filters": "day, hour",
        "sql": """
SELECT d1.department AS department_1, d2.department AS department_2,
       SUM(p.baskets_together) AS baskets_together
FROM dash_dept_pair AS p
JOIN departments AS d1 ON d1.department_id = p.dept1
JOIN departments AS d2 ON d2.department_id = p.dept2
WHERE p.order_dow IN :days
  AND p.order_hour_of_day BETWEEN :hour_from AND :hour_to
GROUP BY p.dept1, p.dept2, d1.department, d2.department
ORDER BY baskets_together DESC, department_1, department_2""",
    },
    "m4_top_pairs": {
        "source": (M4, "ADVANCED 3"),
        "filters": "day, hour, department, Top-N",
        "sql": """
SELECT d1.department AS department_1, d2.department AS department_2,
       SUM(p.baskets_together) AS baskets_together
FROM dash_dept_pair AS p
JOIN departments AS d1 ON d1.department_id = p.dept1
JOIN departments AS d2 ON d2.department_id = p.dept2
WHERE p.order_dow IN :days
  AND p.order_hour_of_day BETWEEN :hour_from AND :hour_to
  AND (:dept = 0 OR p.dept1 = :dept OR p.dept2 = :dept)
GROUP BY p.dept1, p.dept2, d1.department, d2.department
ORDER BY baskets_together DESC, department_1, department_2
LIMIT :top_n""",
    },
    "m4_late_night": {
        "source": (M4, "ADVANCED 6"),
        "filters": "start hour (slider above this chart)",
        "sql": """
WITH late_night AS (
    SELECT department_id, SUM(product_lines) AS product_lines
    FROM dash_dept_day_hour
    WHERE order_hour_of_day >= :start_hour
    GROUP BY department_id
), all_day AS (
    SELECT department_id,
           100.0 * SUM(product_lines) / SUM(SUM(product_lines)) OVER () AS all_day_pct
    FROM dash_dept_day_hour
    GROUP BY department_id
)
SELECT d.department, l.product_lines,
       ROUND(100.0 * l.product_lines / SUM(l.product_lines) OVER (), 2) AS late_night_pct,
       ROUND(a.all_day_pct, 2) AS all_day_pct
FROM late_night AS l
JOIN all_day AS a ON a.department_id = l.department_id
JOIN departments AS d ON d.department_id = l.department_id
ORDER BY l.product_lines DESC, d.department""",
    },
    # The next three run live on the base tables.
    "m4_late_count": {
        "live": True,
        "note": "The same query is in `indexes.sql`, with EXPLAIN before and after the index.",
        "sql": """
SELECT COUNT(*) AS late_night_orders
FROM orders
WHERE order_hour_of_day >= :start_hour""",
    },
    "m4_late_live": {
        "source": (M4, "ADVANCED 6"),
        "live": True,
        "sql": """
SELECT v.department, COUNT(*) AS product_lines
FROM orders AS o
STRAIGHT_JOIN v_order_lines_dept AS v ON v.order_id = o.order_id
WHERE o.order_hour_of_day >= :start_hour
GROUP BY v.department_id, v.department
ORDER BY product_lines DESC, v.department""",
    },
}
# EXPLAIN of the live query: it returns the plan at once, without running the query.
QUERIES["m4_late_explain"] = {"live": True, "sql": "EXPLAIN" + QUERIES["m4_late_live"]["sql"]}
