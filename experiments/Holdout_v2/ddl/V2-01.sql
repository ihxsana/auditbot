CREATE TABLE carriers (
    carrier_id SERIAL PRIMARY KEY,
    carrier_code VARCHAR(20) NOT NULL UNIQUE,
    carrier_name VARCHAR(200) NOT NULL,
    carrier_type VARCHAR(50) NOT NULL,
    contact_email VARCHAR(100),
    contact_phone VARCHAR(30),
    active_since DATE NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE service_routes (
    route_id SERIAL PRIMARY KEY,
    route_code VARCHAR(50) NOT NULL UNIQUE,
    origin_city VARCHAR(100) NOT NULL,
    origin_country VARCHAR(3) NOT NULL,
    destination_city VARCHAR(100) NOT NULL,
    destination_country VARCHAR(3) NOT NULL,
    transport_mode VARCHAR(30) NOT NULL,
    estimated_days INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE carrier_services (
    service_id SERIAL PRIMARY KEY,
    carrier_id INTEGER NOT NULL REFERENCES carriers(carrier_id),
    route_id INTEGER NOT NULL REFERENCES service_routes(route_id),
    service_level VARCHAR(50) NOT NULL,
    base_rate_usd NUMERIC(12,2) NOT NULL,
    fuel_surcharge_pct NUMERIC(5,2) DEFAULT 0,
    min_weight_kg NUMERIC(10,2) DEFAULT 0,
    max_weight_kg NUMERIC(10,2),
    effective_date DATE NOT NULL,
    expiry_date DATE,
    UNIQUE(carrier_id, route_id, service_level)
);

CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    customer_code VARCHAR(30) NOT NULL UNIQUE,
    company_name VARCHAR(200) NOT NULL,
    tax_id VARCHAR(50),
    billing_address TEXT NOT NULL,
    billing_city VARCHAR(100) NOT NULL,
    billing_country VARCHAR(3) NOT NULL,
    credit_limit_usd NUMERIC(15,2) DEFAULT 0,
    payment_terms_days INTEGER DEFAULT 30,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE shipments (
    shipment_id SERIAL PRIMARY KEY,
    shipment_number VARCHAR(50) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    carrier_id INTEGER NOT NULL REFERENCES carriers(carrier_id),
    route_id INTEGER NOT NULL REFERENCES service_routes(route_id),
    service_level VARCHAR(50) NOT NULL,
    origin_address TEXT NOT NULL,
    origin_city VARCHAR(100) NOT NULL,
    origin_country VARCHAR(3) NOT NULL,
    destination_address TEXT NOT NULL,
    destination_city VARCHAR(100) NOT NULL,
    destination_country VARCHAR(3) NOT NULL,
    total_weight_kg NUMERIC(10,2) NOT NULL,
    total_volume_cbm NUMERIC(10,3),
    declared_value_usd NUMERIC(15,2),
    freight_charge_usd NUMERIC(12,2) NOT NULL,
    fuel_surcharge_usd NUMERIC(12,2) DEFAULT 0,
    insurance_fee_usd NUMERIC(12,2) DEFAULT 0,
    customs_fee_usd NUMERIC(12,2) DEFAULT 0,
    total_charge_usd NUMERIC(15,2) NOT NULL,
    booking_date TIMESTAMP NOT NULL,
    pickup_scheduled_date DATE,
    delivery_scheduled_date DATE,
    current_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE shipment_items (
    item_id SERIAL PRIMARY KEY,
    shipment_id INTEGER NOT NULL REFERENCES shipments(shipment_id),
    item_sequence INTEGER NOT NULL,
    description TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    weight_kg NUMERIC(10,2) NOT NULL,
    length_cm NUMERIC(8,2),
    width_cm NUMERIC(8,2),
    height_cm NUMERIC(8,2),
    hs_code VARCHAR(20),
    declared_value_usd NUMERIC(12,2),
    UNIQUE(shipment_id, item_sequence)
);

CREATE TABLE tracking_events (
    event_id SERIAL PRIMARY KEY,
    shipment_id INTEGER NOT NULL REFERENCES shipments(shipment_id),
    event_timestamp TIMESTAMP NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    event_location VARCHAR(100),
    event_city VARCHAR(100),
    event_country VARCHAR(3),
    description TEXT,
    recorded_by VARCHAR(100),
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE warehouses (
    warehouse_id SERIAL PRIMARY KEY,
    warehouse_code VARCHAR(30) NOT NULL UNIQUE,
    warehouse_name VARCHAR(200) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    country VARCHAR(3) NOT NULL,
    postal_code VARCHAR(20),
    capacity_cbm NUMERIC(12,2),
    manager_name VARCHAR(100),
    manager_phone VARCHAR(30),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE inventory_items (
    inventory_id SERIAL PRIMARY KEY,
    warehouse_id INTEGER NOT NULL REFERENCES warehouses(warehouse_id),
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    item_code VARCHAR(50) NOT NULL,
    description TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0,
    weight_kg NUMERIC(10,2),
    volume_cbm NUMERIC(10,3),
    received_date DATE NOT NULL,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(warehouse_id, customer_id, item_code)
);

CREATE TABLE customs_declarations (
    declaration_id SERIAL PRIMARY KEY,
    shipment_id INTEGER NOT NULL REFERENCES shipments(shipment_id),
    declaration_number VARCHAR(50) NOT NULL UNIQUE,
    customs_office VARCHAR(100) NOT NULL,
    declared_value_usd NUMERIC(15,2) NOT NULL,
    duty_amount_usd NUMERIC(12,2),
    tax_amount_usd NUMERIC(12,2),
    total_customs_fee_usd NUMERIC(12,2),
    declaration_date DATE NOT NULL,
    clearance_date DATE,
    status VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE invoices (
    invoice_id SERIAL PRIMARY KEY,
    invoice_number VARCHAR(50) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    invoice_date DATE NOT NULL,
    due_date DATE NOT NULL,
    subtotal_usd NUMERIC(15,2) NOT NULL,
    tax_amount_usd NUMERIC(12,2) DEFAULT 0,
    total_amount_usd NUMERIC(15,2) NOT NULL,
    paid_amount_usd NUMERIC(15,2) DEFAULT 0,
    payment_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE invoice_lines (
    line_id SERIAL PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(invoice_id),
    shipment_id INTEGER REFERENCES shipments(shipment_id),
    line_sequence INTEGER NOT NULL,
    description TEXT NOT NULL,
    unit_price_usd NUMERIC(12,2) NOT NULL,
    quantity NUMERIC(10,2) NOT NULL,
    line_total_usd NUMERIC(12,2) NOT NULL,
    UNIQUE(invoice_id, line_sequence)
);

CREATE TABLE payments (
    payment_id SERIAL PRIMARY KEY,
    payment_number VARCHAR(50) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    invoice_id INTEGER REFERENCES invoices(invoice_id),
    payment_date DATE NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    payment_amount_usd NUMERIC(15,2) NOT NULL,
    reference_number VARCHAR(100),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE carrier_performance (
    performance_id SERIAL PRIMARY KEY,
    carrier_id INTEGER NOT NULL REFERENCES carriers(carrier_id),
    route_id INTEGER NOT NULL REFERENCES service_routes(route_id),
    period_year INTEGER NOT NULL,
    period_month INTEGER NOT NULL,
    total_shipments INTEGER DEFAULT 0,
    on_time_deliveries INTEGER DEFAULT 0,
    delayed_deliveries INTEGER DEFAULT 0,
    lost_shipments INTEGER DEFAULT 0,
    damaged_shipments INTEGER DEFAULT 0,
    avg_delivery_days NUMERIC(5,2),
    customer_rating NUMERIC(3,2),
    UNIQUE(carrier_id, route_id, period_year, period_month)
);

CREATE TABLE route_schedules (
    schedule_id SERIAL PRIMARY KEY,
    carrier_id INTEGER NOT NULL REFERENCES carriers(carrier_id),
    route_id INTEGER NOT NULL REFERENCES service_routes(route_id),
    departure_day VARCHAR(20) NOT NULL,
    departure_time TIME,
    arrival_day VARCHAR(20),
    arrival_time TIME,
    vessel_name VARCHAR(100),
    is_active BOOLEAN DEFAULT true
);

CREATE INDEX idx_shipments_customer ON shipments(customer_id);
CREATE INDEX idx_shipments_booking_date ON shipments(booking_date);
CREATE INDEX idx_shipments_status ON shipments(current_status);
CREATE INDEX idx_tracking_events_shipment ON tracking_events(shipment_id);
CREATE INDEX idx_tracking_events_timestamp ON tracking_events(event_timestamp);
CREATE INDEX idx_inventory_warehouse ON inventory_items(warehouse_id);
CREATE INDEX idx_invoice_lines_shipment ON invoice_lines(shipment_id);
CREATE INDEX idx_payments_customer ON payments(customer_id);
CREATE INDEX idx_carrier_services_carrier ON carrier_services(carrier_id);
CREATE INDEX idx_carrier_services_route ON carrier_services(route_id);
CREATE UNIQUE INDEX idx_customs_shipment ON customs_declarations(shipment_id);
