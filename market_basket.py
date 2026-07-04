# market_basket.py

import sqlite3
import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder

conn = sqlite3.connect("amazon_sales.db")

orders = pd.read_sql("""
    SELECT o.customer_id, o.order_date, p.name as product_name
    FROM orders o JOIN products p ON o.product_id = p.product_id
""", conn)
conn.close()

orders["order_date"] = pd.to_datetime(orders["order_date"], format="mixed", utc=True)
orders["order_day"] = orders["order_date"].dt.date
# We only need the DATE part (not the exact time) to group same-day
# purchases together as one "basket" — dropping the time-of-day is
# what lets two purchases at 10am and 3pm on the same day count as
# one shopping trip.

# --- Step 1: build baskets (one customer + one day = one transaction) ---
baskets = (
    orders.groupby(["customer_id", "order_day"])["product_name"]
    .apply(list)
    .tolist()
)
# groupby(["customer_id", "order_day"]) creates one group per
# customer-per-day. ["product_name"].apply(list) turns each group's
# rows into a plain Python list of product names bought in that
# basket. .tolist() converts the whole thing into a list of lists —
# exactly the input shape mlxtend expects: a list of transactions,
# each transaction a list of items.

baskets = [b for b in baskets if len(b) > 1]
# Baskets with only ONE item can't reveal a "bought together"
# pattern by definition — we only keep baskets with 2+ products.

if len(baskets) < 5:
    print(f"Only {len(baskets)} multi-item baskets found — let "
          f"order_stream.py run longer to generate more same-day, "
          f"same-customer purchases before this analysis is meaningful.")
else:
    # --- Step 2: one-hot encode the baskets ---
    te = TransactionEncoder()
    te_array = te.fit(baskets).transform(baskets)
    basket_df = pd.DataFrame(te_array, columns=te.columns_)
    # TransactionEncoder converts your list-of-lists into a wide table:
    # one column per unique product, one row per basket, True/False
    # for whether that product appears in that basket. This is the
    # exact shape the apriori algorithm requires as input.

    # --- Step 3: find frequent itemsets ---
    frequent_itemsets = apriori(basket_df, min_support=0.01, use_colnames=True)
    # min_support=0.01 means "only keep product combinations that
    # appear in at least 1% of baskets." Set low deliberately, since
    # our dataset is small — in a real company with millions of
    # transactions this threshold would typically be much lower.

    if frequent_itemsets.empty:
        print("No frequent itemsets found — need more overlapping "
              "same-day purchases. Let the order stream run longer.")
    else:
        # --- Step 4: generate rules from those itemsets ---
        rules = association_rules(frequent_itemsets, metric="lift", min_threshold=0.5)
        rules = rules.sort_values("lift", ascending=False)

        print("Top product association rules (by lift):")
        print(rules[["antecedents", "consequents", "support", "confidence", "lift"]].head(10))