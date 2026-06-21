"""Reference: Supabase Live Schema — extracted 2026-06-21"""
# 6 tables, 21 total rows of sample data

SUPABASE_DDL = """
CREATE TABLE categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO categories (id, name, description, created_at) VALUES
    (1, 'Electronics', 'Perangkat elektronik dan gadget', NOW()),
    (2, 'Clothing', 'Pakaian dan fashion', NOW()),
    (3, 'Books', 'Buku dan majalah', NOW()),
    (4, 'None', 'Kategori tidak teridentifikasi', NOW());

CREATE TABLE customers (
    id SERIAL PRIMARY KEY,
    fullname VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(20),
    address TEXT,
    birth_date DATE,
    balance VARCHAR(50),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

INSERT INTO customers (id, fullname, email, phone, address, birth_date, balance, is_active, created_at, updated_at) VALUES
    (1, 'John Doe', 'john@example.com', '081234567890', 'Jakarta Selatan', NULL, '1500000', TRUE, NOW(), NOW()),
    (2, 'Jane Smith', 'jane@example.com', '081234567891', 'Surabaya', NULL, '250000', TRUE, NOW(), NOW()),
    (3, 'Bob Wilson', NULL, '081234567892', 'Bandung', NULL, 'not_a_number', TRUE, NOW(), NOW()),
    (4, 'Alice Brown', 'john@example.com', NULL, NULL, NULL, '0', NULL, NOW(), NOW());

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255),
    category_id INTEGER,
    price VARCHAR(50),
    stock INTEGER NOT NULL DEFAULT 0,
    weight DOUBLE PRECISION,
    is_active VARCHAR(10),
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

INSERT INTO products (id, name, category_id, price, stock, weight, is_active, created_at, updated_at) VALUES
    (1, 'Laptop Asus VivoBook', 1, '15000000', 10, NULL, 'true', NOW(), NOW()),
    (2, 'T-Shirt Cotton', 2, '150000', 100, NULL, 'yes', NOW(), NOW()),
    (3, 'Python Programming', 3, 'free', 50, NULL, 'true', NOW(), NOW()),
    (4, NULL, 99, '50000', -5, NULL, 'false', NOW(), NOW());

CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    customerid INTEGER,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    total_amount VARCHAR(100),
    notes TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP
);

INSERT INTO orders (id, customerid, status, total_amount, notes, created_at, updated_at) VALUES
    (1, 1, 'pending', '15000000', NULL, NOW(), NOW()),
    (2, 2, 'shipped', '300000', NULL, NOW(), NOW()),
    (3, 999, 'invalid_status', 'not_a_number', NULL, NOW(), NULL);

CREATE TABLE order_items (
    order_id INTEGER,
    product_id INTEGER,
    quantity INTEGER,
    unit_price VARCHAR(50),
    discount DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_order_id_dup ON order_items (order_id);

INSERT INTO order_items (order_id, product_id, quantity, unit_price, discount) VALUES
    (1, 1, 1, '15000000', 0.0),
    (1, 2, 2, '150000', 0.0),
    (2, 999, 1, '50000', 0.0),
    (999, 1, 0, '15000000', 0.0);

CREATE TABLE payments (
    id SERIAL PRIMARY KEY,
    orderid INTEGER,
    amount VARCHAR(50),
    payment_method VARCHAR(50),
    status VARCHAR(50),
    payment_date TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

INSERT INTO payments (id, orderid, amount, payment_method, status, payment_date, created_at) VALUES
    (1, 1, '15000000', 'bank_transfer', 'completed', '2026-05-30', NOW()),
    (2, 999, '-50000', 'cash', 'unknown_status', NOW(), NOW()),
    (3, 2, '300000', NULL, 'pending', '2026-06-02', NOW());
"""
