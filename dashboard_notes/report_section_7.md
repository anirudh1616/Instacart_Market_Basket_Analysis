# Section 7. Interactive Dashboard (draft)

## 7.1 Purpose

The dashboard brings the four members' SQL work into one Streamlit application. It is organized around one question: what drives grocery shopping patterns and reordering? Each member has one tab, and every chart comes from a query in that member's SQL file.

## 7.2 Architecture

**MySQL 8 → SQLAlchemy (PyMySQL) → pandas → Plotly → Streamlit**

1. **MySQL** stores the five normalized tables, the view `v_order_lines_dept`, the index `idx_orders_hour`, and eight small summary tables whose names start with `dash_`.
2. **SQLAlchemy** sends each query with bound parameters. Filter values are never pasted into the SQL text.
3. **pandas** receives the result as a DataFrame.
4. **Plotly** draws the chart.
5. **Streamlit** provides the page, the filters, and a one-hour cache of query results.

**Why summary tables?** `order_products` has 33,819,106 rows, and several of our original queries take from many seconds to minutes on it. `dashboard_prep.sql` runs the heavy work once (6 to 30 minutes in our tests, depending on MySQL's memory setting) and stores the results. The largest summary table has 206,209 rows, so the dashboard queries on them return in about 0.2 seconds or less. The tables keep the day, hour, and department columns that the filters need. Averages are stored as a sum and a count, so they stay correct for any filter.

**What runs live on the base tables?** Below the late-night chart, the app counts late-night orders directly in `orders` using `idx_orders_hour` and shows the time and the EXPLAIN plan. A button also runs the full join of five tables through the view and checks it against the chart. For hour 22 and later it returned 1,081,638 product lines, and all 21 departments matched the summary table.

**Performance evidence** (MySQL 8.0.46, EXPLAIN ANALYZE, one laptop). The first row uses MySQL's default 128 MB buffer pool, the second a 1 GB buffer pool.

| Query | Before | After |
| --- | --- | --- |
| Count late-night orders (hour ≥ 22) | Full table scan of 3.42 million orders, 5,936 ms | Covering range scan on `idx_orders_hour`, 101,511 rows, 27 ms |
| Late-night departments (5 tables through the view) | MySQL ignored the index and checked all 33.8 million product lines, 132.9 s | `STRAIGHT_JOIN` starts from `orders` and uses the index, 8.9 s |

The second row taught us that creating an index does not guarantee that MySQL uses it. We had to read the plan and set the join order. Memory matters too: with the default 128 MB buffer pool, the improved join still takes about a minute, because it reads about 82,000 pages from disk. This is why the chart itself uses a summary table.

**Filters.** The sidebar has day of week, hour range, department, Top-N, and minimum order lines. Some charts add their own control, such as minimum orders per customer or the late-night start hour. Each chart lists the filters it uses, because not every filter makes sense for every query.

## 7.3 Visualizations

The numbers below use the default filters.

**Order timing (Member 1)**

1. *When do customers place the most orders?* Heatmap of day code by hour. The busiest slot is day 1 at hour 10, with 55,671 orders.
2. *How do orders change from one hour to the next?* Bars with the LAG difference below. Orders peak at hour 10 (288,418), and the largest jump is into hour 8 (+86,333).
3. *Do ordering gaps differ by time of day?* Bar chart. Morning orders follow the shortest average gap (10.92 days) and overnight orders the longest (11.96 days). The difference is only about one day.

**Customer loyalty (Member 2)**

4. *How often do customers come back?* Bar chart of segments. Bi-weekly customers are the largest group (33.7%). Weekly customers are 11.9% of customers but average 40.6 orders each.
5. *Are experienced customers ordering more or less often?* Bar chart. 36.1% now order less often, 32.5% more often, and 31.3% about the same.
6. *Do baskets grow as customers place more orders?* Line chart. Average basket size stays near 10 products. It is 8.8 at order 100, but only 867 orders are behind that point.

**Product reordering (Member 3)**

7. *Which products do customers reorder most?* Top-N bar chart. With a minimum of 100 lines, Chocolate Love Bar leads at 92.2%, but it has only 102 lines, so the minimum filter matters.
8. *Which aisles are above or below the overall reorder rate?* Bars with a reference line at 59.0%. Milk is highest (78.2%) and spices seasonings lowest (15.3%).
9. *What are the top 3 products in this aisle?* Bar chart for a chosen aisle. In fresh fruits, Banana leads with 491,291 lines, and 84.5% of them are reorders.

**Baskets and departments (Member 4)**

10. *Which departments fill the basket?* Bar chart of share. Produce (29.2%) and dairy eggs (16.6%) make up almost 46% of product lines.
11. *Are baskets small, medium or large?* Bar chart. 49.5% of baskets are medium (6-15 products), 31.1% small, and 19.4% large.
12. *Which departments are bought together?* Heatmap with a top pairs table. Produce and dairy eggs appear together in 1,841,091 baskets.
13. *What do customers buy late at night?* Grouped bars with live checks on the base tables below. From hour 22, produce rises from 29.2% to 31.7% of product lines and beverages fall from 8.3% to 7.1%.

## 7.4 What the dashboard tells us

Reordering is strongest for fresh everyday products. Milk, fresh fruits, and eggs are well above the 59.0% overall rate, while spices and baking supplies are far below it. Produce and dairy also fill the most baskets and are bought together most often. Time of day changes how many orders arrive much more than it changes how long customers wait between orders.

## 7.5 Limitations

- The dataset gives day codes 0-6 without saying which weekday each one is, so we keep the codes.
- A gap of 30 days means 30 or more, so average gaps are too low for infrequent customers.
- Product lines are not quantities or revenue.
- 75,000 orders have no product details, so basket charts cover 3,346,083 orders.
- Summary tables must be rebuilt with `dashboard_prep.sql` if the base data changes.

## 7.6 Figures

The images are in the `screenshots` folder. Insert each one where the last column says, with its caption.

| Figure | File | Caption | Place it |
| --- | --- | --- | --- |
| 7.1 | `fig_7_01_overview.png` | Dashboard overview: connection status, KPIs, filters and tabs | 7.2, after the architecture steps |
| 7.17 | `fig_7_17_explain_before_after.png` | EXPLAIN before and after `idx_orders_hour` (output of `indexes.sql`) | 7.2, after the performance table |
| 7.16 | `fig_7_16_filter_produce.png` | Department filter set to produce; compare with Figure 7.8 | 7.2, after Filters |
| 7.2 | `fig_7_02_day_hour_heatmap.png` | Orders by day code and hour | 7.3, item 1 |
| 7.3 | `fig_7_03_hourly_change.png` | Orders per hour and change from the previous hour | 7.3, item 2 |
| 7.4 | `fig_7_04_gap_by_time_of_day.png` | Average days between orders by time of day | 7.3, item 3 |
| 7.5 | `fig_7_05_customer_segments.png` | Customers by average ordering gap | 7.3, item 4 |
| 7.6 | `fig_7_06_ordering_trend.png` | Experienced customers ordering more or less often | 7.3, item 5 |
| 7.7 | `fig_7_07_basket_by_order_number.png` | Average basket size by order number | 7.3, item 6 |
| 7.8 | `fig_7_08_top_reordered_products.png` | Products with the highest reorder rate | 7.3, item 7 |
| 7.9 | `fig_7_09_aisle_vs_overall.png` | Aisle reorder rates against the overall rate | 7.3, item 8 |
| 7.10 | `fig_7_10_top3_in_aisle.png` | Top 3 products in fresh fruits | 7.3, item 9 |
| 7.11 | `fig_7_11_department_share.png` | Share of product lines by department | 7.3, item 10 |
| 7.12 | `fig_7_12_basket_sizes.png` | Small, medium and large baskets | 7.3, item 11 |
| 7.13 | `fig_7_13_department_pairs.png` | Departments bought together | 7.3, item 12 |
| 7.14 | `fig_7_14_late_night.png` | Department share late at night and all day | 7.3, item 13 |
| 7.15 | `fig_7_15_live_check.png` | Live check: indexed count, EXPLAIN plan and full join | 7.3, after item 13 |

If space is short, put at least 8 of the 13 charts in the text (two per member) and move the rest to the appendix.
