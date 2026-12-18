import os
import duckdb
import streamlit as st

# ---------------------------------------------------------
# Website Sessions Dashboard
# - Streamlit for the dashboard
# - DuckDB raw SQL queries for ALL the data (NO pandas)
# - Data comes from transformed_output.parquet (made by transform.py)
# ---------------------------------------------------------

st.set_page_config(page_title="Website Sessions Dashboard", layout="wide")

# Path of the parquet file (same folder as this file)
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transformed_output.parquet")


# Small helper: run a raw SQL query and return the rows as a list
def run_query(sql, params=None):
    con = duckdb.connect()
    rows = con.execute(sql, params or []).fetchall()
    con.close()
    return rows


st.title("Website Sessions Dashboard")
st.write("Data source: transformed_output.parquet (queried with raw DuckDB SQL)")

# ---------------------------------------------------------
# Sidebar filters (the options come from SQL queries too)
# ---------------------------------------------------------
st.sidebar.header("Filters")

device_rows = run_query(f"SELECT DISTINCT device_type FROM '{FILE}' ORDER BY device_type")
store_rows = run_query(f"SELECT DISTINCT store_id FROM '{FILE}' ORDER BY store_id")

all_devices = [r[0] for r in device_rows]
all_stores = [r[0] for r in store_rows]

chosen_devices = st.sidebar.multiselect("Device type", all_devices, default=all_devices)
chosen_stores = st.sidebar.multiselect("Store ID", all_stores, default=all_stores)

if len(chosen_devices) == 0 or len(chosen_stores) == 0:
    st.warning("Please select at least one device type and one store.")
    st.stop()

# This WHERE is reused in every query below
WHERE = "WHERE list_contains(?, device_type) AND list_contains(?, store_id)"
PARAMS = [chosen_devices, chosen_stores]

# ---------------------------------------------------------
# 1) KPI cards
# ---------------------------------------------------------
kpi = run_query(
    f"""
    SELECT
        COUNT(*) AS total_sessions,
        SUM(CASE WHEN session_purchase_made THEN 1 ELSE 0 END) AS total_purchases,
        ROUND(100.0 * SUM(CASE WHEN session_purchase_made THEN 1 ELSE 0 END) / COUNT(*), 2) AS conversion_rate,
        ROUND(AVG(session_duration_minutes), 2) AS avg_duration,
        ROUND(AVG(session_pages_visited), 2) AS avg_pages,
        ROUND(AVG(cleaned_sq_score), 3) AS avg_quality
    FROM '{FILE}'
    {WHERE}
    """,
    PARAMS,
)[0]

c1, c2, c3 = st.columns(3)
c1.metric("Total Sessions", kpi[0])
c2.metric("Purchases", kpi[1])
c3.metric("Conversion Rate", f"{kpi[2]}%")

c4, c5, c6 = st.columns(3)
c4.metric("Avg Duration (minutes)", kpi[3])
c5.metric("Avg Pages Visited", kpi[4])
c6.metric("Avg Quality Score", kpi[5])

st.divider()

# ---------------------------------------------------------
# 2) Sessions per month (line chart)
# ---------------------------------------------------------
st.subheader("Sessions per Month")
monthly = run_query(
    f"""
    SELECT strftime(session_date, '%Y-%m') AS month, COUNT(*) AS sessions
    FROM '{FILE}'
    {WHERE}
    GROUP BY month
    ORDER BY month
    """,
    PARAMS,
)
monthly_data = {
    "month": [r[0] for r in monthly],
    "sessions": [r[1] for r in monthly],
}
st.line_chart(monthly_data, x="month", y="sessions")

# ---------------------------------------------------------
# 3) Device and Store (two columns)
# ---------------------------------------------------------
left, right = st.columns(2)

with left:
    st.subheader("Sessions by Device Type")
    by_device = run_query(
        f"""
        SELECT device_type, COUNT(*) AS sessions
        FROM '{FILE}'
        {WHERE}
        GROUP BY device_type
        ORDER BY sessions DESC
        """,
        PARAMS,
    )
    st.bar_chart(
        {"device_type": [r[0] for r in by_device], "sessions": [r[1] for r in by_device]},
        x="device_type",
        y="sessions",
    )

with right:
    st.subheader("Sessions by Store")
    by_store = run_query(
        f"""
        SELECT CAST(store_id AS VARCHAR) AS store, COUNT(*) AS sessions
        FROM '{FILE}'
        {WHERE}
        GROUP BY store
        ORDER BY store
        """,
        PARAMS,
    )
    st.bar_chart(
        {"store": [r[0] for r in by_store], "sessions": [r[1] for r in by_store]},
        x="store",
        y="sessions",
    )

# ---------------------------------------------------------
# 4) Browser and OS (two columns)
# ---------------------------------------------------------
left2, right2 = st.columns(2)

with left2:
    st.subheader("Sessions by Browser")
    by_browser = run_query(
        f"""
        SELECT browser, COUNT(*) AS sessions
        FROM '{FILE}'
        {WHERE}
        GROUP BY browser
        ORDER BY sessions DESC
        """,
        PARAMS,
    )
    st.bar_chart(
        {"browser": [r[0] for r in by_browser], "sessions": [r[1] for r in by_browser]},
        x="browser",
        y="sessions",
    )

with right2:
    st.subheader("Sessions by Operating System")
    by_os = run_query(
        f"""
        SELECT os, COUNT(*) AS sessions
        FROM '{FILE}'
        {WHERE}
        GROUP BY os
        ORDER BY sessions DESC
        """,
        PARAMS,
    )
    st.bar_chart(
        {"os": [r[0] for r in by_os], "sessions": [r[1] for r in by_os]},
        x="os",
        y="sessions",
    )

# ---------------------------------------------------------
# 5) Conversion rate per device (table)
# ---------------------------------------------------------
st.subheader("Purchase Conversion by Device Type")
conv = run_query(
    f"""
    SELECT
        device_type,
        COUNT(*) AS sessions,
        SUM(CASE WHEN session_purchase_made THEN 1 ELSE 0 END) AS purchases,
        ROUND(100.0 * SUM(CASE WHEN session_purchase_made THEN 1 ELSE 0 END) / COUNT(*), 2) AS conversion_rate_percent
    FROM '{FILE}'
    {WHERE}
    GROUP BY device_type
    ORDER BY conversion_rate_percent DESC
    """,
    PARAMS,
)
st.table(
    {
        "Device Type": [r[0] for r in conv],
        "Sessions": [r[1] for r in conv],
        "Purchases": [r[2] for r in conv],
        "Conversion Rate (%)": [r[3] for r in conv],
    }
)

# ---------------------------------------------------------
# 6) Sample of the data (first 20 rows)
# ---------------------------------------------------------
st.subheader("Sample Data (first 20 rows)")
sample = run_query(
    f"""
    SELECT session_id, session_date, customer_id, store_id, device_type,
           browser, os, session_purchase_made, session_duration_minutes,
           session_pages_visited, cleaned_sq_score
    FROM '{FILE}'
    {WHERE}
    ORDER BY session_date, session_id
    LIMIT 20
    """,
    PARAMS,
)
st.dataframe(
    {
        "session_id": [r[0] for r in sample],
        "session_date": [str(r[1]) for r in sample],
        "customer_id": [r[2] for r in sample],
        "store_id": [r[3] for r in sample],
        "device_type": [r[4] for r in sample],
        "browser": [r[5] for r in sample],
        "os": [r[6] for r in sample],
        "purchase_made": [r[7] for r in sample],
        "duration_minutes": [r[8] for r in sample],
        "pages_visited": [r[9] for r in sample],
        "quality_score": [r[10] for r in sample],
    }
)
