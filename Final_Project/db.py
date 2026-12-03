"""Database helper for the dashboard: one engine, one cached query function."""
import pandas as pd
import streamlit as st
from sqlalchemy import bindparam, create_engine, text
from sqlalchemy.engine import URL

from queries import QUERIES

REQUIRED_TABLES = {
    "dash_kpi", "dash_day_hour", "dash_customer", "dash_order_number", "dash_product",
    "dash_dept_day_hour", "dash_basket_size", "dash_dept_pair", "v_order_lines_dept",
}


@st.cache_resource
def get_engine():
    """Create the MySQL engine once and share it between sessions."""
    cfg = st.secrets["mysql"]
    url = URL.create(
        "mysql+pymysql",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg.get("port", 3306)),
        database=cfg["database"],
        query={"charset": "utf8mb4"},
    )
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args={"connect_timeout": 5, "read_timeout": 600},
    )


def _statement(sql, params):
    """Build a text() statement. List values become an expanding IN (...) parameter."""
    stmt = text(sql)
    for name, value in params.items():
        if isinstance(value, (list, tuple)):
            stmt = stmt.bindparams(bindparam(name, expanding=True))
    return stmt


@st.cache_data(ttl=3600, show_spinner=False)
def run_query(sql, params):
    """Run one parameterized query and return a DataFrame (cached for one hour)."""
    with get_engine().connect() as conn:
        return pd.read_sql(_statement(sql, params), conn, params=params)


def run_live(name, params):
    """Run a fast query without the cache, so its time and plan are real."""
    with get_engine().connect() as conn:
        return pd.read_sql(_statement(QUERIES[name]["sql"].strip(), params), conn, params=params)


def server_version():
    """Return the MySQL version. Not cached, so it is a real connection check."""
    with get_engine().connect() as conn:
        return conn.execute(text("SELECT VERSION()")).scalar()


def missing_objects():
    """Return the summary tables and views that have not been created yet."""
    sql = text("SELECT table_name AS name FROM information_schema.tables WHERE table_schema = DATABASE()")
    with get_engine().connect() as conn:
        found = {row.name for row in conn.execute(sql)}
    return sorted(REQUIRED_TABLES - found)
