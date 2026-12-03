-- VIEWS
-- MySQL 8+. Run after the base tables are loaded. Safe to run again.

USE instacart_normalized;

-- MEMBER 4: one row per product line, with its aisle and department names.
-- It stores the order_products -> products -> aisles -> departments join once,
-- so later queries do not need to repeat it.
CREATE OR REPLACE VIEW v_order_lines_dept AS
SELECT op.order_id, op.product_id, p.product_name,
       op.add_to_cart_order, op.reordered,
       a.aisle_id, a.aisle,
       d.department_id, d.department
FROM order_products AS op
JOIN products AS p ON p.product_id = op.product_id
JOIN aisles AS a ON a.aisle_id = p.aisle_id
JOIN departments AS d ON d.department_id = a.department_id;

-- Quick check: the first few lines of the view.
SELECT * FROM v_order_lines_dept LIMIT 5;
