CREATE TABLE regions (
    region_id SERIAL PRIMARY KEY,
    region_code VARCHAR(10) NOT NULL UNIQUE,
    region_name VARCHAR(100) NOT NULL,
    country_code VARCHAR(3) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE merchants (
    merchant_id SERIAL PRIMARY KEY,
    merchant_code VARCHAR(30) NOT NULL UNIQUE,
    merchant_name VARCHAR(200) NOT NULL,
    business_name VARCHAR(200) NOT NULL,
    tax_id VARCHAR(50),
    region_id INTEGER NOT NULL REFERENCES regions(region_id),
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20),
    contact_person VARCHAR(100) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    bank_account_number VARCHAR(50),
    bank_name VARCHAR(100),
    commission_rate NUMERIC(5,2) DEFAULT 15.00,
    registration_date DATE NOT NULL,
    merchant_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE product_categories (
    category_id SERIAL PRIMARY KEY,
    category_code VARCHAR(30) NOT NULL UNIQUE,
    category_name VARCHAR(150) NOT NULL,
    parent_category_id INTEGER REFERENCES product_categories(category_id),
    level INTEGER NOT NULL,
    display_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE product_brands (
    brand_id SERIAL PRIMARY KEY,
    brand_code VARCHAR(30) NOT NULL UNIQUE,
    brand_name VARCHAR(150) NOT NULL,
    description TEXT,
    logo_url VARCHAR(500),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
    category_id INTEGER NOT NULL REFERENCES product_categories(category_id),
    brand_id INTEGER REFERENCES product_brands(brand_id),
    product_sku VARCHAR(50) NOT NULL UNIQUE,
    product_name VARCHAR(300) NOT NULL,
    description TEXT,
    weight_grams INTEGER,
    length_cm NUMERIC(8,2),
    width_cm NUMERIC(8,2),
    height_cm NUMERIC(8,2),
    base_price NUMERIC(15,2) NOT NULL,
    discount_percentage NUMERIC(5,2) DEFAULT 0,
    final_price NUMERIC(15,2) NOT NULL,
    stock_quantity INTEGER DEFAULT 0,
    min_order_quantity INTEGER DEFAULT 1,
    max_order_quantity INTEGER,
    is_preorder BOOLEAN DEFAULT false,
    preorder_days INTEGER,
    product_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE product_images (
    image_id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    image_url VARCHAR(500) NOT NULL,
    image_order INTEGER NOT NULL,
    is_primary BOOLEAN DEFAULT false,
    UNIQUE(product_id, image_order)
);

CREATE TABLE product_variants (
    variant_id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    variant_name VARCHAR(100) NOT NULL,
    variant_value VARCHAR(100) NOT NULL,
    price_adjustment NUMERIC(12,2) DEFAULT 0,
    stock_quantity INTEGER DEFAULT 0,
    variant_sku VARCHAR(50) NOT NULL UNIQUE,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    customer_code VARCHAR(30) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    birth_date DATE,
    gender VARCHAR(10),
    registration_date DATE NOT NULL,
    email_verified BOOLEAN DEFAULT false,
    phone_verified BOOLEAN DEFAULT false,
    customer_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE customer_addresses (
    address_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    address_label VARCHAR(50) NOT NULL,
    recipient_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    address_line TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    region_id INTEGER NOT NULL REFERENCES regions(region_id),
    postal_code VARCHAR(20),
    is_default BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE payment_methods (
    payment_method_id SERIAL PRIMARY KEY,
    method_code VARCHAR(30) NOT NULL UNIQUE,
    method_name VARCHAR(100) NOT NULL,
    method_type VARCHAR(50) NOT NULL,
    description TEXT,
    processing_fee_pct NUMERIC(5,2) DEFAULT 0,
    processing_fee_fixed NUMERIC(10,2) DEFAULT 0,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE shipping_providers (
    provider_id SERIAL PRIMARY KEY,
    provider_code VARCHAR(30) NOT NULL UNIQUE,
    provider_name VARCHAR(150) NOT NULL,
    contact_phone VARCHAR(30),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE shipping_services (
    service_id SERIAL PRIMARY KEY,
    provider_id INTEGER NOT NULL REFERENCES shipping_providers(provider_id),
    service_code VARCHAR(50) NOT NULL,
    service_name VARCHAR(150) NOT NULL,
    service_type VARCHAR(50) NOT NULL,
    estimated_days INTEGER NOT NULL,
    base_rate NUMERIC(12,2) NOT NULL,
    rate_per_kg NUMERIC(10,2) DEFAULT 0,
    is_active BOOLEAN DEFAULT true,
    UNIQUE(provider_id, service_code)
);

CREATE TABLE orders (
    order_id SERIAL PRIMARY KEY,
    order_number VARCHAR(50) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
    address_id INTEGER NOT NULL REFERENCES customer_addresses(address_id),
    payment_method_id INTEGER NOT NULL REFERENCES payment_methods(payment_method_id),
    service_id INTEGER NOT NULL REFERENCES shipping_services(service_id),
    order_date TIMESTAMP NOT NULL,
    subtotal NUMERIC(15,2) NOT NULL,
    discount_amount NUMERIC(12,2) DEFAULT 0,
    shipping_cost NUMERIC(12,2) NOT NULL,
    payment_fee NUMERIC(12,2) DEFAULT 0,
    total_amount NUMERIC(15,2) NOT NULL,
    order_status VARCHAR(50) NOT NULL,
    payment_status VARCHAR(50) NOT NULL,
    shipping_status VARCHAR(50) NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_item_id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    variant_id INTEGER REFERENCES product_variants(variant_id),
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL,
    discount_percentage NUMERIC(5,2) DEFAULT 0,
    line_total NUMERIC(15,2) NOT NULL,
    notes TEXT
);

CREATE TABLE payments (
    payment_id SERIAL PRIMARY KEY,
    payment_code VARCHAR(50) NOT NULL UNIQUE,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    payment_method_id INTEGER NOT NULL REFERENCES payment_methods(payment_method_id),
    payment_amount NUMERIC(15,2) NOT NULL,
    payment_date TIMESTAMP NOT NULL,
    payment_status VARCHAR(50) NOT NULL,
    payment_reference VARCHAR(100),
    payment_proof_url VARCHAR(500),
    verified_at TIMESTAMP,
    verified_by VARCHAR(100),
    notes TEXT
);

CREATE TABLE shipments (
    shipment_id SERIAL PRIMARY KEY,
    shipment_number VARCHAR(50) NOT NULL UNIQUE,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    service_id INTEGER NOT NULL REFERENCES shipping_services(service_id),
    tracking_number VARCHAR(100),
    sender_name VARCHAR(150) NOT NULL,
    sender_phone VARCHAR(30) NOT NULL,
    sender_address TEXT NOT NULL,
    recipient_name VARCHAR(150) NOT NULL,
    recipient_phone VARCHAR(30) NOT NULL,
    recipient_address TEXT NOT NULL,
    shipped_date DATE,
    estimated_delivery_date DATE,
    actual_delivery_date DATE,
    shipment_status VARCHAR(50) NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE shipment_tracking (
    tracking_id SERIAL PRIMARY KEY,
    shipment_id INTEGER NOT NULL REFERENCES shipments(shipment_id),
    tracking_timestamp TIMESTAMP NOT NULL,
    location VARCHAR(200),
    status VARCHAR(100) NOT NULL,
    description TEXT,
    updated_by VARCHAR(100)
);

CREATE TABLE reviews (
    review_id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    rating INTEGER NOT NULL,
    review_text TEXT,
    review_images JSONB,
    review_date TIMESTAMP NOT NULL,
    is_verified_purchase BOOLEAN DEFAULT true,
    helpful_count INTEGER DEFAULT 0,
    is_visible BOOLEAN DEFAULT true
);

CREATE TABLE vouchers (
    voucher_id SERIAL PRIMARY KEY,
    voucher_code VARCHAR(30) NOT NULL UNIQUE,
    voucher_name VARCHAR(150) NOT NULL,
    discount_type VARCHAR(20) NOT NULL,
    discount_value NUMERIC(12,2) NOT NULL,
    min_purchase NUMERIC(15,2) DEFAULT 0,
    max_discount NUMERIC(12,2),
    usage_limit INTEGER,
    usage_count INTEGER DEFAULT 0,
    valid_from DATE NOT NULL,
    valid_until DATE NOT NULL,
    applicable_categories JSONB,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE customer_vouchers (
    customer_voucher_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    voucher_id INTEGER NOT NULL REFERENCES vouchers(voucher_id),
    claimed_at TIMESTAMP NOT NULL,
    used_at TIMESTAMP,
    order_id INTEGER REFERENCES orders(order_id),
    is_used BOOLEAN DEFAULT false,
    UNIQUE(customer_id, voucher_id)
);

CREATE TABLE wishlists (
    wishlist_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(customer_id, product_id)
);

CREATE TABLE carts (
    cart_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    variant_id INTEGER REFERENCES product_variants(variant_id),
    quantity INTEGER NOT NULL,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(customer_id, product_id, variant_id)
);

CREATE TABLE refund_requests (
    refund_id SERIAL PRIMARY KEY,
    refund_number VARCHAR(50) NOT NULL UNIQUE,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    refund_reason VARCHAR(100) NOT NULL,
    refund_description TEXT NOT NULL,
    refund_amount NUMERIC(15,2) NOT NULL,
    evidence_urls JSONB,
    request_date TIMESTAMP NOT NULL,
    request_status VARCHAR(50) NOT NULL,
    reviewed_by VARCHAR(100),
    review_date TIMESTAMP,
    review_notes TEXT,
    approved_amount NUMERIC(15,2),
    processed_date TIMESTAMP
);

CREATE TABLE merchant_settlements (
    settlement_id SERIAL PRIMARY KEY,
    settlement_number VARCHAR(50) NOT NULL UNIQUE,
    merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    total_orders INTEGER DEFAULT 0,
    gross_sales NUMERIC(18,2) DEFAULT 0,
    commission_amount NUMERIC(15,2) DEFAULT 0,
    refund_amount NUMERIC(15,2) DEFAULT 0,
    net_amount NUMERIC(18,2) DEFAULT 0,
    settlement_date DATE NOT NULL,
    payment_reference VARCHAR(100),
    settlement_status VARCHAR(50) NOT NULL
);

CREATE TABLE product_views (
    view_id BIGSERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    customer_id INTEGER REFERENCES customers(customer_id),
    view_timestamp TIMESTAMP NOT NULL,
    ip_address VARCHAR(50),
    user_agent TEXT
);

CREATE TABLE search_logs (
    search_id BIGSERIAL PRIMARY KEY,
    customer_id INTEGER REFERENCES customers(customer_id),
    search_query VARCHAR(300) NOT NULL,
    search_timestamp TIMESTAMP NOT NULL,
    result_count INTEGER DEFAULT 0,
    clicked_product_id INTEGER REFERENCES products(product_id)
);

CREATE TABLE flash_sales (
    flash_sale_id SERIAL PRIMARY KEY,
    flash_sale_name VARCHAR(200) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE flash_sale_items (
    flash_sale_item_id SERIAL PRIMARY KEY,
    flash_sale_id INTEGER NOT NULL REFERENCES flash_sales(flash_sale_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    original_price NUMERIC(15,2) NOT NULL,
    flash_sale_price NUMERIC(15,2) NOT NULL,
    stock_limit INTEGER NOT NULL,
    stock_sold INTEGER DEFAULT 0,
    UNIQUE(flash_sale_id, product_id)
);

CREATE INDEX idx_merchants_region ON merchants(region_id);
CREATE INDEX idx_products_merchant ON products(merchant_id);
CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_products_brand ON products(brand_id);
CREATE INDEX idx_products_status ON products(product_status);
CREATE INDEX idx_product_images_product ON product_images(product_id);
CREATE INDEX idx_product_variants_product ON product_variants(product_id);
CREATE INDEX idx_customer_addresses_customer ON customer_addresses(customer_id);
CREATE INDEX idx_shipping_services_provider ON shipping_services(provider_id);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_merchant ON orders(merchant_id);
CREATE INDEX idx_orders_date ON orders(order_date);
CREATE INDEX idx_orders_status ON orders(order_status);
CREATE INDEX idx_order_items_order ON order_items(order_id);
CREATE INDEX idx_order_items_product ON order_items(product_id);
CREATE INDEX idx_payments_order ON payments(order_id);
CREATE INDEX idx_shipments_order ON shipments(order_id);
CREATE INDEX idx_shipment_tracking_shipment ON shipment_tracking(shipment_id);
CREATE INDEX idx_reviews_product ON reviews(product_id);
CREATE INDEX idx_reviews_customer ON reviews(customer_id);
CREATE INDEX idx_customer_vouchers_customer ON customer_vouchers(customer_id);
CREATE INDEX idx_wishlists_customer ON wishlists(customer_id);
CREATE INDEX idx_carts_customer ON carts(customer_id);
CREATE INDEX idx_refund_requests_order ON refund_requests(order_id);
CREATE INDEX idx_merchant_settlements_merchant ON merchant_settlements(merchant_id);
CREATE INDEX idx_product_views_product ON product_views(product_id);
CREATE INDEX idx_search_logs_query ON search_logs(search_query);
CREATE INDEX idx_flash_sale_items_product ON flash_sale_items(product_id);
