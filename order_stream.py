# order_stream.py

import sqlite3
import random
import time
from datetime import datetime, timezone

def get_ids(conn, table, col):
    rows = conn.execute(f"SELECT {col} FROM {table}").fetchall()
    return [r[0] for r in rows]

def generate_order(conn, customers, products):
    product_id, price = random.choice(products)
    quantity = random.randint(1, 3)
    total = round(price * quantity, 2)
    status = random.choices(
        ["Delivered", "Shipped", "Pending", "Cancelled"],
        weights=[60, 20, 15, 5]
    )[0]
    order_date = datetime.now(timezone.utc).isoformat()

    conn.execute(
        """INSERT INTO orders
           (customer_id, product_id, quantity, order_total, order_date, status)
           VALUES (?,?,?,?,?,?)""",
        (random.choice(customers), product_id, quantity, total, order_date, status)
    )
    conn.commit()

    timestamp = datetime.now(timezone.utc).strftime('%H:%M:%S')
    print(f"[{timestamp}] New order: {product_id} x{quantity} = ${total} ({status})")

if __name__ == "__main__":
    conn = sqlite3.connect("amazon_sales.db")
    customers = get_ids(conn, "customers", "customer_id")
    products = conn.execute("SELECT product_id, price FROM products").fetchall()

    print("Order stream started. Press Ctrl+C to stop.")
    while True:
        generate_order(conn, customers, products)
        time.sleep(random.randint(3, 8))