"""Instacart dashboard (DATA 201 group project).

Run from this folder:  streamlit run app.py
Flow: MySQL -> SQLAlchemy (db.py) -> pandas -> Plotly -> Streamlit.
All SQL is in queries.py. Day codes stay numeric (0-6), as in the team's SQL files.
Two charts per member: the same two shown on that member's dashboard slide.
The presented query is always the first chart in each tab.
"""
import re
import time
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
from sqlalchemy.exc import SQLAlchemyError

import db
from queries import QUERIES

# Same colors as the charts in the team's cleaning notebook.
BLUE, ORANGE, GRAY = "#0072B2", "#D55E00", "#A5AFBB"
INK = "#1F2937"

st.set_page_config(page_title="Instacart Shopping Patterns", page_icon="🛒", layout="wide")


# ------------------------------------------------------------------ helpers
def query(name, **params):
    return db.run_query(QUERIES[name]["sql"].strip(), params)


@st.cache_data
def team_query(file_name, heading):
    """Read one query from a member's SQL file, so the app can show its source."""
    content = (Path(__file__).parent / file_name).read_text(encoding="utf-8")
    match = re.search(rf"-- {heading}:.*?(?=\n-- (?:BASIC|ADVANCED) \d|\n-- =====|\Z)", content, re.S)
    return match.group(0).strip() if match else f"-- See {heading} in {file_name}"


def style(fig, x_title, y_title, height=380):
    fig.update_layout(
        height=height, margin=dict(l=10, r=20, t=30, b=10), font=dict(color=INK, size=13),
        plot_bgcolor="white", paper_bgcolor="white", bargap=0.25,
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title_text=""),
    )
    fig.update_xaxes(title_text=x_title, gridcolor="#EEF1F4", zeroline=False, automargin=True)
    fig.update_yaxes(title_text=y_title, title_standoff=14, gridcolor="#EEF1F4", zeroline=False, automargin=True)
    return fig


def hbar(labels, values, colors, text, hover, x_title, y_title):
    """Horizontal bars, largest first. Positions are used, so equal names stay separate."""
    rows = list(range(len(labels)))
    fig = go.Figure(go.Bar(x=values, y=rows, orientation="h", marker_color=colors, text=text,
                           textposition="outside", cliponaxis=False, hovertext=hover, hoverinfo="text"))
    short = [name if len(name) <= 42 else name[:40] + "…" for name in labels]
    style(fig, x_title, y_title, height=max(260, 110 + 27 * len(rows)))
    fig.update_xaxes(range=[0, max(values) * 1.22])  # room for the labels at the bar ends
    fig.update_yaxes(tickvals=rows, ticktext=short, autorange="reversed", showgrid=False)
    return fig


def chart(name, title, params, build, insight, table=False, label=None):
    """Draw one chart block: title, chart, insight, SQL, and optional table + CSV."""
    info = QUERIES[name]
    st.markdown(f"#### {title}")
    if label:
        st.caption(label)
    try:
        with st.spinner("Querying MySQL..."):
            df = query(name, **params)
    except (SQLAlchemyError, pd.errors.DatabaseError) as error:
        if "doesn't exist" in str(error):
            st.error(" A summary table is missing. Run `dashboard_prep.sql`, then reload the page.")
        else:
            st.error(" This query failed. Check that MySQL is still running, then reload the page.")
        return
    if df.empty:
        st.info("No rows match these filters. Try a lower minimum or a wider range.")
    else:
        st.plotly_chart(build(df), width="stretch", theme=None, key=f"fig_{name}",
                        config={"displaylogo": False})
        st.markdown(f"**Insight:** {insight(df)}")
    st.caption(f"Filters used: {info['filters']}.")
    sql_expander(name, params)
    if table and not df.empty:
        with st.expander("Show table and download CSV"):
            st.dataframe(df, hide_index=True, width="stretch")
            st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8"),
                               file_name=f"{name}.csv", mime="text/csv", key=f"csv_{name}", on_click="ignore")


def sql_expander(name, params):
    info = QUERIES[name]
    with st.expander("Show SQL"):
        st.markdown("**Query sent to MySQL** (live on the base tables)" if info.get("live")
                    else "**Query sent to MySQL** (reads the small `dash_` summary tables)")
        st.code(info["sql"].strip(), language="sql")
        st.markdown("**Bound parameters:** " + ", ".join(f"`:{k}` = `{v}`" for k, v in params.items()))
        if "source" in info:
            file_name, heading = info["source"]
            st.markdown(f"**Team query it comes from:** `{file_name}`, {heading}")
            st.code(team_query(file_name, heading), language="sql")
        else:
            st.markdown(info["note"])


def day_list(days):
    return "all days" if len(days) == 7 else "day " + ", ".join(str(d) for d in days)


# -------------------------------------------------------- header + connection
st.title("🛒 Instacart Market Basket Analysis")
st.markdown("**Business question:** What drives grocery shopping patterns and reordering?")

try:
    version = db.server_version()
    missing = db.missing_objects()
except (FileNotFoundError, KeyError):
    st.error("No database settings found. Copy `.streamlit/secrets.toml.example` to "
             "`.streamlit/secrets.toml` and fill in your MySQL password.")
    st.stop()
except (SQLAlchemyError, RuntimeError):
    st.error(" Cannot connect to MySQL. Check that the server is running and that the host, "
             "user, password and database in `.streamlit/secrets.toml` are correct. Then reload the page.")
    st.stop()
if missing:
    st.warning(" Connected to MySQL, but these objects are missing: " + ", ".join(f"`{m}`" for m in missing)
               + ". Run `views.sql`, `indexes.sql` and `dashboard_prep.sql`, then reload the page.")
    st.stop()
st.caption(f" Connected to MySQL {version}, database `{st.secrets['mysql']['database']}`")


# ------------------------------------------------------------------- filters
def sidebar():
    departments = query("departments")
    names = dict(zip(departments["department_id"], departments["department"]))
    with st.sidebar:
        st.header("Filters")
        days = st.multiselect("Day of week (code 0-6)", list(range(7)), default=list(range(7)),
                              help="The dataset does not say which weekday each code means.")
        if not days:
            st.caption("No day chosen, so all days are used.")
        hour_from, hour_to = st.slider("Hour range", 0, 23, (0, 23))
        dept = st.selectbox("Department", [0] + list(names), format_func=lambda i: names.get(i, "All departments"))
        top_n = st.slider("Top-N", 5, 20, 10)
        min_lines = st.select_slider("Minimum order lines (products, aisles)",
                                     [20, 100, 500, 1000, 5000, 10000, 50000], value=100,
                                     help="Hides products and aisles with too few order lines to give a reliable rate.")
        st.caption("Each chart lists the filters it uses.")
        if st.button("Clear cached results"):
            st.cache_data.clear()
            st.rerun()
    return tuple(sorted(days)) or tuple(range(7)), hour_from, hour_to, int(dept), names.get(dept), top_n, min_lines


def kpi_row():
    kpi = query("kpi").iloc[0]
    cols = st.columns(4)
    cols[0].metric("Customers", f"{kpi.customers:,.0f}")
    cols[1].metric("Orders", f"{kpi.orders:,.0f}")
    cols[2].metric("Product lines", f"{kpi.product_lines:,.0f}")
    cols[3].metric("Overall reorder rate", f"{kpi.reorder_pct:.1f}%")
    sel = query("selection", **TIME, dept=DEPT).iloc[0]
    if pd.notna(sel.product_lines):
        st.caption(f"KPIs cover the whole database. **Your selection** ({day_list(DAYS)}, hours {HOUR_FROM}-{HOUR_TO}, "
                   f"{DEPT_NAME or 'all departments'}): {sel.product_lines:,.0f} product lines, "
                   f"{sel.reorder_pct:.1f}% reordered.")


# ------------------------------------------------------------------ member 1
def tab_member_1():
    # Chart 1: ADVANCED 4 (presented) - average gap by time of day vs the overall average.
    def gap(df):
        overall = df["overall_avg"].iloc[0]
        fig = go.Figure(go.Bar(
            x=df["time_group"].str[3:], y=df["avg_days_between_orders"], width=0.5,
            marker_color=[BLUE if v <= overall else ORANGE for v in df["avg_days_between_orders"]],
            text=[f"{v:.2f} ({d:+.2f})" for v, d in zip(df["avg_days_between_orders"], df["diff_from_overall_avg"])],
            textposition="inside", insidetextanchor="end", textfont=dict(color="white"),
            customdata=df["repeat_orders"],
            hovertemplate="%{x}<br>%{y:.2f} days<br>%{customdata:,.0f} repeat orders<extra></extra>"))
        style(fig, "Time of day of the order", "Average days since previous order")
        fig.add_hline(y=overall, line=dict(color=INK, width=2, dash="dash"),
                      annotation_text=f"Overall average {overall:.2f} days", annotation_position="top right")
        fig.update_yaxes(range=[0, df["avg_days_between_orders"].max() * 1.15])
        return fig

    def gap_insight(df):
        low = df.loc[df["avg_days_between_orders"].idxmin()]
        high = df.loc[df["avg_days_between_orders"].idxmax()]
        return (f"{low.time_group[3:]} orders follow the shortest gap ({low.avg_days_between_orders:.2f} days, "
                f"{low.diff_from_overall_avg:+.2f} vs the overall {low.overall_avg:.2f}) and "
                f"{high.time_group[3:].lower()} orders the longest ({high.avg_days_between_orders:.2f}, "
                f"{high.diff_from_overall_avg:+.2f}). Blue bars are at or below the overall average, orange above. "
                "A gap of 30 means 30 or more days, so averages are capped.")

    chart("m1_gap", "How long do customers wait between orders, by time of day?", TIME, gap, gap_insight,
          table=True, label="ADVANCED 4 (presented) · CASE + scalar subquery")
    st.divider()

    # Chart 2: ADVANCED 2 - orders per hour and the change from the hour before.
    def hourly(df):
        peak = df["total_orders"].max()
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.6, 0.4], vertical_spacing=0.08)
        fig.add_bar(x=df["order_hour_of_day"], y=df["total_orders"], row=1, col=1, showlegend=False,
                    marker_color=[ORANGE if v == peak else BLUE for v in df["total_orders"]],
                    hovertemplate="Hour %{x}<br>%{y:,.0f} orders<extra></extra>")
        fig.add_bar(x=df["order_hour_of_day"], y=df["difference"], row=2, col=1, showlegend=False,
                    marker_color=[GRAY if pd.isna(v) or v < 0 else BLUE for v in df["difference"]],
                    hovertemplate="Hour %{x}<br>%{y:+,.0f} vs previous hour<extra></extra>")
        style(fig, None, None, height=460)
        fig.update_yaxes(title_text="Orders", row=1, col=1)
        fig.update_yaxes(title_text="Change vs<br>previous hour", zeroline=True, zerolinecolor=GRAY, row=2, col=1)
        fig.update_xaxes(dtick=1, showgrid=False)
        fig.update_xaxes(title_text="Hour of day (0-23)", row=2, col=1)
        return fig

    def hourly_insight(df):
        top = df.loc[df["total_orders"].idxmax()]
        text = f"Orders peak at hour {top.order_hour_of_day:.0f} ({top.total_orders:,.0f} orders, in orange)"
        if df["difference"].max() > 0:
            jump = df.loc[df["difference"].idxmax()]
            text += (f", and the largest jump is into hour {jump.order_hour_of_day:.0f} "
                     f"(+{jump.difference:,.0f} over the hour before)")
        return text + "."

    chart("m1_hourly", "How do orders change from one hour to the next?", TIME, hourly, hourly_insight,
          table=True, label="ADVANCED 2 · window function LAG()")


# ------------------------------------------------------------------ member 2
def tab_member_2():
    # Chart 1: ADVANCED 3 (presented) - top customers by share of reordered items.
    min_lines = st.select_slider("Minimum product lines per customer", [20, 50, 100, 200, 500, 1000], value=20,
                                 key="m2_min_lines", help="Same as HAVING COUNT(*) >= 20 in ADVANCED 3.")

    def top_reorder(df):
        fig = hbar([f"Customer {u}" for u in df["user_id"]], df["reorder_pct"], BLUE,
                   df["reorder_pct"].map("{:.1f}%".format),
                   [f"Customer {u}<br>{r:.2f}% reordered (rank {k})<br>{rl:,.0f} of {pl:,.0f} product lines"
                    for u, r, k, rl, pl in zip(df["user_id"], df["reorder_pct"], df["reorder_rank"],
                                               df["reordered_lines"], df["product_lines"])],
                   "Reordered product lines (%)", "Customer")
        fig.update_xaxes(range=[0, 112], tickvals=[0, 20, 40, 60, 80, 100])
        return fig

    def top_reorder_insight(df):
        top, last = df.iloc[0], df.iloc[-1]
        return (f"Among customers with at least {min_lines} product lines, customer {int(top.user_id)} reorders "
                f"{top.reorder_pct:.1f}% of {top.product_lines:,.0f} lines, and all top {len(df)} reorder at least "
                f"{last.reorder_pct:.1f}%: these customers buy almost only what they bought before.")

    chart("m2_top_reorder", "Which customers reorder the most?", {"min_lines": min_lines, "top_n": TOP_N},
          top_reorder, top_reorder_insight, table=True, label="ADVANCED 3 (presented) · CTE + JOIN + HAVING + RANK()")
    st.divider()

    # Chart 2: ADVANCED 1 - customers grouped by their average gap between orders.
    min_orders = st.slider("Minimum orders per customer", 1, 50, 1, key="min_orders",
                           help="Used by the customer segment chart.")

    def segments(df):
        return hbar(df["customer_segment"].str[3:].tolist(), df["customers"], BLUE,
                    [f"{c:,.0f} ({p:.1f}%)" for c, p in zip(df["customers"], df["pct_of_customers"])],
                    [f"{s[3:]}<br>{c:,.0f} customers<br>{a:.1f} orders on average"
                     for s, c, a in zip(df["customer_segment"], df["customers"], df["avg_orders"])],
                    "Customers", "Average gap between orders")

    def segments_insight(df):
        top = df.loc[df["customers"].idxmax()]
        loyal = df.loc[df["avg_orders"].idxmax()]
        if top.customer_segment == loyal.customer_segment:
            return (f"{top.customer_segment[3:]} customers are the largest group here ({top.pct_of_customers:.1f}%) "
                    f"and also place the most orders ({top.avg_orders:.1f} on average)."
                    + (f" Among customers with at least {min_orders} orders, nobody orders less often than every two weeks."
                       if df["customer_segment"].str[0].isin(["1", "2"]).all() else ""))
        return (f"The largest segment is {top.customer_segment[3:]} with {top.pct_of_customers:.1f}% of customers, while "
                f"{loyal.customer_segment[3:]} customers are only {loyal.pct_of_customers:.1f}% but place the most orders "
                f"({loyal.avg_orders:.1f} on average).")

    chart("m2_segments", "How often do customers come back?", {"min_orders": min_orders},
          segments, segments_insight, table=True, label="ADVANCED 1 · CTE + CASE + window over GROUP BY")


# ------------------------------------------------------------------ member 3
def tab_member_3():
    rates = {"dept": DEPT, "min_lines": MIN_LINES, "top_n": TOP_N}
    where = f"in {DEPT_NAME}" if DEPT_NAME else "in the store"

    # Chart 1: ADVANCED 1 (presented) - products ranked by reorder rate with RANK().
    def products(df):
        fig = hbar(df["product_name"].tolist(), df["reorder_pct"], BLUE, df["reorder_pct"].map("{:.1f}%".format),
                   [f"{n}<br>Aisle: {a}<br>{r:.2f}% reordered (rank {k})<br>{c:,.0f} order lines" for n, a, r, k, c in
                    zip(df["product_name"], df["aisle"], df["reorder_pct"], df["reorder_rate_rank"], df["product_lines"])],
                   "Reorder rate (% of product lines)", "Product")
        fig.update_xaxes(range=[0, 108], tickvals=[0, 20, 40, 60, 80, 100])
        return fig

    def products_insight(df):
        top = df.iloc[0]
        return (f"{top.product_name} has the highest reorder rate {where}: {top.reorder_pct:.1f}% of its "
                f"{top.product_lines:,.0f} order lines are repeat purchases.")

    chart("m3_products", "Which products do customers reorder most?", rates, products, products_insight,
          table=True, label="ADVANCED 1 (presented) · CTE + window function RANK()")
    st.divider()

    # Chart 2: ADVANCED 4 - aisles above or below the overall reorder rate.
    def aisles(df):
        overall = df["overall_reorder_pct"].iloc[0]
        fig = hbar(df["aisle"].tolist(), df["aisle_reorder_pct"],
                   [BLUE if v >= overall else ORANGE for v in df["aisle_reorder_pct"]],
                   df["aisle_reorder_pct"].map("{:.1f}%".format),
                   [f"{a}<br>{r:.2f}% reordered ({r - overall:+.2f} points vs overall)<br>{c:,.0f} order lines"
                    for a, r, c in zip(df["aisle"], df["aisle_reorder_pct"], df["product_lines"])],
                   "Reorder rate (% of product lines)", "Aisle")
        fig.add_vline(x=overall, line=dict(color=INK, width=2, dash="dash"))
        fig.add_annotation(x=overall, y=1, yref="paper", yanchor="bottom", yshift=3, showarrow=False,
                           text=f"Overall {overall:.1f}%")
        fig.update_xaxes(range=[0, 108], tickvals=[0, 20, 40, 60, 80, 100])
        return fig

    def aisles_insight(df):
        high, low = df.iloc[0], df.iloc[-1]
        return (f"{high.aisle.capitalize()} has the highest reorder rate shown ({high.aisle_reorder_pct:.1f}%) and {low.aisle} "
                f"the lowest ({low.aisle_reorder_pct:.1f}%), against {high.overall_reorder_pct:.1f}% overall. "
                "Blue bars are at or above the overall rate, orange bars are below it.")

    chart("m3_aisles", f"Which aisles are above or below the overall reorder rate? (highest {TOP_N} and lowest {TOP_N})",
          rates, aisles, aisles_insight, table=True, label="ADVANCED 4 · derived table + CROSS JOIN overall rate")


# ------------------------------------------------------------------ member 4
def tab_member_4():
    # Chart 1: ADVANCED 6 (presented) - late-night share vs all day, plus the live view/index check.
    late_night()
    st.divider()

    # Chart 2: ADVANCED 1 - share of all product lines per department.
    def share(df):
        return hbar(df["department"].tolist(), df["pct_of_product_lines"],
                    [ORANGE if d == DEPT else BLUE for d in df["department_id"]],
                    df["pct_of_product_lines"].map("{:.1f}%".format),
                    [f"{d}<br>{p:.2f}% of product lines<br>{c:,.0f} lines" for d, p, c in
                     zip(df["department"], df["pct_of_product_lines"], df["product_lines"])],
                    "Share of product lines (%)", "Department")

    def share_insight(df):
        text = (f"{df.iloc[0].department.capitalize()} is the largest department, and the top two together hold "
                f"{df['pct_of_product_lines'].head(2).sum():.1f}% of all product lines.")
        chosen = df[df["department_id"] == DEPT]
        if not chosen.empty:
            row = chosen.iloc[0]
            text += (f" {row.department.capitalize()} (in orange) ranks {row.department_rank:.0f} "
                     f"with {row.pct_of_product_lines:.1f}%.")
        return text

    chart("m4_share", "Which departments fill the basket?", TIME, share, share_insight,
          table=True, label="ADVANCED 1 · CTE + window SUM() OVER () + RANK()")


@st.fragment
def late_night():
    """Late-night chart plus live checks. A fragment, so its slider reruns only this part."""
    start_hour = st.slider("Late night starts at hour", 20, 23, 22, key="start_hour")

    def late(df):
        fig = go.Figure()
        for column, name, color in [("late_night_pct", f"Hour {start_hour} and later", BLUE), ("all_day_pct", "All day", GRAY)]:
            fig.add_bar(x=df["department"], y=df[column], name=name, marker_color=color,
                        hovertemplate="%{x}<br>%{y:.2f}% of product lines<extra>" + name + "</extra>")
        fig.update_layout(barmode="group", bargroupgap=0.08)
        return style(fig, "Department", "Share of product lines (%)", height=420)

    def late_insight(df):
        diff = df["late_night_pct"] - df["all_day_pct"]
        up, down = df.loc[diff.idxmax()], df.loc[diff.idxmin()]
        return (f"From hour {start_hour}, {up.department} gains the most share compared with the whole day "
                f"({up.all_day_pct:.1f}% to {up.late_night_pct:.1f}%) and {down.department} loses the most "
                f"({down.all_day_pct:.1f}% to {down.late_night_pct:.1f}%).")

    chart("m4_late_night", "What do customers buy late at night?", {"start_hour": start_hour}, late, late_insight,
          table=True, label="ADVANCED 6 (presented) · view + index + STRAIGHT_JOIN")
    live_check({"start_hour": start_hour})


def live_check(params):
    """Run the view and the index live on the base tables."""
    st.markdown("##### Live check on the base tables: view and index")
    try:
        started = time.perf_counter()
        count = db.run_live("m4_late_count", params).iloc[0, 0]
        ms = (time.perf_counter() - started) * 1000
        plan = db.run_live("m4_late_explain", params)
        st.markdown(f"MySQL just counted **{count:,} orders** from hour {params['start_hour']} in the `orders` table "
                    f"in **{ms:,.0f} ms**, using the index `idx_orders_hour`."
                    if plan["key"].iloc[0] == "idx_orders_hour" else
                    f"MySQL counted **{count:,} orders** in {ms:,.0f} ms. Run `indexes.sql` to add the index.")
        sql_expander("m4_late_count", params)
        with st.expander("Show EXPLAIN for the late-night join (orders + view)"):
            st.dataframe(plan[["table", "type", "key", "rows", "Extra"]], hide_index=True, width="stretch")
            st.caption("MySQL starts from orders (o) with a range scan on the index, then looks up the tables inside the view.")
        if st.button("Run the full late-night join live", help="Reads the base tables through the view. "
                     "It can take a minute or more the first time, then it is cached for one hour."):
            with st.spinner("Joining five tables through the view. This can take a minute or more..."):
                started = time.perf_counter()
                live = query("m4_late_live", **params)
                seconds = time.perf_counter() - started
            summary = query("m4_late_night", **params)
            both = live.merge(summary, on="department", suffixes=("_live", "_summary"))
            same = len(both) == len(live) == len(summary) and (
                both["product_lines_live"] == both["product_lines_summary"]).all()
            how = "from the cache" if seconds < 0.1 else f"in {seconds:.1f} seconds"
            if same:
                st.success(f"The live join returned {live['product_lines'].sum():,.0f} product lines {how}. "
                           f"All {len(live)} departments match the chart above.")
            else:
                st.warning("The live result differs from the chart. Run `dashboard_prep.sql` again.")
            sql_expander("m4_late_live", params)
    except SQLAlchemyError:
        st.error("The live query failed. Check that MySQL is still running, then reload the page.")


# ---------------------------------------------------------------------- page
try:
    DAYS, HOUR_FROM, HOUR_TO, DEPT, DEPT_NAME, TOP_N, MIN_LINES = sidebar()
    TIME = {"days": DAYS, "hour_from": HOUR_FROM, "hour_to": HOUR_TO}
    kpi_row()
    tabs = st.tabs(["1 · Order timing", "2 · Customer loyalty", "3 · Product reordering", "4 · Baskets & departments"],
                   on_change="rerun", key="member_tab")
    # Only the open tab runs its queries, so every tab loads quickly.
    for tab, render in zip(tabs, [tab_member_1, tab_member_2, tab_member_3, tab_member_4]):
        if tab.open:
            with tab:
                render()
except SQLAlchemyError:
    st.error(" A database query failed. Check that MySQL is still running and that "
             "`dashboard_prep.sql` finished, then reload the page.")
