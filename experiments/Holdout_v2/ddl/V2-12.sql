CREATE TABLE power_plants (
    plant_id SERIAL PRIMARY KEY,
    plant_code VARCHAR(20) NOT NULL UNIQUE,
    plant_name VARCHAR(200) NOT NULL,
    plant_type VARCHAR(50) NOT NULL,
    capacity_mw NUMERIC(10,2) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    province VARCHAR(100) NOT NULL,
    commission_date DATE NOT NULL,
    operator_name VARCHAR(200),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE grid_segments (
    segment_id SERIAL PRIMARY KEY,
    segment_code VARCHAR(20) NOT NULL UNIQUE,
    segment_name VARCHAR(150) NOT NULL,
    segment_type VARCHAR(50) NOT NULL,
    voltage_kv NUMERIC(8,2) NOT NULL,
    length_km NUMERIC(10,2),
    region VARCHAR(100) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE substations (
    substation_id SERIAL PRIMARY KEY,
    substation_code VARCHAR(20) NOT NULL UNIQUE,
    substation_name VARCHAR(200) NOT NULL,
    segment_id INTEGER NOT NULL REFERENCES grid_segments(segment_id),
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    capacity_mva NUMERIC(10,2),
    voltage_primary_kv NUMERIC(8,2),
    voltage_secondary_kv NUMERIC(8,2),
    commission_date DATE,
    substation_status VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE transformers (
    transformer_id SERIAL PRIMARY KEY,
    transformer_code VARCHAR(20) NOT NULL UNIQUE,
    substation_id INTEGER NOT NULL REFERENCES substations(substation_id),
    transformer_type VARCHAR(50) NOT NULL,
    rated_capacity_mva NUMERIC(10,2) NOT NULL,
    primary_voltage_kv NUMERIC(8,2) NOT NULL,
    secondary_voltage_kv NUMERIC(8,2) NOT NULL,
    installation_date DATE NOT NULL,
    manufacturer VARCHAR(200),
    serial_number VARCHAR(100),
    transformer_status VARCHAR(50) NOT NULL
);

CREATE TABLE power_lines (
    line_id SERIAL PRIMARY KEY,
    line_code VARCHAR(20) NOT NULL UNIQUE,
    line_name VARCHAR(200) NOT NULL,
    from_substation_id INTEGER NOT NULL REFERENCES substations(substation_id),
    to_substation_id INTEGER NOT NULL REFERENCES substations(substation_id),
    line_type VARCHAR(50) NOT NULL,
    voltage_kv NUMERIC(8,2) NOT NULL,
    length_km NUMERIC(10,2) NOT NULL,
    conductor_type VARCHAR(50),
    commission_date DATE,
    line_status VARCHAR(50) NOT NULL
);

CREATE TABLE meters (
    meter_id SERIAL PRIMARY KEY,
    meter_number VARCHAR(30) NOT NULL UNIQUE,
    meter_type VARCHAR(50) NOT NULL,
    manufacturer VARCHAR(200),
    serial_number VARCHAR(100),
    installation_date DATE NOT NULL,
    calibration_date DATE,
    next_calibration_date DATE,
    meter_status VARCHAR(50) NOT NULL
);

CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    customer_number VARCHAR(30) NOT NULL UNIQUE,
    customer_type VARCHAR(20) NOT NULL,
    full_name VARCHAR(200),
    company_name VARCHAR(200),
    id_card_number VARCHAR(30),
    tax_id VARCHAR(50),
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100),
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    connection_date DATE NOT NULL,
    tariff_category VARCHAR(50) NOT NULL,
    customer_status VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE customer_connections (
    connection_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    meter_id INTEGER NOT NULL REFERENCES meters(meter_id),
    substation_id INTEGER NOT NULL REFERENCES substations(substation_id),
    connection_type VARCHAR(50) NOT NULL,
    contracted_power_kva NUMERIC(10,2) NOT NULL,
    connection_date DATE NOT NULL,
    connection_status VARCHAR(50) NOT NULL,
    UNIQUE(customer_id, meter_id)
);

CREATE TABLE meter_readings (
    reading_id BIGSERIAL PRIMARY KEY,
    meter_id INTEGER NOT NULL REFERENCES meters(meter_id),
    reader_id INTEGER NOT NULL REFERENCES field_readers(reader_id),
    reading_date DATE NOT NULL,
    reading_type VARCHAR(20) NOT NULL,
    previous_kwh NUMERIC(15,2) NOT NULL,
    current_kwh NUMERIC(15,2) NOT NULL,
    consumption_kwh NUMERIC(15,2) NOT NULL,
    power_factor NUMERIC(4,2),
    peak_demand_kw NUMERIC(10,2),
    reader_name VARCHAR(150),
    reading_status VARCHAR(50) NOT NULL,
    UNIQUE(meter_id, reading_date, reading_type)
);

CREATE TABLE electricity_bills (
    bill_id SERIAL PRIMARY KEY,
    bill_number VARCHAR(30) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    connection_id INTEGER NOT NULL REFERENCES customer_connections(connection_type),
    reading_id BIGINT NOT NULL REFERENCES meter_readings(reading_id),
    billing_month DATE NOT NULL,
    bill_date DATE NOT NULL,
    due_date DATE NOT NULL,
    energy_charge NUMERIC(15,2) NOT NULL,
    power_charge NUMERIC(12,2) DEFAULT 0,
    service_charge NUMERIC(12,2) DEFAULT 0,
    tax_amount NUMERIC(12,2) DEFAULT 0,
    total_amount NUMERIC(15,2) NOT NULL,
    paid_amount NUMERIC(15,2) DEFAULT 0,
    payment_status VARCHAR(50) NOT NULL,
    UNIQUE(customer_id, billing_month)
);

CREATE TABLE bill_payments (
    payment_id SERIAL PRIMARY KEY,
    payment_number VARCHAR(30) NOT NULL UNIQUE,
    bill_id INTEGER NOT NULL REFERENCES electricity_bills(bill_id),
    payment_date DATE NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    amount NUMERIC(15,2) NOT NULL,
    payment_channel VARCHAR(100),
    receipt_number VARCHAR(50),
    notes TEXT
);

CREATE TABLE outages (
    outage_id INTEGER NOT NULL,
    segment_id INTEGER NOT NULL REFERENCES grid_segments(segment_id),
    line_id INTEGER REFERENCES power_lines(line_id),
    outage_date TIMESTAMP NOT NULL,
    restoration_date TIMESTAMP,
    outage_type VARCHAR(50) NOT NULL,
    cause VARCHAR(200) NOT NULL,
    affected_customers INTEGER DEFAULT 0,
    outage_status VARCHAR(50) NOT NULL,
    reported_by VARCHAR(150),
    notes TEXT
);

CREATE TABLE maintenance_logs (
    log_id BIGSERIAL PRIMARY KEY,
    equipment_type VARCHAR(50) NOT NULL,
    equipment_id INTEGER NOT NULL,
    maintenance_date DATE NOT NULL,
    maintenance_type VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    performed_by INTEGER NOT NULL REFERENCES crews(crew_id),
    duration_hours NUMERIC(6,2),
    cost NUMERIC(12,2),
    result VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE load_forecasts (
    forecast_id INTEGER NOT NULL,
    segment_id INTEGER NOT NULL REFERENCES grid_segments(segment_name),
    forecast_date DATE NOT NULL,
    forecast_hour INTEGER NOT NULL,
    predicted_load_mw NUMERIC(10,2) NOT NULL,
    actual_load_mw NUMERIC(10,2),
    model_version VARCHAR(50),
    confidence_pct NUMERIC(5,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tariff_rates (
    tariff_id SERIAL PRIMARY KEY,
    tariff_code VARCHAR(20) NOT NULL UNIQUE,
    tariff_name VARCHAR(100) NOT NULL,
    customer_type VARCHAR(50) NOT NULL,
    rate_per_kwh NUMERIC(10,4) NOT NULL,
    base_charge NUMERIC(12,2) DEFAULT 0,
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE energy_audit_reports (
    report_id SERIAL PRIMARY KEY,
    plant_id INTEGER NOT NULL REFERENCES power_plants(plant_id),
    report_date DATE NOT NULL,
    auditor_name VARCHAR(150) NOT NULL,
    efficiency_score NUMERIC(5,2),
    total_generation_mwh NUMERIC(12,2),
    total_loss_mwh NUMERIC(12,2),
    recommendations TEXT,
    report_status VARCHAR(50) NOT NULL
);

CREATE INDEX idx_substations_segment ON substations(segment_id);
CREATE INDEX idx_transformers_substation ON transformers(substation_id);
CREATE INDEX idx_power_lines_from ON power_lines(from_substation_id);
CREATE INDEX idx_power_lines_to ON power_lines(to_substation_id);
CREATE INDEX idx_customer_connections_customer ON customer_connections(customer_id);
CREATE INDEX idx_customer_connections_meter ON customer_connections(meter_id);
CREATE INDEX idx_customer_connections_substation ON customer_connections(substation_id);
CREATE INDEX idx_meter_readings_meter ON meter_readings(meter_id);
CREATE INDEX idx_meter_readings_date ON meter_readings(reading_date);
CREATE INDEX idx_electricity_bills_customer ON electricity_bills(customer_id);
CREATE INDEX idx_electricity_bills_connection ON electricity_bills(connection_id);
CREATE INDEX idx_bill_payments_bill ON bill_payments(bill_id);
CREATE INDEX idx_maintenance_logs_type ON maintenance_logs(maintenance_type);
CREATE INDEX idx_maintenance_logs_type_dup ON maintenance_logs(maintenance_type);
CREATE INDEX idx_energy_audit_plant ON energy_audit_reports(plant_id);
CREATE INDEX idx_energy_audit_date ON energy_audit_reports(report_date);
