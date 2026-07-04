# clv_analysis.py

import sqlite3
import pandas as pd

conn = sqlite3.connect("amazon_sales.db")

orders = pd.read_sql("SELECT * FROM orders", conn)
orders["order_date"] = pd.to_datetime(orders["order_date"], format="mixed", utc=True)

customers = pd.read_sql("SELECT * FROM customers", conn)
customers["signup_date"] = pd.to_datetime(customers["signup_date"], utc=True)
conn.close()

# --- Step 1: per-customer purchase stats ---
customer_stats = orders.groupby("customer_id").agg(
    total_spent=("order_total", "sum"),
    num_orders=("order_id", "count"),
    first_order=("order_date", "min"),
    last_order=("order_date", "max"),
).reset_index()
# first_order and last_order let us calculate how long this customer
# has actually been active — necessary to turn "3 orders" into
# "3 orders per month," which is the actual unit CLV needs.

# --- Step 2: customer lifespan in months (avoid divide-by-zero) ---
customer_stats["active_months"] = (
    (customer_stats["last_order"] - customer_stats["first_order"]).dt.days / 30
).clip(lower=1)
# .clip(lower=1) forces a MINIMUM of 1 month even for brand-new
# customers with only one order today. Without this, a customer with
# first_order == last_order would divide by zero months, crashing the
# calculation — a classic edge case worth knowing to guard against.

# --- Step 3: the CLV formula itself ---
customer_stats["avg_order_value"] = customer_stats["total_spent"] / customer_stats["num_orders"]
customer_stats["purchase_frequency"] = customer_stats["num_orders"] / customer_stats["active_months"]

ASSUMED_LIFESPAN_MONTHS = 12
# This is the one assumption in the whole model, and it's the thing
# you should be ready to explain: "I assumed a 12-month customer
# lifespan, which is a common retail benchmark — in a real company
# this number would come from historical churn data instead of being
# assumed." Naming your assumption out loud is what makes this
# credible instead of a black box.

customer_stats["clv"] = (
    customer_stats["avg_order_value"]
    * customer_stats["purchase_frequency"]
    * ASSUMED_LIFESPAN_MONTHS
)

# --- Step 4: report ---
top_clv = customer_stats.sort_values("clv", ascending=False).head(10)
print("Top 10 customers by predicted lifetime value:")
print(top_clv[["customer_id", "total_spent", "num_orders", "clv"]])

print(f"\nAverage CLV across all customers: ${customer_stats['clv'].mean():.2f}")