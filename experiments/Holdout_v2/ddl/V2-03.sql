CREATE TABLE factories (
    factory_id SERIAL PRIMARY KEY,
    factory_code VARCHAR(10) NOT NULL UNIQUE,
    factory_name VARCHAR(200) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    country VARCHAR(3) NOT NULL,
    production_capacity_units INTEGER,
    manager_name VARCHAR(100),
    established_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE production_lines (
    line_id SERIAL PRIMARY KEY,
    factory_id INTEGER NOT NULL REFERENCES factories(factory_id),
    line_code VARCHAR(20) NOT NULL,
    line_name VARCHAR(150) NOT NULL,
    production_type VARCHAR(100) NOT NULL,
    capacity_per_hour INTEGER NOT NULL,
    status VARCHAR(50) NOT NULL,
    UNIQUE(factory_id, line_code)
);

CREATE TABLE material_categories (
    category_id SERIAL PRIMARY KEY,
    category_code VARCHAR(20) NOT NULL UNIQUE,
    category_name VARCHAR(150) NOT NULL,
    description TEXT
);

CREATE TABLE raw_materials (
    material_id SERIAL PRIMARY KEY,
    material_code VARCHAR(50) NOT NULL UNIQUE,
    category_id INTEGER NOT NULL REFERENCES material_categories(category_id),
    material_name VARCHAR(200) NOT NULL,
    specification TEXT,
    unit_of_measure VARCHAR(20) NOT NULL,
    standard_cost NUMERIC(12,2),
    reorder_point INTEGER,
    lead_time_days INTEGER,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE suppliers (
    supplier_id SERIAL PRIMARY KEY,
    supplier_code VARCHAR(30) NOT NULL UNIQUE,
    supplier_name VARCHAR(200) NOT NULL,
    tax_id VARCHAR(50),
    country_id INTEGER NOT NULL REFERENCES countries(country_id),
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    country VARCHAR(3) NOT NULL,
    contact_person VARCHAR(100),
    phone VARCHAR(30),
    email VARCHAR(100),
    rating_id INTEGER REFERENCES supplier_ratings(rating_id),
    payment_terms_days INTEGER DEFAULT 30,
    rating NUMERIC(3,2),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE purchase_orders (
    po_id SERIAL PRIMARY KEY,
    po_number VARCHAR(30) NOT NULL UNIQUE,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id),
    factory_id INTEGER NOT NULL REFERENCES factories(factory_id),
    currency_id INTEGER NOT NULL REFERENCES currencies(currency_id),
    po_date DATE NOT NULL,
    expected_delivery_date DATE NOT NULL,
    total_amount NUMERIC(15,2) NOT NULL,
    tax_amount NUMERIC(12,2) DEFAULT 0,
    grand_total NUMERIC(15,2) NOT NULL,
    po_status VARCHAR(50) NOT NULL,
    approved_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE po_items (
    po_item_id SERIAL PRIMARY KEY,
    po_id INTEGER NOT NULL REFERENCES purchase_orders(po_id),
    material_id INTEGER NOT NULL REFERENCES raw_materials(material_id),
    line_number INTEGER NOT NULL,
    quantity NUMERIC(12,2) NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL,
    line_total NUMERIC(15,2) NOT NULL,
    received_quantity NUMERIC(12,2) DEFAULT 0,
    UNIQUE(po_id, line_number)
);

CREATE TABLE goods_receipts (
    receipt_id SERIAL PRIMARY KEY,
    receipt_number VARCHAR(30) NOT NULL UNIQUE,
    po_id INTEGER NOT NULL REFERENCES purchase_orders(po_id),
    factory_id INTEGER NOT NULL REFERENCES factories(factory_id),
    receipt_date DATE NOT NULL,
    received_by VARCHAR(100) NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE receipt_items (
    receipt_item_id SERIAL PRIMARY KEY,
    receipt_id INTEGER NOT NULL REFERENCES goods_receipts(receipt_id),
    po_item_id INTEGER NOT NULL REFERENCES po_items(po_item_id),
    material_id INTEGER NOT NULL REFERENCES raw_materials(material_id),
    quantity_received NUMERIC(12,2) NOT NULL,
    quantity_rejected NUMERIC(12,2) DEFAULT 0,
    rejection_reason TEXT,
    batch_number VARCHAR(50),
    expiry_date DATE
);

CREATE TABLE inventory_locations (
    location_id SERIAL PRIMARY KEY,
    factory_id INTEGER NOT NULL REFERENCES factories(factory_id),
    location_code VARCHAR(30) NOT NULL,
    location_name VARCHAR(150) NOT NULL,
    location_type VARCHAR(50) NOT NULL,
    capacity_units INTEGER,
    UNIQUE(factory_id, location_code)
);

CREATE TABLE inventory_stocks (
    stock_id SERIAL PRIMARY KEY,
    location_id INTEGER NOT NULL REFERENCES inventory_locations(location_id),
    material_id INTEGER NOT NULL REFERENCES raw_materials(material_id),
    quantity_on_hand NUMERIC(12,2) DEFAULT 0,
    quantity_reserved NUMERIC(12,2) DEFAULT 0,
    quantity_available NUMERIC(12,2) DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(location_id, material_id)
);

CREATE TABLE product_models (
    model_id SERIAL PRIMARY KEY,
    model_code VARCHAR(50) NOT NULL UNIQUE,
    model_name VARCHAR(200) NOT NULL,
    product_category VARCHAR(100) NOT NULL,
    engine_type VARCHAR(100),
    transmission_type VARCHAR(50),
    fuel_type VARCHAR(50),
    seating_capacity INTEGER,
    base_price NUMERIC(15,2),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE bom_headers (
    bom_id SERIAL PRIMARY KEY,
    model_id INTEGER NOT NULL REFERENCES product_models(model_id),
    bom_version INTEGER NOT NULL,
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_active BOOLEAN DEFAULT true,
    UNIQUE(model_id, bom_version)
);

CREATE TABLE bom_items (
    bom_item_id SERIAL PRIMARY KEY,
    bom_id INTEGER NOT NULL REFERENCES bom_headers(bom_id),
    material_id INTEGER NOT NULL REFERENCES raw_materials(material_id),
    quantity_required NUMERIC(12,4) NOT NULL,
    scrap_percentage NUMERIC(5,2) DEFAULT 0,
    is_critical BOOLEAN DEFAULT false
);

CREATE TABLE production_orders (
    order_id SERIAL PRIMARY KEY,
    order_number VARCHAR(30) NOT NULL UNIQUE,
    model_id INTEGER NOT NULL REFERENCES product_models(model_id),
    line_id INTEGER NOT NULL REFERENCES production_lines(line_id),
    bom_id INTEGER NOT NULL REFERENCES bom_headers(bom_id),
    planned_quantity INTEGER NOT NULL,
    produced_quantity INTEGER DEFAULT 0,
    rejected_quantity INTEGER DEFAULT 0,
    planned_start_date DATE NOT NULL,
    planned_end_date DATE NOT NULL,
    actual_start_date DATE,
    actual_end_date DATE,
    order_status VARCHAR(50) NOT NULL,
    priority INTEGER DEFAULT 5,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE material_requisitions (
    requisition_id SERIAL PRIMARY KEY,
    requisition_number VARCHAR(30) NOT NULL UNIQUE,
    production_order_id INTEGER NOT NULL REFERENCES production_orders(order_id),
    requisition_date DATE NOT NULL,
    requested_by VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL,
    issued_date DATE,
    issued_by VARCHAR(100)
);

CREATE TABLE requisition_items (
    requisition_item_id SERIAL PRIMARY KEY,
    requisition_id INTEGER NOT NULL REFERENCES material_requisitions(requisition_id),
    material_id INTEGER NOT NULL REFERENCES raw_materials(material_id),
    quantity_requested NUMERIC(12,2) NOT NULL,
    quantity_issued NUMERIC(12,2) DEFAULT 0,
    location_id INTEGER REFERENCES inventory_locations(location_id)
);

CREATE TABLE production_outputs (
    output_id SERIAL PRIMARY KEY,
    production_order_id INTEGER NOT NULL REFERENCES production_orders(order_id),
    output_date DATE NOT NULL,
    shift VARCHAR(20) NOT NULL,
    quantity_produced INTEGER NOT NULL,
    quantity_rejected INTEGER DEFAULT 0,
    recorded_by VARCHAR(100) NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE quality_inspections (
    inspection_id SERIAL PRIMARY KEY,
    inspection_number VARCHAR(30) NOT NULL UNIQUE,
    production_order_id INTEGER NOT NULL REFERENCES production_orders(order_id),
    inspection_date DATE NOT NULL,
    inspector_name VARCHAR(100) NOT NULL,
    sample_size INTEGER NOT NULL,
    passed_count INTEGER NOT NULL,
    failed_count INTEGER NOT NULL,
    inspection_result VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE defect_types (
    defect_id SERIAL PRIMARY KEY,
    defect_code VARCHAR(20) NOT NULL UNIQUE,
    defect_name VARCHAR(150) NOT NULL,
    severity VARCHAR(50) NOT NULL,
    description TEXT
);

CREATE TABLE quality_defects (
    defect_record_id SERIAL PRIMARY KEY,
    inspection_id INTEGER NOT NULL REFERENCES quality_inspections(inspection_id),
    defect_id INTEGER NOT NULL REFERENCES defect_types(defect_id),
    defect_count INTEGER NOT NULL,
    root_cause TEXT,
    corrective_action TEXT
);

CREATE TABLE finished_goods (
    fg_id SERIAL PRIMARY KEY,
    production_order_id INTEGER NOT NULL REFERENCES production_orders(order_id),
    serial_number VARCHAR(50) NOT NULL UNIQUE,
    model_id INTEGER NOT NULL REFERENCES product_models(model_id),
    production_date DATE NOT NULL,
    quality_status VARCHAR(50) NOT NULL,
    location_id INTEGER REFERENCES inventory_locations(location_id),
    sale_status VARCHAR(50) DEFAULT 'available',
    sold_date DATE
);

CREATE TABLE machine_maintenance (
    maintenance_id SERIAL PRIMARY KEY,
    line_id INTEGER NOT NULL REFERENCES production_lines(line_id),
    maintenance_type VARCHAR(50) NOT NULL,
    scheduled_date DATE NOT NULL,
    actual_date DATE,
    duration_hours NUMERIC(5,2),
    technician_name VARCHAR(100),
    maintenance_cost NUMERIC(12,2),
    status VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE downtime_logs (
    downtime_id SERIAL,
    line_id INTEGER NOT NULL REFERENCES production_lines(line_id),
    downtime_start TIMESTAMP NOT NULL,
    downtime_end TIMESTAMP,
    duration_minutes INTEGER,
    reason_category VARCHAR(100) NOT NULL,
    reason_detail TEXT,
    recorded_by VARCHAR(100) NOT NULL
);

CREATE TABLE shift_schedules (
    schedule_id SERIAL PRIMARY KEY,
    factory_id INTEGER NOT NULL REFERENCES factories(factory_id),
    shift_name VARCHAR(50) NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    is_active BOOLEAN DEFAULT true,
    UNIQUE(factory_id, shift_name)
);

CREATE TABLE labor_assignments (
    assignment_id SERIAL PRIMARY KEY,
    line_id INTEGER NOT NULL REFERENCES production_lines(line_id),
    shift_id INTEGER NOT NULL REFERENCES shift_schedules(schedule_id),
    shift_name VARCHAR(50) NOT NULL,
    assignment_date DATE NOT NULL,
    worker_count INTEGER NOT NULL,
    supervisor_name VARCHAR(100),
    UNIQUE(line_id, shift_name, assignment_date)
);

CREATE TABLE cost_centers (
    cost_center_id SERIAL PRIMARY KEY,
    cost_center_code VARCHAR(30) NOT NULL UNIQUE,
    cost_center_name VARCHAR(150) NOT NULL,
    factory_id INTEGER NOT NULL REFERENCES factories(factory_id),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE production_costs (
    cost_id SERIAL PRIMARY KEY,
    production_order_id INTEGER NOT NULL REFERENCES production_orders(order_id),
    cost_center_id INTEGER NOT NULL REFERENCES cost_centers(cost_center_id),
    cost_category VARCHAR(100) NOT NULL,
    cost_amount NUMERIC(15,2) NOT NULL,
    cost_date DATE NOT NULL,
    notes TEXT
);

CREATE INDEX idx_production_lines_factory ON production_lines(factory_id);
CREATE INDEX idx_raw_materials_category ON raw_materials(category_id);
CREATE INDEX idx_po_supplier ON purchase_orders(supplier_id);
CREATE INDEX idx_po_factory ON purchase_orders(factory_id);
CREATE INDEX idx_po_items_material ON po_items(material_id);
CREATE INDEX idx_goods_receipts_po ON goods_receipts(po_id);
CREATE INDEX idx_receipt_items_material ON receipt_items(material_id);
CREATE INDEX idx_inventory_stocks_material ON inventory_stocks(material_id);
CREATE INDEX idx_bom_items_material ON bom_items(material_id);
CREATE INDEX idx_production_orders_model ON production_orders(model_id);
CREATE INDEX idx_production_orders_line ON production_orders(line_id);
CREATE INDEX idx_material_requisitions_po ON material_requisitions(production_order_id);
CREATE INDEX idx_production_outputs_po ON production_outputs(production_order_id);
CREATE INDEX idx_quality_inspections_po ON quality_inspections(production_order_id);
CREATE INDEX idx_finished_goods_model ON finished_goods(model_id);
CREATE INDEX idx_machine_maintenance_line ON machine_maintenance(line_id);
CREATE INDEX idx_downtime_logs_line ON downtime_logs(line_id);
CREATE INDEX idx_downtime_logs_line_alt ON downtime_logs(line_id);
