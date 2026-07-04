import sqlite3
from faker import Faker
fake = Faker()
conn = sqlite3.connect("amazon_sales.db")
c = conn.cursor()
PRODUCTS = [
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

c.executemany("INSERT OR IGNORE INTO products VALUES (?,?,?,?)", PRODUCTS)
for _ in range(200):
    customer_id = fake.uuid4()[:8]
    c.execute(
        "INSERT OR IGNORE INTO customers VALUES (?,?,?,?,?)",
        (
            customer_id,
            fake.name(),
            fake.city(),
            fake.state_abbr(),
            str(fake.date_between(start_date="-2y")),
            
        ),
    )

conn.commit()
conn.close()
print("Seeded 10 products and 200 customers.")