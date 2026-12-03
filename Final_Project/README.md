# Final Project

This folder contains the updated SQL queries for our Instacart project.

The queries use the normalized database structure. Earlier project files
remain in the main repository.


## Dashboard (added by Member 4)

A Streamlit app that answers one question with live SQL: **What drives grocery
shopping patterns and reordering?** It has 13 charts in four tabs, one tab per member.

![Dashboard overview](../dashboard_notes/screenshots/fig_7_01_overview.png)

More screenshots are in [`dashboard_notes/screenshots`](../dashboard_notes/screenshots).

### Files

| File | What it does |
| --- | --- |
| `app.py` | The dashboard page: filters, tabs, charts |
| `queries.py` | Every SQL query the app runs, with the team query it comes from |
| `db.py` | MySQL connection and cached query function |
| `views.sql` | View `v_order_lines_dept` |
| `indexes.sql` | Index `idx_orders_hour`, with EXPLAIN before and after |
| `dashboard_prep.sql` | Builds the small `dash_` summary tables |
| `load_data.sql` | Optional: loads the cleaned CSV files instead of the dump |
| `requirements.txt` | Python packages for the dashboard (the notebook has its own in `Cleaning/`) |

### Run steps

You need MySQL 8+ and Python 3 (tested with MySQL 8.0.46 and Python 3.14). Run the commands
from this `Final_Project` folder. If `mysql` is not found on Windows, add
`C:\Program Files\MySQL\MySQL Server 8.0\bin` to your PATH.

**1. Install the packages**

```
python -m pip install -r requirements.txt
```

**2. Load the database** (skip this if `instacart_normalized` is already loaded)

```
mysql -u root -p -e "CREATE DATABASE instacart_normalized"
mysql -u root -p instacart_normalized -e "source database_schema.sql"
```

Then load the data in one of two ways:

- **The dump.** Run `git lfs pull` to get the real `normalized_data.sql.gz` (about 204 MB; GitHub's
  "Download ZIP" may contain only a 134-byte pointer file). Unzip it, then run
  `mysql -u root -p instacart_normalized -e "source normalized_data.sql"`.
- **The cleaned CSV files.** Follow the steps at the top of `load_data.sql`.

Expected rows: departments 21, aisles 134, products 49,688, orders 3,421,083, order_products 33,819,106.

**3. Create the view, the index and the summary tables, in this order**

```
mysql -u root -p -e "source views.sql"
mysql -u root -p -e "source indexes.sql"
mysql -u root -p -e "source dashboard_prep.sql"
```

`dashboard_prep.sql` took 6 to 30 minutes in our tests, depending on MySQL's memory setting
(`innodb_buffer_pool_size`). Its last query should show
33,819,106 product lines in all four rows. Use the command line for this step, because MySQL
Workbench may time out.

**4. Add your MySQL password**

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and edit it.
`secrets.toml` is in `.gitignore`, so the password stays out of Git.

**5. Start the dashboard**

```
python -m streamlit run app.py
```

It opens at http://localhost:8501.

### Which query is behind each chart?

Under every chart, **Show SQL** displays the exact query, its parameter values and the
team query it comes from.

| Tab | Chart | Reads | Source query | Member |
| --- | --- | --- | --- | --- |
| 1 | When do customers place the most orders? | `dash_day_hour` | `member_1_order_patterns.sql`, ADVANCED 3 | 1 |
| 1 | How do orders change from one hour to the next? | `dash_day_hour` | `member_1_order_patterns.sql`, ADVANCED 2 | 1 |
| 1 | Do ordering gaps differ by time of day? | `dash_day_hour` | `member_1_order_patterns.sql`, ADVANCED 4 | 1 |
| 2 | How often do customers come back? | `dash_customer` | `member_2_customer_loyalty.sql`, ADVANCED 1 | 2 |
| 2 | Are experienced customers ordering more or less often? | `dash_customer` | `member_2_customer_loyalty.sql`, ADVANCED 2 | 2 |
| 2 | Do baskets grow as customers place more orders? | `dash_order_number` | `member_2_customer_loyalty.sql`, ADVANCED 4 | 2 |
| 3 | Which products do customers reorder most? | `dash_product` | `member_3_product_reordering.sql`, ADVANCED 1 | 3 |
| 3 | Which aisles are above or below the overall reorder rate? | `dash_product` | `member_3_product_reordering.sql`, ADVANCED 4 | 3 |
| 3 | What are the top 3 products in this aisle? | `dash_product` | `member_3_product_reordering.sql`, ADVANCED 2 | 3 |
| 4 | Which departments fill the basket? | `dash_dept_day_hour` | `member_4_basket_departments.sql`, ADVANCED 1 | 4 |
| 4 | Are baskets small, medium or large? | `dash_basket_size` | `member_4_basket_departments.sql`, ADVANCED 2 | 4 |
| 4 | Which departments are bought together? (heatmap and top pairs table) | `dash_dept_pair` | `member_4_basket_departments.sql`, ADVANCED 3 | 4 |
| 4 | What do customers buy late at night? | `dash_dept_day_hour`, plus live checks on `orders` and `v_order_lines_dept` | `member_4_basket_departments.sql`, ADVANCED 6 | 4 |

Below the late-night chart, the app also queries the base tables live. A count on `orders` uses
`idx_orders_hour`, and EXPLAIN shows the plan for the join through the view. The button **Run the full
late-night join live** runs that join and checks it against the chart. It took about a minute from
hour 22 on our laptop, then the result is cached for one hour.
