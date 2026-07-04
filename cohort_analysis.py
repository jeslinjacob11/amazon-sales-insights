# cohort_analysis.py

import sqlite3
import pandas as pd

conn = sqlite3.connect("amazon_sales.db")

customers = pd.read_sql("SELECT * FROM customers", conn)
customers["signup_date"] = pd.to_datetime(customers["signup_date"], utc=True)

orders = pd.read_sql("SELECT * FROM orders", conn)
orders["order_date"] = pd.to_datetime(orders["order_date"], format="mixed", utc=True)
conn.close()

# --- Step 1: assign each customer to a signup cohort (by month) ---
customers["signup_cohort"] = customers["signup_date"].dt.to_period("M").astype(str)
# .dt.to_period("M") collapses a full date like 2025-03-17 down to
# just "2025-03" — this is the standard way to bucket individual
# dates into monthly cohorts. .astype(str) turns it into a plain
# string so it's easy to group and print.

# --- Step 2: has this customer placed any order at all? ---
active_customers = set(orders["customer_id"].unique())
customers["has_ordered"] = customers["customer_id"].isin(active_customers)
# .isin() checks each customer_id against the set of customers who
# appear anywhere in the orders table — a fast way to tag "has this
# person ever bought anything" without a manual loop.

# --- Step 3: cohort-level activation rate ---
cohort_summary = customers.groupby("signup_cohort").agg(
    cohort_size=("customer_id", "count"),
    active_customers=("has_ordered", "sum"),
    # summing a boolean column counts the number of True values —
    # a common, useful pandas trick worth remembering.
).reset_index()

cohort_summary["activation_rate_pct"] = (
    100 * cohort_summary["active_customers"] / cohort_summary["cohort_size"]
).round(1)

print("Cohort activation summary (by signup month):")
print(cohort_summary.sort_values("signup_cohort"))

# --- Step 4: does signup recency correlate with activity? ---
customers["days_since_signup"] = (
    pd.Timestamp.now(tz="UTC") - customers["signup_date"]
).dt.days

active_only = customers[customers["has_ordered"]]
print(f"\nAverage days since signup, active customers: "
      f"{active_only['days_since_signup'].mean():.0f} days")
print(f"Average days since signup, inactive customers: "
      f"{customers[~customers['has_ordered']]['days_since_signup'].mean():.0f} days")
# This comparison answers a genuinely interesting question: are the
# customers ordering in our live window skewed toward newer or older
# signups? If active customers have LOWER average days-since-signup,
# that would suggest newer customers are more engaged — a real,
# defensible insight even from this simplified setup.