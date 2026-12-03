"""Instacart dashboard (DATA 201 group project).

Run from this folder:  streamlit run app.py
Flow: MySQL -> SQLAlchemy (db.py) -> pandas -> Plotly -> Streamlit.
All SQL is in queries.py. Day codes stay numeric (0-6), as in the team's SQL files.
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
BLUES = [[0, "#EAF3FA"], [0.5, "#5BA3CF"], [1, "#004A75"]]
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


def chart(name, title, params, build, insight, table=False):
    """Draw one chart block: title, chart, insight, SQL, and optional table + CSV."""
    info = QUERIES[name]
    st.markdown(f"#### {title}")
    try:
        with st.spinner("Querying MySQL..."):
            df = query(name, **params)
    except SQLAlchemyError:
        st.error("🔴 This query failed. Check that MySQL is still running, then reload the page.")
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
    st.error("🔴 Cannot connect to MySQL. Check that the server is running and that the host, "
             "user, password and database in `.streamlit/secrets.toml` are correct. Then reload the page.")
    st.stop()
if missing:
    st.warning("🟡 Connected to MySQL, but these objects are missing: " + ", ".join(f"`{m}`" for m in missing)
               + ". Run `views.sql`, `indexes.sql` and `dashboard_prep.sql`, then reload the page.")
    st.stop()
st.caption(f"🟢 Connected to MySQL {version}, database `{st.secrets['mysql']['database']}`")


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
        min_lines = st.select_slider("Minimum order lines", [20, 100, 500, 1000, 5000, 10000, 50000], value=100,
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
    def heatmap(df):
        grid = df.pivot(index="order_dow", columns="order_hour_of_day", values="total_orders")
        fig = go.Figure(go.Heatmap(
            z=grid.values, x=grid.columns, y=[str(d) for d in grid.index], colorscale=BLUES, xgap=2, ygap=2,
            colorbar=dict(title="Orders", tickformat="~s"),
            hovertemplate="Day %{y}, hour %{x}<br>%{z:,.0f} orders<extra></extra>"))
        style(fig, "Hour of day (0-23)", "Day code (0-6)")
        fig.update_xaxes(dtick=1, showgrid=False)
        fig.update_yaxes(type="category", autorange="reversed", showgrid=False)
        return fig

    def heatmap_insight(df):
        top = df.loc[df["total_orders"].idxmax()]
        return (f"The busiest slot is day {top.order_dow:.0f} at hour {top.order_hour_of_day:.0f}, "
                f"with {top.total_orders:,.0f} orders.")

    chart("m1_heatmap", "When do customers place the most orders?", TIME, heatmap, heatmap_insight)
    st.divider()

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

    chart("m1_hourly", "How do orders change from one hour to the next?", TIME, hourly, hourly_insight, table=True)
    st.divider()

    def gap(df):
        fig = go.Figure(go.Bar(
            x=df["time_group"].str[3:], y=df["avg_days_between_orders"], marker_color=BLUE, width=0.5,
            text=df["avg_days_between_orders"].map("{:.2f}".format), textposition="outside",
            customdata=df["repeat_orders"],
            hovertemplate="%{x}<br>%{y:.2f} days<br>%{customdata:,.0f} repeat orders<extra></extra>"))
        style(fig, "Time of day of the order", "Average days since previous order")
        fig.update_yaxes(range=[0, df["avg_days_between_orders"].max() * 1.15])
        return fig

    def gap_insight(df):
        if len(df) < 2:
            return f"The average gap is {df['avg_days_between_orders'].iloc[0]:.2f} days in this time range."
        low = df.loc[df["avg_days_between_orders"].idxmin()]
        high = df.loc[df["avg_days_between_orders"].idxmax()]
        return (f"{low.time_group[3:]} orders follow the shortest gaps ({low.avg_days_between_orders:.2f} days) and "
                f"{high.time_group[3:].lower()} orders the longest ({high.avg_days_between_orders:.2f} days), "
                f"a difference of {high.avg_days_between_orders - low.avg_days_between_orders:.2f} days. "
                "A gap of 30 means 30 or more days, so averages are capped.")

    chart("m1_gap", "Do ordering gaps differ by time of day?", TIME, gap, gap_insight)


# ------------------------------------------------------------------ member 2
def tab_member_2():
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
        return (f"The largest segment is {top.customer_segment[3:]} with {top.pct_of_customers:.1f}% of customers, while "
                f"{loyal.customer_segment[3:]} customers place the most orders ({loyal.avg_orders:.1f} on average).")

    chart("m2_segments", "How often do customers come back?", {"min_orders": min_orders},
          segments, segments_insight, table=True)
    st.divider()

    threshold = st.slider("Days of change that count as more or less often", 1, 7, 2, key="threshold")

    def trend(df):
        colors = {"Ordering more often": BLUE, "Ordering less often": ORANGE, "About the same": GRAY}
        return hbar(df["trend"].tolist(), df["customers"], [colors[t] for t in df["trend"]],
                    [f"{c:,.0f} ({p:.1f}%)" for c, p in zip(df["customers"], df["pct_of_customers"])],
                    [f"{t}<br>{c:,.0f} customers<br>Early gap {e:.1f} days, recent gap {r:.1f} days" for t, c, e, r in
                     zip(df["trend"], df["customers"], df["avg_early_gap_days"], df["avg_recent_gap_days"])],
                    "Customers with 15 or more orders", "Change in ordering gap")

    def trend_insight(df):
        pct = df.set_index("trend")["pct_of_customers"]
        more, less = pct.get("Ordering more often", 0), pct.get("Ordering less often", 0)
        word = "more" if more > less else "less"
        return (f"Among experienced customers, {more:.1f}% now order more often and {less:.1f}% less often than in "
                f"their first orders, so experienced customers who change tend to order {word} often.")

    chart("m2_trend", "Are experienced customers ordering more or less often?", {"threshold": threshold},
          trend, trend_insight, table=True)
    st.divider()

    def basket(df):
        fig = go.Figure(go.Scatter(
            x=df["order_number"], y=df["avg_products_per_order"], mode="lines", line=dict(color=BLUE, width=2),
            customdata=df["number_of_orders"],
            hovertemplate="Order number %{x}<br>%{y:.2f} products on average<br>"
                          "%{customdata:,.0f} orders<extra></extra>"))
        style(fig, "Order number (1 = a customer's first order)", "Average products per order")
        fig.update_yaxes(rangemode="tozero")
        fig.update_layout(hovermode="x")
        return fig

    def basket_insight(df):
        first, last = df.iloc[0], df.iloc[-1]
        return (f"Average basket size goes from {first.avg_products_per_order:.1f} products at order "
                f"{first.order_number:.0f} to {last.avg_products_per_order:.1f} at order {last.order_number:.0f}, but only "
                f"{last.number_of_orders:,.0f} orders are behind that last point "
                f"(compared with {first.number_of_orders:,.0f} at the first).")

    chart("m2_basket", "Do baskets grow as customers place more orders?", TIME, basket, basket_insight, table=True)


# ------------------------------------------------------------------ member 3
def tab_member_3():
    rates = {"dept": DEPT, "min_lines": MIN_LINES, "top_n": TOP_N}
    where = f"in {DEPT_NAME}" if DEPT_NAME else "in the store"

    def products(df):
        fig = hbar(df["product_name"].tolist(), df["reorder_pct"], BLUE, df["reorder_pct"].map("{:.1f}%".format),
                   [f"{n}<br>Aisle: {a}<br>{r:.2f}% reordered<br>{c:,.0f} order lines" for n, a, r, c in
                    zip(df["product_name"], df["aisle"], df["reorder_pct"], df["product_lines"])],
                   "Reorder rate (% of product lines)", "Product")
        fig.update_xaxes(range=[0, 108], tickvals=[0, 20, 40, 60, 80, 100])
        return fig

    def products_insight(df):
        top = df.iloc[0]
        return (f"{top.product_name} has the highest reorder rate {where}: {top.reorder_pct:.1f}% of its "
                f"{top.product_lines:,.0f} order lines are repeat purchases.")

    chart("m3_products", "Which products do customers reorder most?", rates, products, products_insight, table=True)
    st.divider()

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
          rates, aisles, aisles_insight, table=True)
    st.divider()

    aisle_list = query("m3_aisle_list", dept=DEPT)
    names = dict(zip(aisle_list["aisle_id"], aisle_list["aisle"]))
    aisle_id = st.selectbox("Choose an aisle", list(names), format_func=names.get, key=f"aisle_{DEPT}",
                            help="Sorted by order lines. The Department filter limits this list.")

    def top3(df):
        return hbar(df["product_name"].tolist(), df["product_lines"], BLUE, df["product_lines"].map("{:,.0f}".format),
                    [f"{n}<br>{c:,.0f} order lines<br>{r:.1f}% reordered" for n, c, r in
                     zip(df["product_name"], df["product_lines"], df["reorder_pct"])],
                    "Product lines", "Product")

    def top3_insight(df):
        top = df.iloc[0]
        return (f"{top.product_name} leads {top.aisle} with {top.product_lines:,.0f} order lines, "
                f"and {top.reorder_pct:.1f}% of them are reorders.")

    chart("m3_aisle_top3", "What are the top 3 products in this aisle?", {"aisle_id": int(aisle_id)},
          top3, top3_insight)


# ------------------------------------------------------------------ member 4
def tab_member_4():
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

    chart("m4_share", "Which departments fill the basket?", TIME, share, share_insight, table=True)
    st.divider()

    def baskets(df):
        fig = go.Figure(go.Bar(
            x=df["basket_group"].str[3:], y=df["baskets"], marker_color=BLUE, width=0.5,
            text=[f"{b:,.0f} ({p:.1f}%)" for b, p in zip(df["baskets"], df["pct_of_baskets"])], textposition="outside",
            customdata=df[["avg_product_lines", "reorder_pct_of_lines"]],
            hovertemplate="%{x}<br>%{y:,.0f} baskets<br>%{customdata[0]:.1f} products on average"
                          "<br>%{customdata[1]:.1f}% of lines reordered<extra></extra>"))
        style(fig, "Basket size (product lines)", "Baskets")
        fig.update_yaxes(range=[0, df["baskets"].max() * 1.15])
        return fig

    def baskets_insight(df):
        top = df.loc[df["baskets"].idxmax()]
        return (f"{top.basket_group[3:]} baskets are the most common ({top.pct_of_baskets:.1f}%), with "
                f"{top.avg_product_lines:.1f} products on average.")

    chart("m4_baskets", "Are baskets small, medium or large?", TIME, baskets, baskets_insight, table=True)
    st.divider()

    def pairs(df):
        both = pd.concat([df, df.rename(columns={"department_1": "department_2", "department_2": "department_1"})])
        order = both.groupby("department_1")["baskets_together"].sum().sort_values(ascending=False).index
        grid = both.pivot(index="department_1", columns="department_2", values="baskets_together")
        grid = grid.reindex(index=order, columns=order)
        fig = go.Figure(go.Heatmap(
            z=grid.values, x=order, y=order, colorscale=BLUES, xgap=1, ygap=1, hoverongaps=False,
            colorbar=dict(title="Baskets", tickformat="~s"),
            hovertemplate="%{y} + %{x}<br>%{z:,.0f} baskets<extra></extra>"))
        style(fig, "Department", "Department", height=640)
        fig.update_xaxes(tickangle=-45, showgrid=False)
        fig.update_yaxes(autorange="reversed", showgrid=False)
        return fig

    def pairs_insight(df):
        top = df.iloc[0]
        return (f"{top.department_1.capitalize()} and {top.department_2} are bought together most often, "
                f"in {top.baskets_together:,.0f} baskets.")

    chart("m4_pairs", "Which departments are bought together?", TIME, pairs, pairs_insight)

    top_params = {**TIME, "dept": DEPT, "top_n": TOP_N}
    top_pairs = query("m4_top_pairs", **top_params)
    st.markdown(f"**Top {TOP_N} pairs" + (f" with {DEPT_NAME}**" if DEPT_NAME else "**"))
    st.dataframe(top_pairs, hide_index=True, width="stretch",
                 column_config={"baskets_together": st.column_config.NumberColumn(format="localized")})
    st.download_button("Download CSV", top_pairs.to_csv(index=False).encode("utf-8"), file_name="m4_top_pairs.csv",
                       mime="text/csv", key="csv_m4_top_pairs", on_click="ignore")
    st.caption(f"Filters used: {QUERIES['m4_top_pairs']['filters']}.")
    sql_expander("m4_top_pairs", top_params)
    st.divider()
    late_night()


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

    chart("m4_late_night", "What do customers buy late at night?",
          {"start_hour": start_hour}, late, late_insight, table=True)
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
        st.error("🔴 The live query failed. Check that MySQL is still running, then reload the page.")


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
    st.error("🔴 A database query failed. Check that MySQL is still running and that "
             "`dashboard_prep.sql` finished, then reload the page.")
