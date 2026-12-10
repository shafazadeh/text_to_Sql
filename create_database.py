# create_database.py
import sqlite3
import json
from datetime import datetime, timedelta
import random

def create_sample_database():
    """Create a sample SQLite database with multiple tables"""
    
    # Connect to SQLite database (creates if doesn't exist)
    conn = sqlite3.connect('database/sample.db')
    cursor = conn.cursor()
    
    # Create Users table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username VARCHAR(50) NOT NULL UNIQUE,
        email VARCHAR(100) NOT NULL UNIQUE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        is_active BOOLEAN DEFAULT 1
    )
    ''')
    
    # Create Products table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name VARCHAR(100) NOT NULL,
        description TEXT,
        price DECIMAL(10, 2) NOT NULL,
        stock_quantity INTEGER DEFAULT 0,
        category VARCHAR(50),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Create Orders table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        total_amount DECIMAL(10, 2) NOT NULL,
        order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        status VARCHAR(20) DEFAULT 'pending',
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    ''')
    
    # Create Reviews table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        rating INTEGER CHECK(rating >= 1 AND rating <= 5),
        comment TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    ''')
    
    # Insert sample users
    users = [
        ('john_doe', 'john@example.com'),
        ('jane_smith', 'jane@example.com'),
        ('bob_wilson', 'bob@example.com'),
        ('alice_brown', 'alice@example.com'),
        ('charlie_davis', 'charlie@example.com')
    ]
    
    cursor.executemany('INSERT OR IGNORE INTO users (username, email) VALUES (?, ?)', users)
    
    # Insert sample products
    products = [
        ('Laptop Pro', 'High-performance laptop with 16GB RAM', 1299.99, 50, 'Electronics'),
        ('Wireless Mouse', 'Ergonomic wireless mouse', 29.99, 200, 'Electronics'),
        ('Office Chair', 'Comfortable ergonomic office chair', 299.99, 30, 'Furniture'),
        ('Desk Lamp', 'LED desk lamp with adjustable brightness', 49.99, 100, 'Furniture'),
        ('Notebook Set', 'Set of 5 premium notebooks', 19.99, 150, 'Stationery'),
        ('Mechanical Keyboard', 'RGB mechanical keyboard', 149.99, 75, 'Electronics'),
        ('USB-C Hub', '7-in-1 USB-C hub', 59.99, 120, 'Electronics'),
        ('Monitor Stand', 'Adjustable monitor stand', 79.99, 60, 'Furniture')
    ]
    
    cursor.executemany('''
        INSERT OR IGNORE INTO products (name, description, price, stock_quantity, category) 
        VALUES (?, ?, ?, ?, ?)
    ''', products)
    
    # Insert sample orders
    orders = []
    for _ in range(20):
        user_id = random.randint(1, 5)
        product_id = random.randint(1, 8)
        quantity = random.randint(1, 5)
        
        # Get product price
        cursor.execute('SELECT price FROM products WHERE id = ?', (product_id,))
        price = cursor.fetchone()[0]
        total = price * quantity
        
        status = random.choice(['pending', 'completed', 'shipped', 'delivered'])
        orders.append((user_id, product_id, quantity, total, status))
    
    cursor.executemany('''
        INSERT INTO orders (user_id, product_id, quantity, total_amount, status) 
        VALUES (?, ?, ?, ?, ?)
    ''', orders)
    
    # Insert sample reviews
    reviews = [
        (1, 1, 5, 'Excellent laptop, very fast!'),
        (2, 1, 4, 'Good performance but a bit pricey'),
        (3, 2, 5, 'Perfect mouse for daily use'),
        (4, 3, 4, 'Comfortable but assembly was difficult'),
        (5, 4, 5, 'Great lighting for night work'),
        (1, 6, 5, 'Best keyboard I ever owned'),
        (2, 7, 4, 'Works well with my laptop'),
        (3, 8, 3, 'Decent but could be more stable')
    ]
    
    cursor.executemany('''
        INSERT INTO reviews (user_id, product_id, rating, comment) 
        VALUES (?, ?, ?, ?)
    ''', reviews)
    
    conn.commit()
    conn.close()
    
    print("✅ Sample database created successfully!")
    print(f"📊 Database location: database/sample.db")
    print(f"📋 Tables created: users, products, orders, reviews")

if __name__ == "__main__":
    import os
    os.makedirs('database', exist_ok=True)
    create_sample_database()