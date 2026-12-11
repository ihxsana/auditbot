CREATE TABLE clinic_branches (
    branch_id SERIAL PRIMARY KEY,
    branch_code VARCHAR(20) NOT NULL UNIQUE,
    branch_name VARCHAR(200) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    province VARCHAR(100) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100),
    operating_hours VARCHAR(200),
    manager_name VARCHAR(100),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE specializations (
    specialization_id SERIAL PRIMARY KEY,
    specialization_code VARCHAR(20) NOT NULL UNIQUE,
    specialization_name VARCHAR(150) NOT NULL,
    description TEXT
);

CREATE TABLE doctors (
    doctor_id SERIAL PRIMARY KEY,
    doctor_code VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    specialization_id INTEGER NOT NULL REFERENCES specializations(specialization_id),
    license_number VARCHAR(50) NOT NULL UNIQUE,
    education VARCHAR(200),
    phone VARCHAR(30),
    email VARCHAR(100),
    hire_date DATE NOT NULL,
    certification_body_id INTEGER REFERENCES certification_bodies(body_id),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE doctor_schedules (
    schedule_id SERIAL PRIMARY KEY,
    doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id),
    branch_id INTEGER NOT NULL REFERENCES clinic_branches(branch_id),
    day_of_week VARCHAR(20) NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    max_patients INTEGER DEFAULT 20,
    is_active BOOLEAN DEFAULT true,
    UNIQUE(doctor_id, branch_id, day_of_week, start_time)
);

CREATE TABLE patients (
    patient_id SERIAL PRIMARY KEY,
    patient_number VARCHAR(30) NOT NULL UNIQUE,
    id_card_number VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    birth_date DATE NOT NULL,
    gender VARCHAR(10) NOT NULL,
    blood_type VARCHAR(5),
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100),
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    emergency_contact_name VARCHAR(100),
    emergency_contact_phone VARCHAR(30),
    registration_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE insurance_providers (
    provider_id SERIAL PRIMARY KEY,
    provider_code VARCHAR(30) NOT NULL UNIQUE,
    provider_name VARCHAR(200) NOT NULL,
    contact_person VARCHAR(100),
    phone VARCHAR(30),
    email VARCHAR(100),
    coverage_type VARCHAR(100),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE patient_insurance (
    insurance_id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    provider_id INTEGER NOT NULL REFERENCES insurance_providers(provider_id),
    policy_number VARCHAR(50) NOT NULL UNIQUE,
    coverage_start DATE NOT NULL,
    coverage_end DATE NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE appointments (
    appointment_id SERIAL PRIMARY KEY,
    appointment_number VARCHAR(30) NOT NULL UNIQUE,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id),
    branch_id INTEGER NOT NULL REFERENCES clinic_branches(branch_id),
    referral_source_id INTEGER REFERENCES referral_sources(source_id),
    appointment_date DATE NOT NULL,
    appointment_time TIME NOT NULL,
    appointment_type VARCHAR(50) NOT NULL,
    complaint TEXT,
    appointment_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE medical_records (
    record_id SERIAL PRIMARY KEY,
    record_number VARCHAR(30) NOT NULL UNIQUE,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id),
    branch_id INTEGER NOT NULL REFERENCES clinic_branches(branch_id),
    appointment_id INTEGER REFERENCES appointments(appointment_id),
    visit_date DATE NOT NULL,
    chief_complaint TEXT NOT NULL,
    physical_examination TEXT,
    diagnosis TEXT NOT NULL,
    treatment_plan TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE diagnoses (
    diagnosis_id SERIAL PRIMARY KEY,
    icd10_code VARCHAR(10) NOT NULL UNIQUE,
    diagnosis_name VARCHAR(300) NOT NULL,
    category VARCHAR(100) NOT NULL,
    description TEXT
);

CREATE TABLE record_diagnoses (
    record_diagnosis_id SERIAL PRIMARY KEY,
    record_id INTEGER NOT NULL REFERENCES medical_records(record_id),
    diagnosis_id INTEGER NOT NULL REFERENCES diagnoses(diagnosis_id),
    diagnosis_type VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE medication_categories (
    category_id SERIAL PRIMARY KEY,
    category_code VARCHAR(20) NOT NULL UNIQUE,
    category_name VARCHAR(150) NOT NULL
);

CREATE TABLE medications (
    medication_id SERIAL PRIMARY KEY,
    medication_code VARCHAR(50) NOT NULL UNIQUE,
    category_id INTEGER NOT NULL REFERENCES medication_categories(category_id),
    generic_name VARCHAR(200) NOT NULL,
    brand_name VARCHAR(200),
    dosage_form VARCHAR(50) NOT NULL,
    strength VARCHAR(50),
    unit_price NUMERIC(12,2) NOT NULL,
    stock_quantity INTEGER DEFAULT 0,
    reorder_point INTEGER DEFAULT 10,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE prescriptions (
    prescription_id SERIAL PRIMARY KEY,
    prescription_number VARCHAR(30) NOT NULL UNIQUE,
    record_id INTEGER NOT NULL REFERENCES medical_records(record_id),
    doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id),
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    prescription_date DATE NOT NULL,
    prescription_status VARCHAR(50) NOT NULL,
    notes TEXT
);

CREATE TABLE prescription_items (
    prescription_item_id SERIAL PRIMARY KEY,
    prescription_id INTEGER NOT NULL REFERENCES prescriptions(prescription_id),
    medication_id INTEGER NOT NULL REFERENCES medications(medication_id),
    quantity INTEGER NOT NULL,
    dosage VARCHAR(100) NOT NULL,
    frequency VARCHAR(100) NOT NULL,
    duration_days INTEGER NOT NULL,
    instructions TEXT
);

CREATE TABLE lab_test_types (
    test_type_id SERIAL PRIMARY KEY,
    test_code VARCHAR(30) NOT NULL UNIQUE,
    test_name VARCHAR(200) NOT NULL,
    test_category VARCHAR(100) NOT NULL,
    specimen_type VARCHAR(100),
    test_price NUMERIC(12,2) NOT NULL,
    estimated_duration_hours INTEGER,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE lab_orders (
    lab_order_id SERIAL PRIMARY KEY,
    order_number VARCHAR(30) NOT NULL UNIQUE,
    record_id INTEGER NOT NULL REFERENCES medical_records(record_id),
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id),
    branch_id INTEGER NOT NULL REFERENCES clinic_branches(branch_id),
    order_date DATE NOT NULL,
    order_status VARCHAR(50) NOT NULL,
    specimen_collected_at TIMESTAMP,
    collected_by VARCHAR(100),
    notes TEXT
);

CREATE TABLE lab_order_items (
    lab_order_item_id SERIAL PRIMARY KEY,
    lab_order_id INTEGER NOT NULL REFERENCES lab_orders(lab_order_id),
    test_type_id INTEGER NOT NULL REFERENCES lab_test_types(test_type_id),
    item_status VARCHAR(50) NOT NULL,
    result_value VARCHAR(500),
    reference_range VARCHAR(200),
    unit VARCHAR(50),
    result_date TIMESTAMP,
    verified_by VARCHAR(100),
    notes TEXT
);

CREATE TABLE billing_invoices (
    invoice_id SERIAL PRIMARY KEY,
    invoice_number VARCHAR(30) NOT NULL UNIQUE,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    branch_id INTEGER NOT NULL REFERENCES clinic_branches(branch_id),
    appointment_id INTEGER REFERENCES appointments(appointment_id),
    invoice_date DATE NOT NULL,
    subtotal NUMERIC(15,2) NOT NULL,
    discount_amount NUMERIC(12,2) DEFAULT 0,
    tax_amount NUMERIC(12,2) DEFAULT 0,
    total_amount NUMERIC(15,2) NOT NULL,
    paid_amount NUMERIC(15,2) DEFAULT 0,
    insurance_coverage NUMERIC(12,2) DEFAULT 0,
    patient_responsibility NUMERIC(15,2) NOT NULL,
    payment_status VARCHAR(50) NOT NULL,
    due_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE invoice_items (
    invoice_item_id SERIAL PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES billing_invoices(invoice_id),
    item_type VARCHAR(50) NOT NULL,
    item_description VARCHAR(300) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL,
    line_total NUMERIC(12,2) NOT NULL,
    reference_id INTEGER
);

CREATE TABLE payments (
    payment_id SERIAL PRIMARY KEY,
    payment_number VARCHAR(30) NOT NULL UNIQUE,
    invoice_id INTEGER NOT NULL REFERENCES billing_invoices(invoice_id),
    payment_date DATE NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    payment_amount NUMERIC(15,2) NOT NULL,
    payment_reference VARCHAR(100),
    received_by VARCHAR(100),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE medication_inventory (
    inventory_id SERIAL PRIMARY KEY,
    branch_id INTEGER NOT NULL REFERENCES clinic_branches(branch_id),
    medication_id INTEGER NOT NULL REFERENCES medications(medication_id),
    quantity_on_hand INTEGER DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(branch_id, medication_id)
);

CREATE TABLE inventory_transactions (
    transaction_id SERIAL PRIMARY KEY,
    branch_id INTEGER NOT NULL REFERENCES clinic_branches(branch_id),
    medication_id INTEGER NOT NULL REFERENCES medications(medication_id),
    transaction_type VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    transaction_date DATE NOT NULL,
    reference_number VARCHAR(50),
    notes TEXT,
    created_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE treatment_rooms (
    room_id SERIAL PRIMARY KEY,
    branch_id INTEGER NOT NULL REFERENCES clinic_branches(branch_id),
    room_number VARCHAR(20) NOT NULL,
    room_type VARCHAR(50) NOT NULL,
    capacity INTEGER DEFAULT 1,
    equipment_list TEXT,
    is_available BOOLEAN DEFAULT true,
    UNIQUE(branch_id, room_number)
);

CREATE TABLE room_reservations (
    reservation_id SERIAL PRIMARY KEY,
    room_id INTEGER NOT NULL REFERENCES treatment_rooms(room_id),
    appointment_id INTEGER REFERENCES appointments(appointment_id),
    reservation_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    purpose VARCHAR(200),
    status VARCHAR(50) NOT NULL
);

CREATE TABLE medical_procedures (
    procedure_id SERIAL PRIMARY KEY,
    procedure_code VARCHAR(30) NOT NULL UNIQUE,
    procedure_name VARCHAR(200) NOT NULL,
    procedure_category VARCHAR(100) NOT NULL,
    base_price NUMERIC(12,2) NOT NULL,
    estimated_duration_minutes INTEGER,
    description TEXT,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE procedure_records (
    procedure_record_id SERIAL PRIMARY KEY,
    record_id INTEGER NOT NULL REFERENCES medical_records(record_id),
    procedure_id INTEGER NOT NULL REFERENCES medical_procedures(procedure_id),
    performed_date DATE NOT NULL,
    performed_by INTEGER NOT NULL REFERENCES doctors(doctor_id),
    room_id INTEGER REFERENCES treatment_rooms(room_id),
    procedure_notes TEXT,
    complications TEXT
);

CREATE TABLE staff (
    staff_id SERIAL,
    staff_code VARCHAR(30) NOT NULL UNIQUE,
    branch_id INTEGER NOT NULL REFERENCES clinic_branches(branch_id),
    full_name VARCHAR(150) NOT NULL,
    position VARCHAR(100) NOT NULL,
    phone VARCHAR(30),
    email VARCHAR(100),
    hire_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE nurse_assignments (
    assignment_id SERIAL PRIMARY KEY,
    appointment_id INTEGER NOT NULL REFERENCES appointments(appointment_id),
    staff_id INTEGER NOT NULL REFERENCES staff(staff_id),
    assignment_date DATE NOT NULL,
    notes TEXT
);

CREATE TABLE vital_signs (
    vital_sign_id SERIAL PRIMARY KEY,
    record_id INTEGER NOT NULL REFERENCES medical_records(record_id),
    measurement_time TIMESTAMP NOT NULL,
    blood_pressure_systolic INTEGER,
    blood_pressure_diastolic INTEGER,
    heart_rate INTEGER,
    temperature NUMERIC(4,1),
    respiratory_rate INTEGER,
    oxygen_saturation INTEGER,
    weight_kg NUMERIC(5,2),
    height_cm NUMERIC(5,1),
    measured_by VARCHAR(100)
);

CREATE TABLE allergies (
    allergy_id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    allergen VARCHAR(200) NOT NULL,
    allergy_type VARCHAR(50) NOT NULL,
    severity VARCHAR(50),
    reaction TEXT,
    noted_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE INDEX idx_doctors_specialization ON doctors(specialization_id);
CREATE INDEX idx_doctor_schedules_doctor ON doctor_schedules(doctor_id);
CREATE INDEX idx_doctor_schedules_branch ON doctor_schedules(branch_id);
CREATE INDEX idx_patient_insurance_patient ON patient_insurance(patient_id);
CREATE INDEX idx_appointments_patient ON appointments(patient_id);
CREATE INDEX idx_appointments_doctor ON appointments(doctor_id);
CREATE INDEX idx_appointments_branch ON appointments(branch_id);
CREATE INDEX idx_appointments_date ON appointments(appointment_date);
CREATE INDEX idx_appointments_date_alt ON appointments(appointment_date);
CREATE INDEX idx_medical_records_patient ON medical_records(patient_id);
CREATE INDEX idx_medical_records_patient_dup ON medical_records(patient_id);
CREATE INDEX idx_medical_records_doctor ON medical_records(doctor_id);
CREATE INDEX idx_record_diagnoses_record ON record_diagnoses(record_id);
CREATE INDEX idx_medications_category ON medications(category_id);
CREATE INDEX idx_prescriptions_record ON prescriptions(record_id);
CREATE INDEX idx_prescription_items_medication ON prescription_items(medication_id);
CREATE INDEX idx_lab_orders_patient ON lab_orders(patient_id);
CREATE INDEX idx_lab_order_items_test ON lab_order_items(test_type_id);
CREATE INDEX idx_billing_invoices_patient ON billing_invoices(patient_id);
CREATE INDEX idx_payments_invoice ON payments(invoice_id);
CREATE INDEX idx_medication_inventory_branch ON medication_inventory(branch_id);
CREATE INDEX idx_inventory_transactions_medication ON inventory_transactions(medication_id);
CREATE INDEX idx_treatment_rooms_branch ON treatment_rooms(branch_id);
CREATE INDEX idx_procedure_records_record ON procedure_records(record_id);
CREATE INDEX idx_vital_signs_record ON vital_signs(record_id);
CREATE INDEX idx_allergies_patient ON allergies(patient_id);
