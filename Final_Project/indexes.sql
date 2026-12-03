-- INDEXES
-- MySQL 8+. Run after views.sql. Safe to run again: the index is dropped first,
-- so EXPLAIN always shows a true "before" and "after".

USE instacart_normalized;

-- MySQL has no DROP INDEX IF EXISTS, so check information_schema first.
SET @drop_sql = (
    SELECT IF(COUNT(*) > 0,
              'DROP INDEX idx_orders_hour ON orders',
              'SELECT ''idx_orders_hour does not exist yet'' AS note')
    FROM information_schema.statistics
    WHERE table_schema = DATABASE()
      AND table_name = 'orders' AND index_name = 'idx_orders_hour'
);
PREPARE drop_stmt FROM @drop_sql;
EXECUTE drop_stmt;
DEALLOCATE PREPARE drop_stmt;

-- BEFORE: type = ALL, so MySQL reads every row of orders.
EXPLAIN
SELECT COUNT(*) AS late_night_orders
FROM orders
WHERE order_hour_of_day >= 22;

EXPLAIN ANALYZE
SELECT COUNT(*) AS late_night_orders
FROM orders
WHERE order_hour_of_day >= 22;

-- MEMBER 4: index for filtering orders by hour.
CREATE INDEX idx_orders_hour ON orders(order_hour_of_day);
ANALYZE TABLE orders;

-- AFTER: type = range on idx_orders_hour, so only late-night rows are read.
EXPLAIN
SELECT COUNT(*) AS late_night_orders
FROM orders
WHERE order_hour_of_day >= 22;

EXPLAIN ANALYZE
SELECT COUNT(*) AS late_night_orders
FROM orders
WHERE order_hour_of_day >= 22;
