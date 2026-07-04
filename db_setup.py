import sqlite3
def init_db():
    conn = sqlite3.connect("amazon_sales.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS customers (
        customer_id TEXT PRIMARY KEY,
        name TEXT,
        city TEXT,
        state TEXT,
        signup_date TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id TEXT,
        product_id TEXT,
        quantity INTEGER,
        order_total REAL,
        order_date TEXT,
        status TEXT
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS products (
        product_id TEXT PRIMARY KEY,
        name TEXT,
        category TEXT,
        price REAL
    )""")
    conn.commit()
    return conn
if __name__ == "__main__":
    init_db()
    print("Database ready.")
