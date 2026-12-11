CREATE TABLE franchise_hq (
    hq_id SERIAL PRIMARY KEY,
    hq_code VARCHAR(20) NOT NULL UNIQUE,
    hq_name VARCHAR(200) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    province VARCHAR(100) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100) NOT NULL,
    ceo_name VARCHAR(150),
    established_date DATE,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE franchise_contracts (
    contract_id SERIAL PRIMARY KEY,
    contract_number VARCHAR(30) NOT NULL UNIQUE,
    franchisee_name VARCHAR(200) NOT NULL,
    contract_date DATE NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    franchise_fee NUMERIC(15,2) NOT NULL,
    royalty_rate NUMERIC(5,2) NOT NULL,
    territory VARCHAR(100) NOT NULL,
    contract_status VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE store_types (
    type_id SERIAL PRIMARY KEY,
    type_code VARCHAR(20) NOT NULL UNIQUE,
    type_name VARCHAR(100) NOT NULL,
    description TEXT,
    min_area_sqm NUMERIC(8,2),
    max_area_sqm NUMERIC(8,2)
);

CREATE TABLE stores (
    store_id SERIAL PRIMARY KEY,
    store_code VARCHAR(20) NOT NULL UNIQUE,
    contract_id INTEGER NOT NULL REFERENCES franchise_contracts(contract_id),
    type_id INTEGER NOT NULL REFERENCES store_types(type_id),
    store_name VARCHAR(200) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    province VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20),
    latitude NUMERIC(10,7),
    longitude NUMERIC(10,7),
    opening_date DATE NOT NULL,
    area_sqm NUMERIC(8,2),
    store_status VARCHAR(50) NOT NULL,
    manager_name VARCHAR(150),
    phone VARCHAR(30),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE store_staff (
    staff_id SERIAL PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(store_id),
    employee_number VARCHAR(20) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    position VARCHAR(100) NOT NULL,
    phone VARCHAR(30),
    email VARCHAR(100),
    hire_date DATE NOT NULL,
    salary NUMERIC(12,2),
    certification_id INTEGER REFERENCES certification_bodies(body_id),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE product_lines (
    line_id SERIAL PRIMARY KEY,
    line_code VARCHAR(20) NOT NULL UNIQUE,
    line_name VARCHAR(150) NOT NULL,
    description TEXT,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    product_code VARCHAR(30) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    line_id INTEGER NOT NULL REFERENCES product_lines(line_id),
    unit_price NUMERIC(12,2) NOT NULL,
    cost_price NUMERIC(12,2) NOT NULL,
    min_age INTEGER,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE store_inventory (
    inventory_id SERIAL PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(store_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity_on_hand INTEGER DEFAULT 0,
    reorder_level INTEGER DEFAULT 10,
    last_restock_date DATE,
    UNIQUE(store_id, product_id)
);

CREATE TABLE customer_loyalty (
    loyalty_id SERIAL PRIMARY KEY,
    loyalty_code VARCHAR(30) NOT NULL UNIQUE,
    customer_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100),
    points_balance INTEGER DEFAULT 0,
    tier_level VARCHAR(20) DEFAULT 'bronze',
    registration_date DATE NOT NULL,
    store_id INTEGER NOT NULL REFERENCES stores(store_id),
    referred_by_store INTEGER REFERENCES stores(store_name),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE sales_transactions (
    transaction_id BIGSERIAL PRIMARY KEY,
    receipt_number VARCHAR(30) NOT NULL UNIQUE,
    store_id INTEGER NOT NULL REFERENCES stores(store_id),
    staff_id INTEGER NOT NULL REFERENCES store_staff(staff_id),
    loyalty_id INTEGER REFERENCES customer_loyalty(loyalty_id),
    transaction_date DATE NOT NULL,
    transaction_time TIME NOT NULL,
    subtotal NUMERIC(15,2) NOT NULL,
    discount_amount NUMERIC(12,2) DEFAULT 0,
    tax_amount NUMERIC(12,2) DEFAULT 0,
    total_amount NUMERIC(15,2) NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sales_items (
    sales_item_id SERIAL PRIMARY KEY,
    transaction_id BIGINT NOT NULL REFERENCES sales_transactions(transaction_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL,
    discount_pct NUMERIC(5,2) DEFAULT 0,
    line_total NUMERIC(12,2) NOT NULL
);

CREATE TABLE promotions (
    promotion_id SERIAL PRIMARY KEY,
    promotion_code VARCHAR(30) NOT NULL UNIQUE,
    promotion_name VARCHAR(200) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    discount_type VARCHAR(20) NOT NULL,
    discount_value NUMERIC(10,2) NOT NULL,
    min_purchase NUMERIC(12,2) DEFAULT 0,
    max_discount NUMERIC(12,2),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE promotion_products (
    id SERIAL PRIMARY KEY,
    promotion_id INTEGER NOT NULL REFERENCES promotions(promotion_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    UNIQUE(promotion_id, product_id)
);

CREATE TABLE store_visits (
    visit_id SERIAL PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(store_id),
    visit_date DATE NOT NULL,
    inspector_name VARCHAR(150) NOT NULL,
    visit_purpose VARCHAR(100) NOT NULL,
    cleanliness_score NUMERIC(3,1),
    service_score NUMERIC(3,1),
    compliance_score NUMERIC(3,1),
    overall_result VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE royalty_payments (
    payment_id SERIAL PRIMARY KEY,
    contract_id INTEGER NOT NULL REFERENCES franchise_contracts(contract_id),
    payment_month DATE NOT NULL,
    gross_sales NUMERIC(15,2) NOT NULL,
    royalty_amount NUMERIC(15,2) NOT NULL,
    tax_authority_code VARCHAR(20) REFERENCES tax_authorities(authority_code),
    payment_date DATE,
    payment_status VARCHAR(50) NOT NULL,
    UNIQUE(contract_id, payment_month)
);

CREATE TABLE store_expenses (
    expense_id INTEGER NOT NULL,
    store_id INTEGER NOT NULL,
    expense_date DATE NOT NULL,
    expense_category VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    receipt_reference VARCHAR(100),
    approved_by VARCHAR(150),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE brand_guidelines (
    guideline_id SERIAL PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores(store_id),
    guideline_name VARCHAR(200) NOT NULL,
    logo_url VARCHAR(500),
    color_primary VARCHAR(10),
    color_secondary VARCHAR(10),
    signage_specs TEXT,
    uniform_specs TEXT,
    effective_date DATE NOT NULL
);

CREATE TABLE inventory_transfers (
    transfer_id BIGSERIAL PRIMARY KEY,
    from_store_id INTEGER NOT NULL REFERENCES stores(store_id),
    to_store_id INTEGER NOT NULL REFERENCES stores(store_id),
    product_id INTEGER NOT NULL REFERENCES products(product_name),
    quantity INTEGER NOT NULL,
    transfer_date DATE NOT NULL,
    status VARCHAR(50) NOT NULL,
    initiated_by VARCHAR(150),
    notes TEXT
);

CREATE INDEX idx_stores_contract ON stores(contract_id);
CREATE INDEX idx_stores_type ON stores(type_id);
CREATE INDEX idx_store_staff_store ON store_staff(store_id);
CREATE INDEX idx_products_line ON products(line_id);
CREATE INDEX idx_store_inventory_store ON store_inventory(store_id);
CREATE INDEX idx_store_inventory_product ON store_inventory(product_id);
CREATE INDEX idx_customer_loyalty_store ON customer_loyalty(store_id);
CREATE INDEX idx_sales_transactions_store ON sales_transactions(store_id);
CREATE INDEX idx_sales_transactions_date ON sales_transactions(transaction_date);
CREATE INDEX idx_sales_items_transaction ON sales_items(transaction_id);
CREATE INDEX idx_sales_items_product ON sales_items(product_id);
CREATE INDEX idx_promotion_products_promotion ON promotion_products(promotion_id);
CREATE INDEX idx_store_visits_store ON store_visits(store_id);
CREATE INDEX idx_royalty_payments_contract ON royalty_payments(contract_id);
CREATE INDEX idx_brand_guidelines_store ON brand_guidelines(store_id);
CREATE INDEX idx_inventory_transfers_from ON inventory_transfers(from_store_id);
CREATE INDEX idx_inventory_transfers_to ON inventory_transfers(to_store_id);
CREATE INDEX idx_inventory_xfer_product ON inventory_transfers(product_id);
CREATE INDEX idx_inventory_xfer_product_dup ON inventory_transfers(product_id);
