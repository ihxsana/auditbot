CREATE TABLE warehouses (
    warehouse_id SERIAL PRIMARY KEY,
    warehouse_code VARCHAR(20) NOT NULL UNIQUE,
    warehouse_name VARCHAR(200) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    province VARCHAR(100) NOT NULL,
    capacity_cubic_m NUMERIC(12,2),
    manager_name VARCHAR(150),
    phone VARCHAR(30),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE suppliers (
    supplier_id SERIAL PRIMARY KEY,
    supplier_code VARCHAR(20) NOT NULL UNIQUE,
    supplier_name VARCHAR(200) NOT NULL,
    contact_person VARCHAR(150),
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100),
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    payment_terms_days INTEGER DEFAULT 30,
    rating_score NUMERIC(3,1),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE product_categories (
    category_id SERIAL PRIMARY KEY,
    category_code VARCHAR(20) NOT NULL UNIQUE,
    category_name VARCHAR(150) NOT NULL,
    description TEXT,
    parent_category_id INTEGER REFERENCES product_categories(category_id)
);

CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    sku VARCHAR(30) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    category_id INTEGER NOT NULL REFERENCES product_categories(category_id),
    unit_of_measure VARCHAR(20) NOT NULL,
    weight_kg NUMERIC(8,3),
    unit_cost NUMERIC(12,2) NOT NULL,
    reorder_level INTEGER DEFAULT 10,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE inventory (
    inventory_id SERIAL PRIMARY KEY,
    warehouse_id INTEGER NOT NULL REFERENCES warehouses(warehouse_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity_on_hand INTEGER DEFAULT 0,
    reserved_quantity INTEGER DEFAULT 0,
    last_counted_date DATE,
    UNIQUE(warehouse_id, product_id)
);

CREATE TABLE purchase_orders (
    purchase_order_id SERIAL PRIMARY KEY,
    po_number VARCHAR(30) NOT NULL UNIQUE,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id),
    warehouse_id INTEGER NOT NULL REFERENCES warehouses(warehouse_id),
    order_date DATE NOT NULL,
    expected_delivery_date DATE,
    total_amount NUMERIC(15,2) DEFAULT 0,
    currency_code VARCHAR(10) NOT NULL REFERENCES currency_codes(currency_code),
    po_status VARCHAR(50) NOT NULL,
    approved_by VARCHAR(150),
    approved_date DATE,
    notes TEXT
);

CREATE TABLE purchase_order_items (
    po_item_id SERIAL PRIMARY KEY,
    purchase_order_id INTEGER NOT NULL REFERENCES purchase_orders(purchase_order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity_ordered INTEGER NOT NULL,
    unit_cost NUMERIC(12,2) NOT NULL,
    line_total NUMERIC(15,2) NOT NULL,
    quantity_received INTEGER DEFAULT 0,
    received_date DATE
);

CREATE TABLE shipments (
    shipment_id SERIAL PRIMARY KEY,
    shipment_number VARCHAR(30) NOT NULL UNIQUE,
    purchase_order_id INTEGER NOT NULL REFERENCES purchase_orders(purchase_order_id),
    warehouse_id INTEGER NOT NULL REFERENCES warehouses(warehouse_id),
    provider_id INTEGER NOT NULL REFERENCES logistics_providers(provider_id),
    shipped_date DATE,
    expected_arrival_date DATE,
    actual_arrival_date DATE,
    tracking_number VARCHAR(50),
    shipment_status VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE shipment_items (
    shipment_item_id SERIAL PRIMARY KEY,
    shipment_id INTEGER NOT NULL REFERENCES shipments(shipment_id),
    po_item_id INTEGER NOT NULL REFERENCES purchase_order_items(po_item_id),
    quantity_shipped INTEGER NOT NULL,
    quantity_damaged INTEGER DEFAULT 0,
    batch_number VARCHAR(50),
    expiry_date DATE
);

CREATE TABLE delivery_routes (
    route_id SERIAL PRIMARY KEY,
    route_code VARCHAR(20) NOT NULL UNIQUE,
    route_name VARCHAR(150) NOT NULL,
    origin_warehouse_id INTEGER NOT NULL REFERENCES warehouses(warehouse_id),
    destination_city VARCHAR(100) NOT NULL,
    estimated_hours NUMERIC(5,1),
    distance_km NUMERIC(8,2),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE route_stops (
    stop_id SERIAL PRIMARY KEY,
    route_id INTEGER NOT NULL REFERENCES delivery_routes(route_id),
    stop_sequence INTEGER NOT NULL,
    stop_name VARCHAR(150) NOT NULL,
    stop_address TEXT NOT NULL,
    estimated_arrival_minutes INTEGER,
    UNIQUE(route_id, stop_sequence)
);

CREATE TABLE inventory_transactions (
    transaction_id BIGSERIAL PRIMARY KEY,
    warehouse_id INTEGER NOT NULL REFERENCES warehouses(warehouse_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    transaction_type VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    reference_number VARCHAR(50),
    transaction_date DATE NOT NULL,
    notes TEXT,
    created_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE supplier_contacts (
    contact_id SERIAL PRIMARY KEY,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id),
    contact_name VARCHAR(150) NOT NULL,
    position VARCHAR(100),
    phone VARCHAR(30),
    email VARCHAR(100),
    is_primary BOOLEAN DEFAULT false
);

CREATE TABLE quality_inspections (
    inspection_id SERIAL PRIMARY KEY,
    shipment_id INTEGER NOT NULL REFERENCES shipments(shipment_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    inspection_date DATE NOT NULL,
    inspector_name VARCHAR(150) NOT NULL,
    sample_size INTEGER NOT NULL,
    passed_quantity INTEGER NOT NULL,
    failed_quantity INTEGER NOT NULL,
    defect_type VARCHAR(100),
    inspection_result VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE stock_alerts (
    alert_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    alert_type VARCHAR(50) NOT NULL,
    current_quantity INTEGER NOT NULL,
    threshold_quantity INTEGER NOT NULL,
    alert_date DATE NOT NULL,
    acknowledged BOOLEAN DEFAULT false,
    acknowledged_by VARCHAR(100),
    acknowledged_date DATE
);

CREATE TABLE inventory_movement_summary (
    summary_id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(category_id),
    warehouse_id INTEGER NOT NULL REFERENCES warehouses(warehouse_id),
    summary_month DATE NOT NULL,
    total_inbound INTEGER DEFAULT 0,
    total_outbound INTEGER DEFAULT 0,
    avg_daily_stock NUMERIC(10,2),
    UNIQUE(product_id, warehouse_id, summary_month)
);

CREATE INDEX idx_inventory_product ON inventory(product_id);
CREATE INDEX idx_inventory_warehouse ON inventory(warehouse_id);
CREATE INDEX idx_purchase_order_items_po ON purchase_order_items(purchase_order_id);
CREATE INDEX idx_purchase_order_items_product ON purchase_order_items(product_id);
CREATE INDEX idx_shipments_po ON shipments(purchase_order_id);
CREATE INDEX idx_shipments_warehouse ON shipments(warehouse_id);
CREATE INDEX idx_shipment_items_shipment ON shipment_items(shipment_id);
CREATE INDEX idx_route_stops_route ON route_stops(route_id);
CREATE INDEX idx_inventory_transactions_product ON inventory_transactions(product_id);
CREATE INDEX idx_inventory_txn_product_dup ON inventory_transactions(product_id);
CREATE INDEX idx_supplier_contacts_supplier ON supplier_contacts(supplier_id);
CREATE INDEX idx_quality_inspections_shipment ON quality_inspections(shipment_id);
CREATE INDEX idx_quality_inspections_product ON quality_inspections(product_id);
