# Demo script (about 2.5 minutes)

## 10 minutes before you present

1. Start MySQL, then run `python -m streamlit run app.py`.
2. Open all four tabs once. On tab 4, scroll to the bottom, press "Run the full late-night join live" and wait about a minute for the green message. Keep the late-night slider at 22. The result stays cached for one hour, so it will appear at once in the demo.
3. Do not press "Clear cached results" or restart the app after this.
4. Set the filters back to: all days, hours 0-23, all departments, Top-N 10, minimum 100.

## Script

**0:00 Opening (20 s).** Point at the title and KPI row.
"Our question is: what drives grocery shopping patterns and reordering? This app is connected to our MySQL database. It covers 206 thousand customers, 3.4 million orders and 33.8 million product lines. 59 percent of those lines are reorders."

**0:20 Tab 1 (25 s).** Point at the dark cells, then the orange bar.
"The busiest slot is day 1 at 10 in the morning. The lower chart uses the LAG window function to compare each hour with the one before. The biggest jump is into 8 a.m."

**0:45 Tab 2 (25 s).** Point at the segment bars.
"Weekly shoppers are only 12 percent of customers, but they average about 41 orders each. Among experienced customers, slightly more are slowing down than speeding up."

**1:10 Tab 3 (35 s).** Set Minimum order lines to 10000, then choose Department = produce.
"The first chart ranks products by reorder rate. When I raise the minimum, the value goes to MySQL as a parameter and the query runs again. Rare products disappear. In the aisle chart, the dashed line is the overall rate of 59 percent. Milk is at 78 percent and spices are at 15."
(Show the aisle chart before you choose produce, because the department filter hides milk and spices.)

**1:45 Tab 4 (40 s).** Scroll to the heatmap, then to the late-night chart and the live check. Open the EXPLAIN section, then press the button.
"Produce and dairy are bought together in 1.8 million baskets. After 10 p.m., produce takes a larger share and beverages a smaller one. Here MySQL counts the late-night orders live, in milliseconds, using our index on order hour. EXPLAIN shows the index in the plan. This button runs the full join through our view on the base tables. I ran it before class, so it comes from the cache, and all 21 departments match the chart. Under every chart you can see the exact SQL and the team query it came from."

**2:25 Close (10 s).**
"So reordering is strongest for fresh everyday products like milk, fruit and eggs. Thank you."

# Likely questions

**1. Why do you use summary tables? Is it still live data?**
"The charts query MySQL every time a new filter value is used. But `order_products` has 33.8 million rows, so heavy queries would take up to minutes. We run that work once in `dashboard_prep.sql` and store small tables in the same database. On tab 4, a live count and a live join read the base tables directly, and the join matches the summary table. The trade-off is that we must run the prep file again if the data changes. We also compared the summary results with the original team queries."

**2. How does a filter change the SQL, and how do you prevent SQL injection?**
"The SQL text is fixed and has placeholders such as `:top_n` and `:dept`. The filter value is sent as a bound parameter through SQLAlchemy, so it is treated as a value and never as SQL code. For department, we use `(:dept = 0 OR department_id = :dept)`, where 0 means all departments."

**3. What does caching do?**
"`st.cache_resource` keeps one database engine for the app. `st.cache_data` keeps each result for one hour. The key is the SQL plus its parameters, so a new filter value runs a new query and a repeated one returns at once."

**4. What did the index improve, and how do you know?**
"We ran EXPLAIN before and after. Counting late-night orders went from a full scan of 3.4 million rows, about 5.9 seconds, to a range scan of about 101 thousand rows, 27 milliseconds. For the full join, MySQL first ignored the index and took 133 seconds. We used STRAIGHT_JOIN to start from `orders`, and it dropped to about 9 seconds. Both were measured with a 1 GB buffer pool. With the default 128 MB it takes about a minute, so the chart uses a summary table."

**5. Is a view faster than writing the join yourself?**
"No. A normal MySQL view stores the query, not the data. It saves us from repeating a four-table join and keeps it consistent. The speed comes from the index and the join order."
