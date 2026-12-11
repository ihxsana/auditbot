CREATE TABLE property_groups (
    group_id SERIAL PRIMARY KEY,
    group_code VARCHAR(20) NOT NULL UNIQUE,
    group_name VARCHAR(200) NOT NULL,
    registration_number VARCHAR(50),
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE buildings (
    building_id SERIAL PRIMARY KEY,
    building_code VARCHAR(20) NOT NULL UNIQUE,
    group_id INTEGER NOT NULL REFERENCES property_groups(group_id),
    building_name VARCHAR(200) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    total_floors INTEGER NOT NULL,
    total_units INTEGER NOT NULL,
    year_built INTEGER,
    building_type VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE units (
    unit_id SERIAL PRIMARY KEY,
    unit_number VARCHAR(20) NOT NULL,
    building_id INTEGER NOT NULL REFERENCES buildings(building_id),
    floor_number INTEGER NOT NULL,
    unit_type VARCHAR(50) NOT NULL,
    area_sqm NUMERIC(8,2) NOT NULL,
    bedrooms INTEGER,
    bathrooms INTEGER,
    furnishing_status VARCHAR(50),
    unit_status VARCHAR(50) NOT NULL,
    UNIQUE(building_id, unit_number)
);

CREATE TABLE owners (
    owner_id SERIAL PRIMARY KEY,
    owner_code VARCHAR(20) NOT NULL UNIQUE,
    owner_type VARCHAR(20) NOT NULL,
    full_name VARCHAR(200),
    company_name VARCHAR(200),
    id_card_number VARCHAR(30),
    tax_id VARCHAR(50),
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100) NOT NULL,
    address TEXT NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE unit_ownership (
    ownership_id SERIAL PRIMARY KEY,
    unit_id INTEGER NOT NULL REFERENCES units(unit_id),
    owner_id INTEGER NOT NULL REFERENCES owners(owner_id),
    purchase_date DATE NOT NULL,
    purchase_price NUMERIC(18,2),
    certificate_number VARCHAR(50),
    ownership_status VARCHAR(50) NOT NULL,
    UNIQUE(unit_id, owner_id)
);

CREATE TABLE tenants (
    tenant_id SERIAL PRIMARY KEY,
    tenant_code VARCHAR(20) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    id_card_number VARCHAR(30) NOT NULL UNIQUE,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100),
    employer_name VARCHAR(200),
    monthly_income NUMERIC(15,2),
    emergency_contact VARCHAR(150),
    emergency_phone VARCHAR(30),
    registration_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE leases (
    lease_id SERIAL PRIMARY KEY,
    lease_number VARCHAR(30) NOT NULL UNIQUE,
    unit_id INTEGER NOT NULL REFERENCES units(unit_id),
    tenant_id INTEGER NOT NULL REFERENCES tenants(tenant_id),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    monthly_rent NUMERIC(15,2) NOT NULL,
    security_deposit NUMERIC(15,2) NOT NULL,
    lease_status VARCHAR(50) NOT NULL,
    signed_date DATE NOT NULL,
    notes TEXT
);

CREATE TABLE rent_invoices (
    invoice_id SERIAL PRIMARY KEY,
    invoice_number VARCHAR(30) NOT NULL UNIQUE,
    lease_id INTEGER NOT NULL REFERENCES leases(lease_id),
    invoice_month DATE NOT NULL,
    invoice_date DATE NOT NULL,
    due_date DATE NOT NULL,
    rent_amount NUMERIC(15,2) NOT NULL,
    utility_charges NUMERIC(12,2) DEFAULT 0,
    other_charges NUMERIC(12,2) DEFAULT 0,
    total_amount NUMERIC(15,2) NOT NULL,
    paid_amount NUMERIC(15,2) DEFAULT 0,
    payment_status VARCHAR(50) NOT NULL,
    UNIQUE(lease_id, invoice_month)
);

CREATE TABLE payments (
    payment_id SERIAL PRIMARY KEY,
    payment_number VARCHAR(30) NOT NULL UNIQUE,
    invoice_id INTEGER NOT NULL REFERENCES rent_invoices(invoice_id),
    payment_date DATE NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    amount NUMERIC(15,2) NOT NULL,
    payment_reference VARCHAR(100),
    received_by VARCHAR(100),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE service_requests (
    request_id SERIAL PRIMARY KEY,
    request_number VARCHAR(30) NOT NULL UNIQUE,
    unit_id INTEGER NOT NULL REFERENCES units(unit_id),
    tenant_id INTEGER NOT NULL REFERENCES tenants(tenant_id),
    request_date DATE NOT NULL,
    category VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    priority VARCHAR(20) NOT NULL,
    assigned_to VARCHAR(150),
    request_status VARCHAR(50) NOT NULL,
    resolved_date DATE,
    resolution_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE maintenance_schedules (
    schedule_id SERIAL PRIMARY KEY,
    building_id INTEGER NOT NULL REFERENCES buildings(building_id),
    maintenance_type VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    scheduled_date DATE NOT NULL,
    contractor_name VARCHAR(200),
    estimated_cost NUMERIC(12,2),
    actual_cost NUMERIC(12,2),
    schedule_status VARCHAR(50) NOT NULL,
    completed_date DATE,
    notes TEXT
);

CREATE TABLE common_areas (
    area_id SERIAL PRIMARY KEY,
    building_id INTEGER NOT NULL REFERENCES buildings(building_id),
    area_name VARCHAR(150) NOT NULL,
    area_type VARCHAR(50) NOT NULL,
    capacity INTEGER,
    floor_number INTEGER,
    is_available BOOLEAN DEFAULT true,
    UNIQUE(building_id, area_name)
);

CREATE TABLE area_bookings (
    booking_id SERIAL PRIMARY KEY,
    area_id INTEGER NOT NULL REFERENCES common_areas(area_id),
    tenant_id INTEGER NOT NULL REFERENCES tenants(tenant_id),
    booking_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    purpose VARCHAR(200),
    booking_status VARCHAR(50) NOT NULL,
    fee_charged NUMERIC(10,2) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE parking_spaces (
    space_id INTEGER NOT NULL,
    building_id INTEGER NOT NULL REFERENCES buildings(building_id),
    space_number VARCHAR(10) NOT NULL,
    space_type VARCHAR(50) NOT NULL,
    assigned_to_unit INTEGER REFERENCES units(unit_number),
    monthly_fee NUMERIC(10,2),
    is_available BOOLEAN DEFAULT true
);

CREATE TABLE utility_readings (
    reading_id BIGSERIAL PRIMARY KEY,
    unit_id INTEGER NOT NULL REFERENCES units(unit_id),
    reading_date DATE NOT NULL,
    meter_type VARCHAR(20) NOT NULL,
    previous_reading NUMERIC(12,2) NOT NULL,
    current_reading NUMERIC(12,2) NOT NULL,
    consumption NUMERIC(12,2) NOT NULL,
    rate_per_unit NUMERIC(10,4) NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    UNIQUE(unit_id, reading_date, meter_type)
);

CREATE TABLE building_inspections (
    inspection_id INTEGER NOT NULL,
    building_id INTEGER NOT NULL REFERENCES buildings(building_id),
    inspector_license INTEGER NOT NULL REFERENCES inspector_licenses(license_id),
    inspection_date DATE NOT NULL,
    inspector_name VARCHAR(150) NOT NULL,
    inspection_type VARCHAR(100) NOT NULL,
    fire_safety_result VARCHAR(50),
    structural_result VARCHAR(50),
    electrical_result VARCHAR(50),
    overall_result VARCHAR(50) NOT NULL,
    notes TEXT,
    next_inspection_date DATE
);

CREATE TABLE owner_communications (
    communication_id INTEGER NOT NULL,
    owner_id INTEGER NOT NULL REFERENCES owners(owner_id),
    communication_date DATE NOT NULL,
    channel VARCHAR(50) NOT NULL,
    subject VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    sent_by VARCHAR(150),
    response_required BOOLEAN DEFAULT false,
    responded_date DATE
);

CREATE INDEX idx_buildings_group ON buildings(group_id);
CREATE INDEX idx_units_building ON units(building_id);
CREATE INDEX idx_unit_ownership_unit ON unit_ownership(unit_id);
CREATE INDEX idx_unit_ownership_owner ON unit_ownership(owner_id);
CREATE INDEX idx_leases_unit ON leases(unit_id);
CREATE INDEX idx_leases_tenant ON leases(tenant_id);
CREATE INDEX idx_rent_invoices_lease ON rent_invoices(lease_id);
CREATE INDEX idx_payments_invoice ON payments(invoice_id);
CREATE INDEX idx_service_requests_unit ON service_requests(unit_id);
CREATE INDEX idx_service_requests_tenant ON service_requests(tenant_id);
CREATE INDEX idx_maintenance_schedules_building ON maintenance_schedules(building_id);
CREATE INDEX idx_common_areas_building ON common_areas(building_id);
CREATE INDEX idx_area_bookings_area ON area_bookings(area_id);
CREATE INDEX idx_area_bookings_tenant ON area_bookings(tenant_id);
CREATE INDEX idx_utility_readings_unit ON utility_readings(unit_id);
CREATE INDEX idx_utility_readings_unit_dup ON utility_readings(unit_id);
