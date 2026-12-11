CREATE TABLE merchant_categories (
    category_id SERIAL PRIMARY KEY,
    category_code VARCHAR(20) NOT NULL UNIQUE,
    category_name VARCHAR(150) NOT NULL,
    description TEXT
);

CREATE TABLE merchants (
    merchant_id SERIAL PRIMARY KEY,
    merchant_code VARCHAR(30) NOT NULL UNIQUE,
    category_id INTEGER NOT NULL REFERENCES merchant_categories(category_id),
    business_name VARCHAR(200) NOT NULL,
    legal_entity_name VARCHAR(200) NOT NULL,
    tax_id VARCHAR(50) NOT NULL,
    website_url VARCHAR(300),
    contact_email VARCHAR(100) NOT NULL,
    contact_phone VARCHAR(30) NOT NULL,
    registration_date DATE NOT NULL,
    merchant_status VARCHAR(50) NOT NULL
);

CREATE TABLE merchant_accounts (
    account_id SERIAL PRIMARY KEY,
    merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
    account_number VARCHAR(30) NOT NULL UNIQUE,
    currency VARCHAR(3) NOT NULL,
    balance NUMERIC(18,2) DEFAULT 0,
    hold_balance NUMERIC(18,2) DEFAULT 0,
    available_balance NUMERIC(18,2) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE payment_channels (
    channel_id SERIAL PRIMARY KEY,
    channel_code VARCHAR(30) NOT NULL UNIQUE,
    channel_name VARCHAR(150) NOT NULL,
    channel_type VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE payment_methods (
    method_id SERIAL PRIMARY KEY,
    channel_id INTEGER NOT NULL REFERENCES payment_channels(channel_id),
    method_code VARCHAR(30) NOT NULL,
    method_name VARCHAR(150) NOT NULL,
    processing_fee_pct NUMERIC(5,2) DEFAULT 0,
    processing_fee_fixed NUMERIC(10,2) DEFAULT 0,
    is_active BOOLEAN DEFAULT true,
    UNIQUE(channel_id, method_code)
);

CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    customer_code VARCHAR(30) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    phone VARCHAR(30) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    id_card_number VARCHAR(30),
    registration_date DATE NOT NULL,
    kyc_status VARCHAR(50) NOT NULL,
    customer_status VARCHAR(50) NOT NULL
);

CREATE TABLE customer_wallets (
    wallet_id SERIAL,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    wallet_number VARCHAR(30) NOT NULL UNIQUE,
    currency VARCHAR(3) NOT NULL,
    balance NUMERIC(18,2) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(customer_id, currency)
);

CREATE TABLE payment_transactions (
    transaction_id SERIAL PRIMARY KEY,
    transaction_number VARCHAR(50) NOT NULL UNIQUE,
    merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
    customer_id INTEGER REFERENCES customers(customer_id),
    method_id INTEGER NOT NULL REFERENCES payment_methods(method_id),
    transaction_amount NUMERIC(15,2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    merchant_fee NUMERIC(12,2) NOT NULL,
    net_amount NUMERIC(15,2) NOT NULL,
    transaction_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    processed_at TIMESTAMP,
    callback_url VARCHAR(500)
);

CREATE TABLE transaction_events (
    event_id SERIAL PRIMARY KEY,
    transaction_id INTEGER NOT NULL REFERENCES payment_transactions(transaction_id),
    event_type VARCHAR(50) NOT NULL,
    event_timestamp TIMESTAMP NOT NULL,
    event_data JSONB,
    ip_address VARCHAR(50)
);

CREATE TABLE refund_requests (
    refund_id SERIAL PRIMARY KEY,
    refund_number VARCHAR(30) NOT NULL UNIQUE,
    transaction_id INTEGER NOT NULL REFERENCES payment_transactions(transaction_id),
    refund_amount NUMERIC(15,2) NOT NULL,
    refund_reason TEXT NOT NULL,
    request_date TIMESTAMP NOT NULL,
    refund_status VARCHAR(50) NOT NULL,
    approved_by VARCHAR(100),
    processed_at TIMESTAMP
);

CREATE TABLE chargebacks (
    chargeback_id SERIAL PRIMARY KEY,
    chargeback_number VARCHAR(30) NOT NULL UNIQUE,
    transaction_id INTEGER NOT NULL REFERENCES payment_transactions(transaction_id),
    chargeback_amount NUMERIC(15,2) NOT NULL,
    chargeback_reason VARCHAR(200) NOT NULL,
    chargeback_date DATE NOT NULL,
    response_due_date DATE NOT NULL,
    chargeback_status VARCHAR(50) NOT NULL,
    merchant_response TEXT
);

CREATE TABLE settlement_batches (
    batch_id SERIAL,
    batch_number VARCHAR(30) NOT NULL UNIQUE,
    settlement_date DATE NOT NULL,
    batch_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE settlement_items (
    item_id SERIAL PRIMARY KEY,
    batch_id INTEGER NOT NULL,
    merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
    account_id INTEGER NOT NULL REFERENCES merchant_accounts(account_id),
    gross_sales NUMERIC(18,2) NOT NULL,
    refunds NUMERIC(15,2) DEFAULT 0,
    chargebacks NUMERIC(15,2) DEFAULT 0,
    fees NUMERIC(15,2) NOT NULL,
    net_settlement NUMERIC(18,2) NOT NULL
);

CREATE TABLE bank_accounts (
    bank_account_id SERIAL PRIMARY KEY,
    merchant_id INTEGER REFERENCES merchants(merchant_id),
    customer_id INTEGER REFERENCES customers(customer_id),
    account_holder_name VARCHAR(150) NOT NULL,
    bank_name VARCHAR(150) NOT NULL,
    account_number VARCHAR(50) NOT NULL,
    routing_number VARCHAR(20),
    account_type VARCHAR(20) NOT NULL,
    is_verified BOOLEAN DEFAULT false,
    is_primary BOOLEAN DEFAULT false
);

CREATE TABLE payout_requests (
    payout_id SERIAL PRIMARY KEY,
    request_number VARCHAR(30) NOT NULL UNIQUE,
    merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
    bank_account_id INTEGER NOT NULL REFERENCES bank_accounts(bank_account_id),
    payout_amount NUMERIC(18,2) NOT NULL,
    payout_fee NUMERIC(12,2) DEFAULT 0,
    net_payout NUMERIC(18,2) NOT NULL,
    request_date TIMESTAMP NOT NULL,
    payout_status VARCHAR(50) NOT NULL,
    processed_date TIMESTAMP
);

CREATE TABLE fraud_rules (
    rule_id SERIAL PRIMARY KEY,
    rule_name VARCHAR(200) NOT NULL,
    rule_type VARCHAR(50) NOT NULL,
    rule_conditions JSONB NOT NULL,
    risk_score INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE fraud_detections (
    detection_id SERIAL,
    transaction_id INTEGER NOT NULL REFERENCES payment_transactions(transaction_id),
    rule_id INTEGER NOT NULL REFERENCES fraud_rules(rule_id),
    detection_timestamp TIMESTAMP NOT NULL,
    risk_score INTEGER NOT NULL,
    detection_status VARCHAR(50) NOT NULL,
    review_notes TEXT
);

CREATE TABLE api_keys (
    key_id SERIAL PRIMARY KEY,
    merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
    key_value VARCHAR(100) NOT NULL UNIQUE,
    key_type VARCHAR(20) NOT NULL,
    environment VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE webhook_endpoints (
    endpoint_id SERIAL PRIMARY KEY,
    merchant_id INTEGER NOT NULL REFERENCES merchants(merchant_id),
    event_type VARCHAR(50) NOT NULL,
    endpoint_url VARCHAR(500) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE webhook_deliveries (
    delivery_id SERIAL PRIMARY KEY,
    endpoint_id INTEGER NOT NULL REFERENCES webhook_endpoints(endpoint_id),
    transaction_id INTEGER REFERENCES payment_transactions(transaction_id),
    event_type VARCHAR(50) NOT NULL,
    payload JSONB NOT NULL,
    delivery_timestamp TIMESTAMP NOT NULL,
    http_status INTEGER,
    retry_count INTEGER DEFAULT 0,
    delivery_status VARCHAR(50) NOT NULL
);

CREATE TABLE kyc_documents (
    document_id SERIAL,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    document_type VARCHAR(50) NOT NULL,
    document_number VARCHAR(100) NOT NULL,
    document_url VARCHAR(500) NOT NULL,
    uploaded_at TIMESTAMP NOT NULL,
    verification_status VARCHAR(50) NOT NULL,
    verified_at TIMESTAMP
);

CREATE TABLE compliance_reports (
    report_id SERIAL PRIMARY KEY,
    report_type VARCHAR(50) NOT NULL,
    report_period_start DATE NOT NULL,
    report_period_end DATE NOT NULL,
    generated_at TIMESTAMP NOT NULL,
    report_data JSONB NOT NULL,
    report_status VARCHAR(50) NOT NULL
);

CREATE TABLE fee_configurations (
    config_id SERIAL,
    merchant_category_id INTEGER REFERENCES merchant_categories(category_id),
    payment_method_id INTEGER REFERENCES payment_methods(method_id),
    fee_type VARCHAR(50) NOT NULL,
    fee_percentage NUMERIC(5,2),
    fee_fixed NUMERIC(10,2),
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE transaction_limits (
    limit_id SERIAL PRIMARY KEY,
    merchant_id INTEGER REFERENCES merchants(merchant_id),
    customer_id INTEGER REFERENCES customers(customer_id),
    limit_type VARCHAR(50) NOT NULL,
    limit_period VARCHAR(20) NOT NULL,
    max_transaction_amount NUMERIC(15,2),
    max_transaction_count INTEGER,
    current_amount NUMERIC(15,2) DEFAULT 0,
    current_count INTEGER DEFAULT 0,
    reset_date DATE NOT NULL
);

CREATE INDEX idx_merchants_category ON merchants(category_id);
CREATE INDEX idx_merchant_accounts_merchant ON merchant_accounts(merchant_id);
CREATE INDEX idx_payment_methods_channel ON payment_methods(channel_id);
CREATE INDEX idx_payment_transactions_merchant ON payment_transactions(merchant_id);
CREATE INDEX idx_payment_transactions_customer ON payment_transactions(customer_id);
CREATE INDEX idx_transaction_events_transaction ON transaction_events(transaction_id);
CREATE INDEX idx_refund_requests_transaction ON refund_requests(transaction_id);
CREATE INDEX idx_chargebacks_transaction ON chargebacks(transaction_id);
CREATE INDEX idx_settlement_items_merchant ON settlement_items(merchant_id);
CREATE INDEX idx_bank_accounts_merchant ON bank_accounts(merchant_id);
CREATE INDEX idx_payout_requests_merchant ON payout_requests(merchant_id);
CREATE INDEX idx_api_keys_merchant ON api_keys(merchant_id);
CREATE INDEX idx_webhook_endpoints_merchant ON webhook_endpoints(merchant_id);
CREATE INDEX idx_webhook_deliveries_endpoint ON webhook_deliveries(endpoint_id);
CREATE INDEX idx_payment_transactions_merchant_alt ON payment_transactions(merchant_id);
CREATE INDEX idx_merchant_accounts_merchant_dup ON merchant_accounts(merchant_id);
