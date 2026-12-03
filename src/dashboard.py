import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


st.set_page_config(page_title="Real-Time Sales ETL Dashboard", layout="wide")

DB_PATH = Path(__file__).resolve().parents[1] / "database" / "sales.db"

st.title("Real-Time Sales ETL Dashboard")
st.caption("Simulated near-real-time sales pipeline using synthetic transaction data.")

st.sidebar.header("Dashboard controls")
trend_group = st.sidebar.selectbox("Revenue trend", ["Date", "Hour"], index=0)
st.sidebar.caption("Dashboard data auto-refreshes every 10 seconds.")


@st.fragment(run_every=10)
def render_dashboard(trend_group):
    if not DB_PATH.exists():
        st.warning(
            "Sales database not found. Run the simulator and pipeline first, for example:\n\n"
            "python -m src.simulator --count 5 --min-interval 0 --max-interval 0\n"
            "python -m src.pipeline --once"
        )
        return

    try:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        try:
            kpis = pd.read_sql_query(
                """
                SELECT
                    COALESCE(SUM(line_total), 0) AS total_revenue,
                    COUNT(*) AS transactions,
                    COALESCE(SUM(quantity), 0) AS units_sold
                FROM sales_transactions
                """,
                conn,
            ).iloc[0]

            if trend_group == "Date":
                trend = pd.read_sql_query(
                    """
                    SELECT transaction_date AS label, SUM(line_total) AS revenue
                    FROM sales_transactions
                    GROUP BY transaction_date
                    ORDER BY transaction_date
                    """,
                    conn,
                )
            else:
                trend = pd.read_sql_query(
                    """
                    SELECT transaction_hour AS label, SUM(line_total) AS revenue
                    FROM sales_transactions
                    GROUP BY transaction_hour
                    ORDER BY transaction_hour
                    """,
                    conn,
                )

            category = pd.read_sql_query(
                """
                SELECT category, SUM(line_total) AS revenue, SUM(quantity) AS units, COUNT(*) AS transactions
                FROM sales_transactions
                GROUP BY category
                ORDER BY revenue DESC
                """,
                conn,
            )

            top_products = pd.read_sql_query(
                """
                SELECT product_name, category, SUM(line_total) AS revenue, SUM(quantity) AS units, COUNT(*) AS transactions
                FROM sales_transactions
                GROUP BY product_name, category
                ORDER BY revenue DESC
                LIMIT 10
                """,
                conn,
            )

            payment = pd.read_sql_query(
                """
                SELECT payment_method, COUNT(*) AS transactions, SUM(line_total) AS revenue
                FROM sales_transactions
                GROUP BY payment_method
                ORDER BY revenue DESC
                """,
                conn,
            )

            latest_transactions = pd.read_sql_query(
                """
                SELECT transaction_timestamp, transaction_id, product_name, quantity,
                       unit_price, line_total, payment_method, store_location
                FROM sales_transactions
                ORDER BY transaction_timestamp DESC, transaction_id DESC
                LIMIT 10
                """,
                conn,
            )

            latest_run = pd.read_sql_query(
                "SELECT * FROM pipeline_runs ORDER BY run_id DESC LIMIT 1", conn
            )
            rejected_total = pd.read_sql_query(
                "SELECT COUNT(*) AS rejected_records FROM rejected_transactions", conn
            ).iloc[0, 0]
        finally:
            conn.close()
    except sqlite3.Error as exc:
        st.error(f"Could not read the sales database: {exc}")
        return

    total_revenue = float(kpis["total_revenue"])
    transactions = int(kpis["transactions"])
    units_sold = float(kpis["units_sold"])
    average_transaction_value = total_revenue / transactions if transactions else 0.0

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total revenue", f"₹{total_revenue:,.2f}")
    col2.metric("Transactions", f"{transactions:,}")
    col3.metric("Units sold", f"{units_sold:,.0f}")
    col4.metric("Avg transaction value", f"₹{average_transaction_value:,.2f}")

    st.subheader("Revenue trend")
    if trend.empty:
        st.info("No sales transactions yet.")
    else:
        if trend_group == "Date":
            fig = px.line(trend, x="label", y="revenue", markers=True, title="Revenue by date")
        else:
            fig = px.bar(trend, x="label", y="revenue", title="Revenue by hour")
        st.plotly_chart(fig, width="stretch")

    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.subheader("Revenue by category")
        if category.empty:
            st.info("No category data yet.")
        else:
            fig = px.bar(category, x="category", y="revenue", color="category", title="Revenue by category")
            st.plotly_chart(fig, width="stretch")

    with chart_col2:
        st.subheader("Payment methods")
        if payment.empty:
            st.info("No payment data yet.")
        else:
            fig = px.bar(payment, x="payment_method", y="revenue", color="payment_method", title="Revenue by payment method")
            st.plotly_chart(fig, width="stretch")

    st.subheader("Top products")
    if top_products.empty:
        st.info("No product data yet.")
    else:
        fig = px.bar(
            top_products,
            x="revenue",
            y="product_name",
            orientation="h",
            color="category",
            title="Top products by revenue",
        )
        st.plotly_chart(fig, width="stretch")

    st.subheader("Latest transactions")
    if latest_transactions.empty:
        st.info("No accepted transactions yet.")
    else:
        st.dataframe(latest_transactions, width="stretch", hide_index=True)

    st.subheader("Pipeline health")
    if latest_run.empty:
        st.info("No pipeline runs recorded yet.")
    else:
        run = latest_run.iloc[0]
        health_cols = st.columns(6)
        health_cols[0].metric("Last status", run["status"])
        health_cols[1].metric("Finished at", run["finished_at"] or "-")
        health_cols[2].metric("Extracted", int(run["extracted_count"]))
        health_cols[3].metric("Inserted", int(run["inserted_count"]))
        health_cols[4].metric("Rejected", int(run["rejected_count"]))
        health_cols[5].metric("Duplicates", int(run["duplicate_count"]))
        st.caption(f"Total rejected/duplicate records stored: {int(rejected_total)}")

    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


render_dashboard(trend_group)
