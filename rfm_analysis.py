import sqlite3
import pandas as pd
from datetime import datetime

conn = sqlite3.connect("amazon_sales.db")

orders = pd.read_sql("SELECT * FROM orders", conn)
orders["order_date"] = pd.to_datetime(orders["order_date"], format="mixed",utc=True)
now = orders["order_date"].max()
rfm = orders.groupby("customer_id").agg(
    recency=("order_date", lambda x: (now - x.max()).days),
    frequency=("order_id", "count"),
    monetary=("order_total", "sum")
).reset_index()
rfm["r_score"] = pd.qcut(rfm["recency"].rank(method="first"), 4, labels=[4, 3, 2, 1])
rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 4, labels=[1, 2, 3, 4])
rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), 4, labels=[1, 2, 3, 4])
def segment(row):
    if row["r_score"] >= 3 and row["f_score"] >= 3:
        return "Loyal / High-value"
    if row["r_score"] <= 2 and row["f_score"] <= 2:
        return "At risk"
    if row["r_score"] >= 3 and row["f_score"] <= 2:
        return "New / Recent"
    return "Needs attention"
rfm["segment"] = rfm.apply(segment, axis=1)
print("Customer count per segment:")
print(rfm["segment"].value_counts())

print("\nTop 10 highest-value customers currently 'At risk':")
at_risk = rfm[rfm["segment"] == "At risk"].sort_values("monetary", ascending=False)
print(at_risk.head(10)[["customer_id", "recency", "frequency", "monetary"]])
conn.close()