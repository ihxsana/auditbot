-- ================================================================
-- FILE   : db_broken.sql
-- DOMAIN : E-Commerce System (Toko Online)
-- STATUS : ❌ MENGANDUNG KESALAHAN (untuk pengujian auto-healing)
--
-- ============================================================
-- DAFTAR LENGKAP KESALAHAN (50 Issues)
-- ============================================================
--
-- ── TIPE DATA SALAH (6 issues) ──────────────────────────────
--  [ERR-01] customers.balance         → VARCHAR  (seharusnya NUMERIC)
--  [ERR-02] products.price            → VARCHAR  (seharusnya NUMERIC)
--  [ERR-03] products.is_active        → VARCHAR  (seharusnya BOOLEAN)
--  [ERR-04] orders.total_amount       → VARCHAR  (seharusnya NUMERIC)
--  [ERR-05] order_items.unit_price    → VARCHAR  (seharusnya NUMERIC)
--  [ERR-06] payments.amount           → VARCHAR  (seharusnya NUMERIC)
--
-- ── MISSING NOT NULL CONSTRAINTS (6 issues) ─────────────────
--  [ERR-07] categories.name           → tidak ada NOT NULL
--  [ERR-08] customers.email           → tidak ada NOT NULL
--  [ERR-09] products.name             → tidak ada NOT NULL
--  [ERR-10] order_items.quantity      → tidak ada NOT NULL
--  [ERR-11] payments.payment_method   → tidak ada NOT NULL
--  [ERR-12] payments.status           → tidak ada NOT NULL
--
-- ── MISSING UNIQUE CONSTRAINTS (2 issues) ───────────────────
--  [ERR-13] customers.email           → tidak ada UNIQUE
--  [ERR-14] order_items(order_id, product_id) → tidak ada UNIQUE
--
-- ── MISSING CHECK CONSTRAINTS (5 issues) ────────────────────
--  [ERR-15] orders.status             → tidak ada CHECK valid values
--  [ERR-16] order_items.quantity      → tidak ada CHECK (> 0)
--  [ERR-17] payments.amount           → tidak ada CHECK (> 0)
--  [ERR-18] payments.status           → tidak ada CHECK valid values
--  [ERR-19] products.stock            → tidak ada CHECK (>= 0)
--
-- ── MISSING DEFAULT VALUES (3 issues) ───────────────────────
--  [ERR-20] categories.created_at     → tidak ada DEFAULT NOW()
--  [ERR-21] orders.updated_at         → tidak ada DEFAULT NOW()
--  [ERR-22] customers.is_active       → tidak ada DEFAULT TRUE
--
-- ── NAMING INCONSISTENCY / camelCase (3 issues) ─────────────
--  [ERR-23] customers.fullName        → seharusnya full_name
--  [ERR-24] orders.customerId         → seharusnya customer_id
--  [ERR-25] payments.orderId          → seharusnya order_id
--
-- ── MISSING PRIMARY KEY (1 issue) ───────────────────────────
--  [ERR-26] order_items               → tidak ada PRIMARY KEY
--
-- ── MISSING FOREIGN KEY CONSTRAINTS (5 issues) ──────────────
--  [ERR-27] products.category_id      → tidak ada FK → categories
--  [ERR-28] orders.customerId         → tidak ada FK → customers
--  [ERR-29] order_items.order_id      → tidak ada FK → orders
--  [ERR-30] order_items.product_id    → tidak ada FK → products
--  [ERR-31] payments.orderId          → tidak ada FK → orders
--
-- ── MISSING INDEXES (4 issues) ──────────────────────────────
--  [ERR-32] customers.email           → tidak ada INDEX
--  [ERR-33] products.category_id      → tidak ada INDEX
--  [ERR-34] orders.customerId         → tidak ada INDEX
--  [ERR-35] payments.orderId          → tidak ada INDEX
--
-- ── DUPLICATE INDEXES (1 issue) ─────────────────────────────
--  [ERR-36] order_items.order_id      → INDEX duplikat (2x)
--
-- ── DATA INTEGRITY ERRORS (14 issues) ───────────────────────
--  [ERR-37] categories row 4          → name = NULL
--  [ERR-38] customers row 3 (Bob)     → email = NULL
--  [ERR-39] customers row 4 (Alice)   → email duplikat
--  [ERR-40] customers row 3 (Bob)     → balance = 'not_a_number'
--  [ERR-41] products row 3            → price = 'free' (tidak valid)
--  [ERR-42] products row 4            → name = NULL
--  [ERR-43] products row 4            → category_id = 99 (tidak ada)
--  [ERR-44] products row 4            → stock = -5 (negatif)
--  [ERR-45] orders row 3              → customerId = 999 (tidak ada)
--  [ERR-46] orders row 3              → status = 'invalid_status'
--  [ERR-47] orders row 3              → total_amount = 'not_a_number'
--  [ERR-48] order_items row 3         → order_id = 999 (orphaned)
--  [ERR-49] order_items row 3         → quantity = 0 (tidak valid)
--  [ERR-50] payments row 2            → amount = '-50000' (negatif)
-- ================================================================

-- Drop tables jika sudah ada (urutan reverse dependency)
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS categories;

-- ================================================================
-- TABLE: categories
-- ERRORS: [ERR-07] name tanpa NOT NULL, [ERR-20] created_at tanpa DEFAULT
-- ================================================================
CREATE TABLE categories (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100),                          -- [ERR-07] MISSING NOT NULL
    description TEXT,
    created_at  TIMESTAMP                              -- [ERR-20] MISSING DEFAULT NOW()
);

-- ================================================================
-- TABLE: customers
-- ERRORS: [ERR-01] balance tipe VARCHAR, [ERR-08] email tanpa NOT NULL,
--         [ERR-13] email tanpa UNIQUE, [ERR-22] is_active tanpa DEFAULT,
--         [ERR-23] fullName (camelCase), [ERR-32] tidak ada INDEX email
-- ================================================================
CREATE TABLE customers (
    id          SERIAL PRIMARY KEY,
    fullName    VARCHAR(255)    NOT NULL,              -- [ERR-23] NAMING: seharusnya full_name
    email       VARCHAR(255),                          -- [ERR-08] MISSING NOT NULL
                                                       -- [ERR-13] MISSING UNIQUE
    phone       VARCHAR(20),
    address     TEXT,
    birth_date  DATE,
    balance     VARCHAR(50),                           -- [ERR-01] WRONG TYPE: seharusnya NUMERIC(15,2)
    is_active   BOOLEAN,                               -- [ERR-22] MISSING DEFAULT TRUE
    created_at  TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMP       NOT NULL DEFAULT NOW()
    -- [ERR-32] MISSING: INDEX pada email
);

-- ================================================================
-- TABLE: products
-- ERRORS: [ERR-02] price tipe VARCHAR, [ERR-03] is_active tipe VARCHAR,
--         [ERR-09] name tanpa NOT NULL, [ERR-19] stock tanpa CHECK,
--         [ERR-27] category_id tanpa FK, [ERR-33] tidak ada INDEX category_id
-- ================================================================
CREATE TABLE products (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(255),                          -- [ERR-09] MISSING NOT NULL
    category_id INT,                                   -- [ERR-27] MISSING FK → categories
                                                       -- [ERR-33] MISSING INDEX
    price       VARCHAR(50),                           -- [ERR-02] WRONG TYPE: seharusnya NUMERIC(15,2)
    stock       INT             NOT NULL DEFAULT 0,    -- [ERR-19] MISSING CHECK (>= 0)
    weight      FLOAT,
    is_active   VARCHAR(10),                           -- [ERR-03] WRONG TYPE: seharusnya BOOLEAN
    created_at  TIMESTAMP       NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMP       NOT NULL DEFAULT NOW()
);

-- ================================================================
-- TABLE: orders
-- ERRORS: [ERR-04] total_amount tipe VARCHAR, [ERR-15] status tanpa CHECK,
--         [ERR-21] updated_at tanpa DEFAULT, [ERR-24] customerId (camelCase),
--         [ERR-28] customerId tanpa FK, [ERR-34] tidak ada INDEX customerId
-- ================================================================
CREATE TABLE orders (
    id           SERIAL PRIMARY KEY,
    customerId   INT,                                  -- [ERR-24] NAMING: seharusnya customer_id
                                                       -- [ERR-28] MISSING FK → customers
                                                       -- [ERR-34] MISSING INDEX
    status       VARCHAR(50)    NOT NULL DEFAULT 'pending',
                                                       -- [ERR-15] MISSING CHECK valid statuses
    total_amount VARCHAR(100),                         -- [ERR-04] WRONG TYPE: seharusnya NUMERIC(15,2)
    notes        TEXT,
    created_at   TIMESTAMP      NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMP                             -- [ERR-21] MISSING DEFAULT NOW()
);

-- ================================================================
-- TABLE: order_items
-- ERRORS: [ERR-05] unit_price tipe VARCHAR, [ERR-10] quantity tanpa NOT NULL,
--         [ERR-14] tidak ada UNIQUE(order_id, product_id),
--         [ERR-16] quantity tanpa CHECK (> 0), [ERR-26] tidak ada PRIMARY KEY,
--         [ERR-29] order_id tanpa FK, [ERR-30] product_id tanpa FK,
--         [ERR-36] DUPLICATE INDEX pada order_id
-- ================================================================
CREATE TABLE order_items (
    -- [ERR-26] MISSING PRIMARY KEY
    order_id    INT,                                   -- [ERR-29] MISSING FK → orders
    product_id  INT,                                   -- [ERR-30] MISSING FK → products
    quantity    INT,                                   -- [ERR-10] MISSING NOT NULL
                                                       -- [ERR-16] MISSING CHECK (> 0)
    unit_price  VARCHAR(50),                           -- [ERR-05] WRONG TYPE: seharusnya NUMERIC(15,2)
    discount    FLOAT           NOT NULL DEFAULT 0.0
    -- [ERR-14] MISSING UNIQUE (order_id, product_id)
);

-- [ERR-36] DUPLICATE INDEX — dua index untuk kolom yang sama!
CREATE INDEX idx_order_items_order_id     ON order_items(order_id);
CREATE INDEX idx_order_items_order_id_dup ON order_items(order_id);  -- DUPLIKAT!

-- ================================================================
-- TABLE: payments
-- ERRORS: [ERR-06] amount tipe VARCHAR, [ERR-11] payment_method tanpa NOT NULL,
--         [ERR-12] status tanpa NOT NULL, [ERR-17] amount tanpa CHECK,
--         [ERR-18] status tanpa CHECK, [ERR-25] orderId (camelCase),
--         [ERR-31] orderId tanpa FK, [ERR-35] tidak ada INDEX orderId
-- ================================================================
CREATE TABLE payments (
    id              SERIAL PRIMARY KEY,
    orderId         INT,                               -- [ERR-25] NAMING: seharusnya order_id
                                                       -- [ERR-31] MISSING FK → orders
                                                       -- [ERR-35] MISSING INDEX
    amount          VARCHAR(50),                       -- [ERR-06] WRONG TYPE: seharusnya NUMERIC(15,2)
                                                       -- [ERR-17] MISSING CHECK (> 0)
    payment_method  VARCHAR(50),                       -- [ERR-11] MISSING NOT NULL
    status          VARCHAR(50),                       -- [ERR-12] MISSING NOT NULL
                                                       -- [ERR-18] MISSING CHECK valid statuses
    payment_date    TIMESTAMP,
    created_at      TIMESTAMP   NOT NULL DEFAULT NOW()
);

-- ================================================================
-- INSERT DATA — MENGANDUNG DATA INTEGRITY ERRORS
-- ================================================================

-- categories — [ERR-37] row ke-4: name = NULL
INSERT INTO categories (name, description, created_at) VALUES
('Electronics',   'Perangkat elektronik dan gadget',          NOW()),
('Clothing',      'Pakaian dan fashion',                      NOW()),
('Books',         'Buku dan majalah',                         NOW()),
(NULL,            'Kategori tidak teridentifikasi',           NOW()); -- [ERR-37] NULL name

-- customers — [ERR-38] email NULL, [ERR-39] email duplikat, [ERR-40] balance tidak valid
INSERT INTO customers (fullName, email, phone, address, balance, is_active) VALUES
('John Doe',    'john@example.com',  '081234567890', 'Jakarta Selatan',  '1500000',      TRUE),
('Jane Smith',  'jane@example.com',  '081234567891', 'Surabaya',         '250000',       TRUE),
('Bob Wilson',  NULL,                '081234567892', 'Bandung',          'not_a_number', TRUE),  -- [ERR-38] NULL email, [ERR-40] invalid balance
('Alice Brown', 'john@example.com',  NULL,           NULL,               '0',            NULL);  -- [ERR-39] duplikat email

-- products — [ERR-41] price invalid, [ERR-42] name NULL, [ERR-43] category_id tidak ada, [ERR-44] stock negatif
INSERT INTO products (name, category_id, price, stock, is_active) VALUES
('Laptop Asus VivoBook', 1,  '15000000', 10,  'true'),
('T-Shirt Cotton',       2,  '150000',   100, 'yes'),
('Python Programming',   3,  'free',     50,  'true'),    -- [ERR-41] price tidak valid
(NULL,                   99, '50000',    -5,  'false');   -- [ERR-42] NULL name, [ERR-43] category_id=99 (tidak ada), [ERR-44] stock negatif

-- orders — [ERR-45] customerId tidak ada, [ERR-46] status invalid, [ERR-47] total_amount tidak valid
INSERT INTO orders (customerId, status, total_amount, updated_at) VALUES
(1,   'pending',        '15000000',     NOW()),
(2,   'shipped',        '300000',       NOW()),
(999, 'invalid_status', 'not_a_number', NULL); -- [ERR-45] customer 999 tidak ada, [ERR-46] status tidak valid, [ERR-47] amount tidak valid

-- order_items — [ERR-48] order_id orphaned, [ERR-49] quantity = 0
INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
(1,   1,   1, '15000000'),
(1,   2,   2, '150000'),
(999, 1,   0, '15000000'),  -- [ERR-48] order 999 tidak ada (orphaned), [ERR-49] quantity = 0
(2,   999, 1, '50000');     -- product 999 tidak ada (orphaned)

-- payments — [ERR-50] amount negatif, invalid status, orderId tidak ada
INSERT INTO payments (orderId, amount, payment_method, status, payment_date) VALUES
(1,   '15000000',  'bank_transfer', 'completed',     NOW() - INTERVAL '5 days'),
(999, '-50000',    'cash',          'unknown_status', NOW()),  -- [ERR-50] orderId tidak ada, amount negatif, status tidak valid
(2,   '300000',    NULL,            'pending',        NOW() - INTERVAL '2 days'); -- payment_method NULL
