CREATE TABLE terminals (
    terminal_id SERIAL PRIMARY KEY,
    terminal_code VARCHAR(20) NOT NULL UNIQUE,
    terminal_name VARCHAR(200) NOT NULL,
    location VARCHAR(200) NOT NULL,
    capacity_teu INTEGER NOT NULL,
    operator_name VARCHAR(200),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE berths (
    berth_id SERIAL PRIMARY KEY,
    terminal_id INTEGER NOT NULL REFERENCES terminals(terminal_id),
    berth_number VARCHAR(20) NOT NULL,
    berth_length_meters NUMERIC(8,2) NOT NULL,
    max_vessel_length_meters NUMERIC(8,2) NOT NULL,
    max_draft_meters NUMERIC(5,2) NOT NULL,
    is_available BOOLEAN DEFAULT true,
    UNIQUE(terminal_id, berth_number)
);

CREATE TABLE shipping_lines (
    line_id SERIAL PRIMARY KEY,
    line_code VARCHAR(30) NOT NULL UNIQUE,
    line_name VARCHAR(200) NOT NULL,
    country VARCHAR(3) NOT NULL,
    contact_person VARCHAR(100),
    phone VARCHAR(30),
    email VARCHAR(100),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE vessels (
    vessel_id SERIAL PRIMARY KEY,
    vessel_code VARCHAR(30) NOT NULL UNIQUE,
    line_id INTEGER NOT NULL REFERENCES shipping_lines(line_id),
    vessel_name VARCHAR(200) NOT NULL,
    imo_number VARCHAR(20) UNIQUE,
    vessel_type VARCHAR(50) NOT NULL,
    capacity_teu INTEGER NOT NULL,
    length_meters NUMERIC(8,2) NOT NULL,
    width_meters NUMERIC(8,2) NOT NULL,
    draft_meters NUMERIC(5,2) NOT NULL,
    flag_country VARCHAR(3) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE vessel_visits (
    visit_id SERIAL PRIMARY KEY,
    visit_number VARCHAR(30) NOT NULL UNIQUE,
    vessel_id INTEGER NOT NULL REFERENCES vessels(vessel_id),
    terminal_id INTEGER NOT NULL REFERENCES terminals(terminal_id),
    berth_id INTEGER REFERENCES berths(berth_id),
    voyage_number VARCHAR(50) NOT NULL,
    eta TIMESTAMP NOT NULL,
    ata TIMESTAMP,
    etd TIMESTAMP NOT NULL,
    atd TIMESTAMP,
    visit_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE container_types (
    type_id SERIAL PRIMARY KEY,
    type_code VARCHAR(20) NOT NULL UNIQUE,
    type_name VARCHAR(100) NOT NULL,
    size_feet INTEGER NOT NULL,
    teu_equivalent NUMERIC(3,1) NOT NULL,
    description TEXT
);

CREATE TABLE containers (
    container_id SERIAL PRIMARY KEY,
    container_number VARCHAR(20) NOT NULL UNIQUE,
    type_id INTEGER NOT NULL REFERENCES container_types(type_id),
    line_id INTEGER NOT NULL REFERENCES shipping_lines(line_id),
    iso_code VARCHAR(10),
    tare_weight_kg INTEGER NOT NULL,
    max_payload_kg INTEGER NOT NULL,
    manufacture_year INTEGER,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE cargo_manifests (
    manifest_id SERIAL PRIMARY KEY,
    manifest_number VARCHAR(30) NOT NULL UNIQUE,
    visit_id INTEGER NOT NULL REFERENCES vessel_visits(visit_id),
    manifest_type VARCHAR(20) NOT NULL,
    total_containers INTEGER DEFAULT 0,
    total_teu NUMERIC(10,1) DEFAULT 0,
    submitted_at TIMESTAMP NOT NULL,
    approved_at TIMESTAMP,
    manifest_status VARCHAR(50) NOT NULL
);

CREATE TABLE manifest_items (
    item_id SERIAL PRIMARY KEY,
    manifest_id INTEGER NOT NULL REFERENCES cargo_manifests(manifest_id),
    container_id INTEGER NOT NULL REFERENCES containers(container_id),
    bl_number VARCHAR(50) NOT NULL,
    shipper_name VARCHAR(200) NOT NULL,
    consignee_name VARCHAR(200) NOT NULL,
    port_of_loading VARCHAR(100) NOT NULL,
    port_of_discharge VARCHAR(100) NOT NULL,
    final_destination VARCHAR(100),
    cargo_description TEXT NOT NULL,
    gross_weight_kg INTEGER NOT NULL,
    is_dangerous_goods BOOLEAN DEFAULT false,
    seal_number VARCHAR(50),
    temperature_setting NUMERIC(5,2)
);

CREATE TABLE yard_blocks (
    block_id SERIAL PRIMARY KEY,
    terminal_id INTEGER NOT NULL REFERENCES terminals(terminal_id),
    block_code VARCHAR(20) NOT NULL,
    block_type VARCHAR(50) NOT NULL,
    total_slots INTEGER NOT NULL,
    UNIQUE(terminal_id, block_code)
);

CREATE TABLE yard_positions (
    position_id SERIAL PRIMARY KEY,
    block_id INTEGER NOT NULL REFERENCES yard_blocks(block_id),
    bay VARCHAR(10) NOT NULL,
    row VARCHAR(10) NOT NULL,
    tier VARCHAR(10) NOT NULL,
    is_occupied BOOLEAN DEFAULT false,
    UNIQUE(block_id, bay, row, tier)
);

CREATE TABLE container_movements (
    movement_id SERIAL PRIMARY KEY,
    container_id INTEGER NOT NULL REFERENCES containers(container_id),
    visit_id INTEGER REFERENCES vessel_visits(visit_id),
    movement_type VARCHAR(50) NOT NULL,
    from_position_id INTEGER REFERENCES yard_positions(position_id),
    to_position_id INTEGER REFERENCES yard_positions(position_id),
    movement_timestamp TIMESTAMP NOT NULL,
    equipment_type VARCHAR(50),
    operator_name VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE gate_transactions (
    transaction_id SERIAL PRIMARY KEY,
    transaction_number VARCHAR(30) NOT NULL UNIQUE,
    container_id INTEGER NOT NULL REFERENCES containers(container_id),
    transaction_type VARCHAR(20) NOT NULL,
    truck_number VARCHAR(30) NOT NULL,
    driver_name VARCHAR(100) NOT NULL,
    driver_license VARCHAR(50),
    gate_in_time TIMESTAMP,
    gate_out_time TIMESTAMP,
    seal_number VARCHAR(50),
    damage_noted TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE equipment_types (
    equipment_type_id SERIAL PRIMARY KEY,
    equipment_code VARCHAR(30) NOT NULL UNIQUE,
    equipment_name VARCHAR(150) NOT NULL,
    category VARCHAR(50) NOT NULL,
    capacity_kg INTEGER,
    description TEXT
);

CREATE TABLE equipment_units (
    equipment_id SERIAL PRIMARY KEY,
    equipment_type_id INTEGER NOT NULL REFERENCES equipment_types(equipment_type_id),
    terminal_id INTEGER NOT NULL REFERENCES terminals(terminal_id),
    unit_number VARCHAR(30) NOT NULL UNIQUE,
    manufacture_year INTEGER,
    last_maintenance_date DATE,
    next_maintenance_date DATE,
    equipment_status VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE dangerous_goods (
    dg_id SERIAL,
    un_number VARCHAR(10) NOT NULL UNIQUE,
    proper_shipping_name VARCHAR(300) NOT NULL,
    class_code VARCHAR(10) NOT NULL,
    packing_group VARCHAR(5),
    emergency_response TEXT
);

CREATE TABLE customs_declarations (
    declaration_id SERIAL PRIMARY KEY,
    declaration_number VARCHAR(50) NOT NULL UNIQUE,
    manifest_item_id INTEGER NOT NULL REFERENCES manifest_items(item_id),
    declaration_type VARCHAR(50) NOT NULL,
    declared_value_usd NUMERIC(15,2) NOT NULL,
    customs_duty NUMERIC(12,2) DEFAULT 0,
    tax_amount NUMERIC(12,2) DEFAULT 0,
    declaration_date DATE NOT NULL,
    clearance_date DATE,
    declaration_status VARCHAR(50) NOT NULL
);

CREATE TABLE billing_tariffs (
    tariff_id SERIAL PRIMARY KEY,
    tariff_code VARCHAR(30) NOT NULL UNIQUE,
    service_type VARCHAR(100) NOT NULL,
    unit_type VARCHAR(50) NOT NULL,
    rate_amount NUMERIC(12,2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'USD',
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE invoices (
    invoice_id SERIAL PRIMARY KEY,
    invoice_number VARCHAR(30) NOT NULL UNIQUE,
    line_id INTEGER NOT NULL REFERENCES shipping_lines(line_id),
    visit_id INTEGER REFERENCES vessel_visits(visit_id),
    invoice_date DATE NOT NULL,
    due_date DATE NOT NULL,
    subtotal NUMERIC(18,2) NOT NULL,
    tax_amount NUMERIC(15,2) DEFAULT 0,
    total_amount NUMERIC(18,2) NOT NULL,
    paid_amount NUMERIC(18,2) DEFAULT 0,
    payment_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE invoice_items (
    item_id SERIAL PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(invoice_id),
    tariff_id INTEGER NOT NULL REFERENCES billing_tariffs(tariff_id),
    description VARCHAR(300) NOT NULL,
    quantity NUMERIC(12,2) NOT NULL,
    unit_rate NUMERIC(12,2) NOT NULL,
    line_total NUMERIC(15,2) NOT NULL
);

CREATE TABLE reefer_monitoring (
    monitoring_id SERIAL PRIMARY KEY,
    container_id INTEGER NOT NULL REFERENCES containers(container_id),
    position_id INTEGER REFERENCES yard_positions(position_id),
    check_timestamp TIMESTAMP NOT NULL,
    temperature_actual NUMERIC(5,2) NOT NULL,
    temperature_setpoint NUMERIC(5,2) NOT NULL,
    humidity_pct NUMERIC(5,2),
    power_status VARCHAR(20) NOT NULL,
    alarm_status VARCHAR(50),
    checked_by VARCHAR(100)
);

CREATE TABLE stevedore_companies (
    company_id SERIAL PRIMARY KEY,
    company_code VARCHAR(30) NOT NULL UNIQUE,
    company_name VARCHAR(200) NOT NULL,
    contact_person VARCHAR(100),
    phone VARCHAR(30),
    email VARCHAR(100),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE work_orders (
    work_order_id SERIAL PRIMARY KEY,
    work_order_number VARCHAR(30) NOT NULL UNIQUE,
    visit_id INTEGER NOT NULL REFERENCES vessel_visits(visit_id),
    company_id INTEGER NOT NULL REFERENCES stevedore_companies(company_id),
    work_type VARCHAR(50) NOT NULL,
    scheduled_start TIMESTAMP NOT NULL,
    scheduled_end TIMESTAMP NOT NULL,
    actual_start TIMESTAMP,
    actual_end TIMESTAMP,
    crew_count INTEGER NOT NULL,
    work_status VARCHAR(50) NOT NULL
);

CREATE TABLE incident_reports (
    incident_id SERIAL,
    report_number VARCHAR(30) NOT NULL UNIQUE,
    terminal_id INTEGER NOT NULL REFERENCES terminals(terminal_id),
    incident_type VARCHAR(100) NOT NULL,
    incident_timestamp TIMESTAMP NOT NULL,
    location VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    severity VARCHAR(50) NOT NULL,
    reported_by VARCHAR(100) NOT NULL,
    investigation_notes TEXT,
    status VARCHAR(50) NOT NULL
);

CREATE INDEX idx_berths_terminal ON berths(terminal_id);
CREATE INDEX idx_vessels_line ON vessels(line_id);
CREATE INDEX idx_vessel_visits_vessel ON vessel_visits(vessel_id);
CREATE INDEX idx_vessel_visits_terminal ON vessel_visits(terminal_id);
CREATE INDEX idx_containers_type ON containers(type_id);
CREATE INDEX idx_containers_line ON containers(line_id);
CREATE INDEX idx_cargo_manifests_visit ON cargo_manifests(visit_id);
CREATE INDEX idx_manifest_items_manifest ON manifest_items(manifest_id);
CREATE INDEX idx_manifest_items_container ON manifest_items(container_id);
CREATE INDEX idx_yard_positions_block ON yard_positions(block_id);
CREATE INDEX idx_container_movements_container ON container_movements(container_id);
CREATE INDEX idx_gate_transactions_container ON gate_transactions(container_id);
CREATE INDEX idx_equipment_units_terminal ON equipment_units(terminal_id);
CREATE INDEX idx_invoices_line ON invoices(line_id);
CREATE INDEX idx_invoice_items_tariff ON invoice_items(tariff_id);
CREATE INDEX idx_work_orders_visit ON work_orders(visit_id);
