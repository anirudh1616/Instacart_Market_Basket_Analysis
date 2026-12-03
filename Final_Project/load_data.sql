-- LOAD THE CLEANED CSV FILES INTO instacart_normalized
-- Alternative to normalized_data.sql.gz (the Git LFS dump). Use one or the other.
-- Run database_schema.sql first, on an EMPTY database. Then start the mysql
-- client from the folder that holds the five CSV files:
--   mysql --local-infile=1 -u root -p instacart_normalized
--   mysql> source <path to>/load_data.sql
-- The server must also allow it: SET GLOBAL local_infile = 1;
--
-- Do not open orders.csv in Excel first: Excel silently cuts it to 1,048,576 rows.

USE instacart_normalized;

LOAD DATA LOCAL INFILE 'departments.csv' INTO TABLE departments
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
LINES TERMINATED BY '\n' IGNORE 1 LINES
(department_id, department);

-- 3NF step: the source keeps department_id on products. Each aisle belongs to
-- exactly one department, so department_id moves to aisles.
CREATE TEMPORARY TABLE staging_products (
    product_id INT PRIMARY KEY,
    product_name TEXT NOT NULL,
    aisle_id INT NOT NULL,
    department_id INT NOT NULL
);
LOAD DATA LOCAL INFILE 'products.csv' INTO TABLE staging_products
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
LINES TERMINATED BY '\n' IGNORE 1 LINES
(product_id, product_name, aisle_id, department_id);

CREATE TEMPORARY TABLE staging_aisles (aisle_id INT PRIMARY KEY, aisle TEXT NOT NULL);
LOAD DATA LOCAL INFILE 'aisles.csv' INTO TABLE staging_aisles
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' ESCAPED BY ''
LINES TERMINATED BY '\n' IGNORE 1 LINES
(aisle_id, aisle);

-- SELECT DISTINCT would give a duplicate-key error here if an aisle had two departments.
INSERT INTO aisles (aisle_id, aisle, department_id)
SELECT sa.aisle_id, sa.aisle, m.department_id
FROM staging_aisles AS sa
JOIN (SELECT DISTINCT aisle_id, department_id FROM staging_products) AS m
  ON m.aisle_id = sa.aisle_id;

INSERT INTO products (product_id, product_name, aisle_id)
SELECT product_id, product_name, aisle_id FROM staging_products;

-- A blank gap means "first order", so it becomes NULL. eval_set is not used.
LOAD DATA LOCAL INFILE 'orders.csv' INTO TABLE orders
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES
(order_id, user_id, @eval_set, order_number, order_dow, order_hour_of_day, @gap)
SET days_since_prior_order = NULLIF(TRIM(TRAILING '\r' FROM @gap), '');

-- The product index and foreign key are put back after the load, because
-- building them once is much faster than updating them 33.8 million times.
ALTER TABLE order_products DROP FOREIGN KEY fk_order_products_product;
ALTER TABLE order_products DROP KEY fk_order_products_product;

LOAD DATA LOCAL INFILE 'order_products.csv' INTO TABLE order_products
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES
(order_id, product_id, add_to_cart_order, reordered);

ALTER TABLE order_products ADD KEY fk_order_products_product (product_id);
-- With checks on, MySQL copies the whole table to add a foreign key. Checks are
-- off only for this statement, and the next query does the same check by hand.
SET foreign_key_checks = 0;
ALTER TABLE order_products ADD CONSTRAINT fk_order_products_product
    FOREIGN KEY (product_id) REFERENCES products (product_id);
SET foreign_key_checks = 1;

-- Expected: 0 product IDs without a matching product.
SELECT COUNT(*) AS orphan_product_ids
FROM (SELECT DISTINCT product_id FROM order_products) AS used
LEFT JOIN products AS p ON p.product_id = used.product_id
WHERE p.product_id IS NULL;

-- Expected: 21 / 134 / 49688 / 3421083 / 33819106
SELECT 'departments' AS table_name, COUNT(*) AS row_count FROM departments
UNION ALL SELECT 'aisles', COUNT(*) FROM aisles
UNION ALL SELECT 'products', COUNT(*) FROM products
UNION ALL SELECT 'orders', COUNT(*) FROM orders
UNION ALL SELECT 'order_products', COUNT(*) FROM order_products;
