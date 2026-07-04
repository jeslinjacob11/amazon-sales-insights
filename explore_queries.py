# explore_queries.py

import sqlite3
import pandas as pd
# pandas turns SQL query results into a table you can print, filter,
# and chart in Python — think of it as Excel inside your code.

conn = sqlite3.connect("amazon_sales.db")

# --- Query 1: How many orders exist right now? ---
total_orders = pd.read_sql("SELECT COUNT(*) as total FROM orders", conn)
print("Total orders so far:")
print(total_orders)
# COUNT(*) counts rows. This is the simplest possible SQL aggregation
# — a good sanity check that your live stream is actually landing
# data in the table you expect.

# --- Query 2: Total revenue and average order value ---
summary = pd.read_sql("""
    SELECT
        SUM(order_total) as total_revenue,
        AVG(order_total) as avg_order_value,
        COUNT(*) as num_orders
    FROM orders
""", conn)
print("\nRevenue summary:")
print(summary)
# SUM adds up every order_total. AVG divides that sum by the row
# count automatically — you don't calculate it yourself. These are
# "aggregate functions": they collapse many rows into one number.

# --- Query 3: Which products are selling best? (this needs a JOIN) ---
top_products = pd.read_sql("""
    SELECT p.name, p.category, SUM(o.quantity) as units_sold,
           SUM(o.order_total) as revenue
    FROM orders o
    JOIN products p ON o.product_id = p.product_id
    GROUP BY p.name
    ORDER BY revenue DESC
""", conn)
print("\nTop products by revenue:")
print(top_products)