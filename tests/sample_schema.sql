-- Schema dengan masalah yang disengaja untuk demo AuditBot
-- Deploy ini ke test DB sebelum demo

CREATE TABLE users (
    userId INT,                        -- ❌ camelCase, tidak ada PK
    email VARCHAR(255),                -- ❌ tidak ada NOT NULL, tidak ada UNIQUE
    password VARCHAR(50),             -- ❌ terlalu pendek, security gap
    Phone VARCHAR(20),                -- ❌ naming tidak konsisten
    created TIMESTAMP                  -- ❌ naming tidak deskriptif
);

CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    user_id INT,                       -- ❌ FK tanpa index & tanpa constraint
    status VARCHAR(20),
    total_amount DECIMAL(10,2),
    order_date TIMESTAMP DEFAULT NOW()
);

CREATE TABLE order_items (
                                       -- ❌ TIDAK ADA PRIMARY KEY
    order_id INT,                      -- ❌ FK tanpa constraint
    productId INT,                     -- ❌ camelCase di schema snake_case
    quantity INT,
    unit_price DECIMAL(10,2)
);

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category_id INT,                   -- ❌ FK tanpa constraint, tanpa index
    price DECIMAL(10,2),
    stock INT
);

CREATE TABLE categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50),                  -- ❌ nullable, seharusnya NOT NULL
    parent_id INT                      -- ❌ self-ref FK tanpa constraint
);
