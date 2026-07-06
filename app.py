# app.py

import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px
import time
import random
from datetime import datetime, timezone, timedelta
from faker import Faker

st.set_page_config(page_title="Amazon Sales & Customer Insights", layout="wide")
st.title("Amazon Sales & Customer Insights — Live")

DB_PATH = "amazon_sales.db"
fake = Faker()

def init_and_seed():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS customers (
        customer_id TEXT PRIMARY KEY, name TEXT, city TEXT, state TEXT, signup_date TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS products (
        product_id TEXT PRIMARY KEY, name TEXT, category TEXT, price REAL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id TEXT, product_id TEXT,
        quantity INTEGER, order_total REAL, order_date TEXT, status TEXT)""")
    conn.commit()

    if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        products = [
            ("P001", "Wireless Earbuds", "Electronics", 29.99),
            ("P002", "Stainless Steel Water Bottle", "Home & Kitchen", 14.99),
            ("P003", "Bestselling Novel", "Books", 12.49),
            ("P004", "Men's Running Shoes", "Clothing", 45.00),
            ("P005", "Face Moisturizer", "Beauty", 18.75),
            ("P006", "Yoga Mat", "Sports", 22.99),
            ("P007", "Building Blocks Set", "Toys", 33.50),
            ("P008", "Organic Coffee Beans", "Grocery", 11.25),
            ("P009", "Bluetooth Speaker", "Electronics", 39.99),
            ("P010", "Air Fryer", "Home & Kitchen", 79.99),
        ]
        conn.executemany("INSERT INTO products VALUES (?,?,?,?)", products)
        for _ in range(200):
            conn.execute("INSERT INTO customers VALUES (?,?,?,?,?)", (
                fake.uuid4()[:8], fake.name(), fake.city(), fake.state_abbr(),
                str(fake.date_between(start_date="-2y"))
            ))
        conn.commit()

    if conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
        customers = [r[0] for r in conn.execute("SELECT customer_id FROM customers").fetchall()]
        products = conn.execute("SELECT product_id, price FROM products").fetchall()
        for _ in range(600):
            product_id, price = random.choice(products)
            qty = random.randint(1, 3)
            days_ago = random.randint(0, 90)
            fake_date = datetime.now(timezone.utc) - timedelta(days=days_ago)
            status = random.choices(["Delivered", "Shipped", "Pending", "Cancelled"], weights=[60, 20, 15, 5])[0]
            conn.execute(
                "INSERT INTO orders (customer_id, product_id, quantity, order_total, order_date, status) VALUES (?,?,?,?,?,?)",
                (random.choice(customers), product_id, qty, round(price * qty, 2), fake_date.isoformat(), status)
            )
        conn.commit()

    return conn

def generate_one_order(conn):
    customers = [r[0] for r in conn.execute("SELECT customer_id FROM customers").fetchall()]
    products = conn.execute("SELECT product_id, price FROM products").fetchall()
    product_id, price = random.choice(products)
    qty = random.randint(1, 3)
    total = round(price * qty, 2)
    status = random.choices(["Delivered", "Shipped", "Pending", "Cancelled"], weights=[60, 20, 15, 5])[0]
    conn.execute(
        "INSERT INTO orders (customer_id, product_id, quantity, order_total, order_date, status) VALUES (?,?,?,?,?,?)",
        (random.choice(customers), product_id, qty, total, datetime.now(timezone.utc).isoformat(), status)
    )
    conn.commit()

def compute_clv(orders):
    stats = orders.groupby("customer_id").agg(
        total_spent=("order_total", "sum"), num_orders=("order_id", "count"),
        first_order=("order_date", "min"), last_order=("order_date", "max"),
    ).reset_index()
    stats["active_months"] = ((stats["last_order"] - stats["first_order"]).dt.days / 30).clip(lower=1)
    stats["avg_order_value"] = stats["total_spent"] / stats["num_orders"]
    stats["purchase_frequency"] = stats["num_orders"] / stats["active_months"]
    stats["clv"] = stats["avg_order_value"] * stats["purchase_frequency"] * 12
    return stats

def compute_cohorts(customers, orders):
    customers = customers.copy()
    customers["signup_cohort"] = customers["signup_date"].dt.to_period("M").astype(str)
    active_ids = set(orders["customer_id"].unique())
    customers["has_ordered"] = customers["customer_id"].isin(active_ids)
    summary = customers.groupby("signup_cohort").agg(
        cohort_size=("customer_id", "count"), active_customers=("has_ordered", "sum"),
    ).reset_index()
    summary["activation_rate_pct"] = (100 * summary["active_customers"] / summary["cohort_size"]).round(1)
    return summary.sort_values("signup_cohort")

def generate_insight(orders, rfm, clv_stats, by_category):
    if orders.empty or by_category.empty:
        return "No orders in the selected range yet."
    top_cat = by_category.sort_values("revenue", ascending=False).iloc[0]
    at_risk_pct = (rfm["segment"] == "At risk").mean() * 100
    at_risk_value = rfm[rfm["segment"] == "At risk"]["monetary"].sum()
    return (
        f"**{top_cat['category']}** is the leading category, driving "
        f"${top_cat['revenue']:,.0f} in revenue. **{at_risk_pct:.0f}%** of customers "
        f"are at-risk, representing **${at_risk_value:,.0f}** in historical spend. "
        f"Average projected customer lifetime value is **${clv_stats['clv'].mean():.0f}**."
    )

def check_anomalies(orders):
    alerts = []
    if orders.empty:
        return alerts
    now = orders["order_date"].max()
    overall_rate = (orders["status"] == "Cancelled").mean()
    recent = orders[orders["order_date"] >= now - timedelta(hours=1)]
    if len(recent) >= 5:
        recent_rate = (recent["status"] == "Cancelled").mean()
        if recent_rate > overall_rate * 1.5 and recent_rate > 0.10:
            alerts.append(f"Cancellation rate last hour: {recent_rate:.0%} vs {overall_rate:.0%} overall")
    last_10 = orders[orders["order_date"] >= now - timedelta(minutes=10)]
    prior_10 = orders[(orders["order_date"] >= now - timedelta(minutes=20)) &
                       (orders["order_date"] < now - timedelta(minutes=10))]
    if len(prior_10) >= 3 and len(last_10) < len(prior_10) * 0.4:
        alerts.append(f"Order volume dropped: {len(last_10)} in last 10 min vs {len(prior_10)} before")
    return alerts

# ---------- Sidebar (runs once per script execution, before the main logic) ----------
with st.sidebar:
    st.header("Filters")
    date_range_days = st.slider("Orders from last N days", 1, 90, 90)
    category_options = ["All", "Electronics", "Home & Kitchen", "Books", "Clothing",
                         "Beauty", "Sports", "Toys", "Grocery"]
    selected_category = st.selectbox("Category", category_options)

placeholder = st.empty()
loop_count = 0

while True:
    loop_count += 1
    conn = init_and_seed()
    generate_one_order(conn)

    orders = pd.read_sql("SELECT * FROM orders", conn)
    orders["order_date"] = pd.to_datetime(orders["order_date"], format="mixed", utc=True)
    orders_all = orders.copy()

    cutoff = orders["order_date"].max() - timedelta(days=date_range_days) if not orders.empty else None
    if cutoff is not None:
        orders = orders[orders["order_date"] >= cutoff]

    if selected_category != "All":
        cat_products = pd.read_sql(
            "SELECT product_id FROM products WHERE category = ?", conn, params=(selected_category,)
        )["product_id"].tolist()
        orders = orders[orders["product_id"].isin(cat_products)]

    customers = pd.read_sql("SELECT * FROM customers", conn)
    customers["signup_date"] = pd.to_datetime(customers["signup_date"], utc=True)

    top_products = pd.read_sql("""
        SELECT p.name, SUM(o.order_total) as revenue FROM orders o
        JOIN products p ON o.product_id = p.product_id
        GROUP BY p.name ORDER BY revenue DESC LIMIT 5""", conn)
    by_category = pd.read_sql("""
        SELECT p.category, SUM(o.order_total) as revenue FROM orders o
        JOIN products p ON o.product_id = p.product_id GROUP BY p.category""", conn)

    conn.close()

    total_orders = len(orders)
    total_revenue = orders["order_total"].sum()
    avg_order_value = orders["order_total"].mean() if total_orders > 0 else 0

    rfm = orders.groupby("customer_id").agg(
        recency=("order_date", lambda x: (orders["order_date"].max() - x.max()).days),
        frequency=("order_id", "count"), monetary=("order_total", "sum")
    ).reset_index()
    rfm["r_score"] = pd.qcut(rfm["recency"].rank(method="first"), 4, labels=[4, 3, 2, 1])
    rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 4, labels=[1, 2, 3, 4])
    rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), 4, labels=[1, 2, 3, 4])

    def segment(row):
        if row["r_score"] >= 3 and row["f_score"] >= 3: return "Loyal / High-value"
        if row["r_score"] <= 2 and row["f_score"] <= 2: return "At risk"
        if row["r_score"] >= 3 and row["f_score"] <= 2: return "New / Recent"
        return "Needs attention"
    rfm["segment"] = rfm.apply(segment, axis=1)

    clv_stats = compute_clv(orders)
    cohort_summary = compute_cohorts(customers, orders)
    alerts = check_anomalies(orders)

    with placeholder.container():
        if alerts:
            for a in alerts:
                st.warning(f"⚠️ {a}")

        st.info(generate_insight(orders, rfm, clv_stats, by_category))

        col1, col2, col3 = st.columns(3)
        col1.metric("Total orders", total_orders)

        prior_cutoff = cutoff - timedelta(days=date_range_days) if cutoff is not None else None
        prior_period = orders_all[
            (orders_all["order_date"] >= prior_cutoff) & (orders_all["order_date"] < cutoff)
        ] if prior_cutoff is not None else pd.DataFrame()
        prior_revenue = prior_period["order_total"].sum() if not prior_period.empty else 0
        revenue_delta = f"{((total_revenue - prior_revenue) / prior_revenue * 100):+.1f}%" if prior_revenue > 0 else None
        col2.metric("Total revenue", f"${total_revenue:,.2f}", delta=revenue_delta)

        col3.metric("Avg order value", f"${avg_order_value:.2f}")

        tab1, tab2, tab3, tab4 = st.tabs(
            ["Overview", "Customer Segments (RFM)", "Lifetime Value", "Cohorts"])

        with tab1:
            c1, c2 = st.columns(2)
            with c1:
                fig1 = px.bar(top_products, x="name", y="revenue", title="Top 5 products by revenue")
                st.plotly_chart(fig1, width="stretch", key=f"top_products_{loop_count}")
            with c2:
                fig2 = px.pie(by_category, names="category", values="revenue", title="Revenue by category")
                st.plotly_chart(fig2, width="stretch", key=f"by_category_{loop_count}")
            if total_orders > 0:
                by_min = orders.set_index("order_date").resample("1min").size().reset_index(name="orders")
                fig3 = px.line(by_min, x="order_date", y="orders", title="Order volume over time (live)")
                st.plotly_chart(fig3, width="stretch", key=f"volume_{loop_count}")

        with tab2:
            sc1, sc2 = st.columns([1, 2])
            with sc1:
                counts = rfm["segment"].value_counts().reset_index()
                counts.columns = ["segment", "count"]
                fig4 = px.pie(counts, names="segment", values="count", title="Customers by segment")
                st.plotly_chart(fig4, width="stretch", key=f"segments_{loop_count}")
            with sc2:
                st.write("Top 10 highest-value at-risk customers")
                at_risk = rfm[rfm["segment"] == "At risk"].sort_values("monetary", ascending=False).head(10)
                st.dataframe(at_risk[["customer_id", "recency", "frequency", "monetary"]], width="stretch")

        with tab3:
            st.write(f"Average projected CLV across all customers: **${clv_stats['clv'].mean():.2f}**")
            top_clv = clv_stats.sort_values("clv", ascending=False).head(10)
            st.dataframe(top_clv[["customer_id", "total_spent", "num_orders", "clv"]], width="stretch")
            st.caption("CLV = avg order value × purchase frequency × assumed 12-month lifespan")

        with tab4:
            st.dataframe(cohort_summary, width="stretch")
            fig5 = px.bar(cohort_summary, x="signup_cohort", y="activation_rate_pct",
                         title="Activation rate by signup cohort")
            st.plotly_chart(fig5, width="stretch", key=f"cohort_{loop_count}")

    time.sleep(10)
    st.rerun()
    break