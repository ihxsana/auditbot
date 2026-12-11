CREATE TABLE departments (
    department_id SERIAL PRIMARY KEY,
    department_code VARCHAR(20) NOT NULL UNIQUE,
    department_name VARCHAR(150) NOT NULL,
    head_name VARCHAR(150),
    location VARCHAR(200),
    budget NUMERIC(18,2),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE job_grades (
    grade_id SERIAL PRIMARY KEY,
    grade_code VARCHAR(10) NOT NULL UNIQUE,
    grade_name VARCHAR(100) NOT NULL,
    min_salary NUMERIC(15,2) NOT NULL,
    max_salary NUMERIC(15,2) NOT NULL,
    description TEXT
);

CREATE TABLE positions (
    position_id SERIAL PRIMARY KEY,
    position_code VARCHAR(20) NOT NULL UNIQUE,
    position_title VARCHAR(200) NOT NULL,
    department_id INTEGER NOT NULL REFERENCES departments(department_id),
    grade_id INTEGER NOT NULL REFERENCES job_grades(grade_id),
    headcount_limit INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE employees (
    employee_id SERIAL PRIMARY KEY,
    employee_number VARCHAR(20) NOT NULL UNIQUE,
    id_card_number VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    birth_date DATE NOT NULL,
    gender VARCHAR(10) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    address TEXT NOT NULL,
    hire_date DATE NOT NULL,
    position_id INTEGER NOT NULL REFERENCES positions(position_id),
    department_id INTEGER NOT NULL REFERENCES departments(department_id),
    manager_id INTEGER REFERENCES employees(employee_id),
    employment_status VARCHAR(50) NOT NULL,
    termination_date DATE
);

CREATE TABLE employment_contracts (
    contract_id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    contract_type VARCHAR(50) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE,
    salary NUMERIC(15,2) NOT NULL,
    allowance_transport NUMERIC(12,2) DEFAULT 0,
    allowance_meal NUMERIC(12,2) DEFAULT 0,
    allowance_position NUMERIC(12,2) DEFAULT 0,
    contract_status VARCHAR(50) NOT NULL,
    signed_date DATE NOT NULL,
    notes TEXT
);

CREATE TABLE payroll_periods (
    period_id SERIAL PRIMARY KEY,
    period_code VARCHAR(20) NOT NULL UNIQUE,
    period_month INTEGER NOT NULL,
    period_year INTEGER NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    payment_date DATE NOT NULL,
    status VARCHAR(50) NOT NULL,
    UNIQUE(period_year, period_month)
);

CREATE TABLE payroll_entries (
    entry_id BIGSERIAL PRIMARY KEY,
    period_id INTEGER NOT NULL REFERENCES payroll_periods(period_id),
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    base_salary NUMERIC(15,2) NOT NULL,
    total_allowances NUMERIC(12,2) DEFAULT 0,
    overtime_pay NUMERIC(12,2) DEFAULT 0,
    bonus NUMERIC(12,2) DEFAULT 0,
    gross_pay NUMERIC(15,2) NOT NULL,
    tax_deduction NUMERIC(12,2) DEFAULT 0,
    insurance_deduction NUMERIC(12,2) DEFAULT 0,
    other_deductions NUMERIC(12,2) DEFAULT 0,
    net_pay NUMERIC(15,2) NOT NULL,
    UNIQUE(period_id, employee_id)
);

CREATE TABLE leave_types (
    leave_type_id SERIAL PRIMARY KEY,
    type_code VARCHAR(10) NOT NULL UNIQUE,
    type_name VARCHAR(100) NOT NULL,
    days_per_year INTEGER NOT NULL,
    is_paid BOOLEAN DEFAULT true,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE leave_requests (
    request_id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    leave_type_id INTEGER NOT NULL REFERENCES leave_types(leave_type_id),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    total_days NUMERIC(4,1) NOT NULL,
    reason TEXT,
    request_status VARCHAR(50) NOT NULL,
    approved_by INTEGER REFERENCES employees(employee_id),
    approved_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE attendance (
    attendance_id BIGSERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    attendance_date DATE NOT NULL,
    check_in_time TIME,
    check_out_time TIME,
    work_hours NUMERIC(4,2),
    overtime_hours NUMERIC(4,2) DEFAULT 0,
    attendance_status VARCHAR(50) NOT NULL,
    notes TEXT,
    UNIQUE(employee_id, attendance_date)
);

CREATE TABLE training_programs (
    program_id SERIAL PRIMARY KEY,
    program_code VARCHAR(20) NOT NULL UNIQUE,
    program_name VARCHAR(200) NOT NULL,
    trainer_name VARCHAR(150),
    training_type VARCHAR(50) NOT NULL,
    duration_hours INTEGER NOT NULL,
    max_participants INTEGER,
    cost_per_person NUMERIC(12,2),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE training_enrollments (
    enrollment_id SERIAL PRIMARY KEY,
    program_id INTEGER NOT NULL REFERENCES training_programs(program_id),
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    enrollment_date DATE NOT NULL,
    completion_date DATE,
    score NUMERIC(5,2),
    certification_number VARCHAR(50),
    status VARCHAR(50) NOT NULL,
    UNIQUE(program_id, employee_id)
);

CREATE TABLE performance_reviews (
    review_id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    review_period_start DATE NOT NULL,
    review_period_end DATE NOT NULL,
    reviewer_id INTEGER NOT NULL REFERENCES employees(employee_id),
    quality_score NUMERIC(3,1),
    productivity_score NUMERIC(3,1),
    teamwork_score NUMERIC(3,1),
    leadership_score NUMERIC(3,1),
    overall_score NUMERIC(3,1),
    review_result VARCHAR(50) NOT NULL,
    comments TEXT,
    review_date DATE NOT NULL
);

CREATE TABLE employee_benefits (
    benefit_id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    benefit_type VARCHAR(100) NOT NULL,
    provider_name VARCHAR(200),
    policy_number VARCHAR(50),
    coverage_start DATE NOT NULL,
    coverage_end DATE,
    monthly_premium NUMERIC(12,2),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE disciplinary_actions (
    action_id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    action_date DATE NOT NULL,
    violation_type VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    action_taken VARCHAR(100) NOT NULL,
    issued_by INTEGER NOT NULL REFERENCES employees(employee_id),
    acknowledged_date DATE,
    notes TEXT
);

CREATE TABLE employee_documents (
    document_id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    document_type VARCHAR(100) NOT NULL,
    document_number VARCHAR(100),
    file_path VARCHAR(500),
    issue_date DATE,
    expiry_date DATE,
    uploaded_date DATE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notes TEXT
);

CREATE INDEX idx_employees_department ON employees(department_id);
CREATE INDEX idx_employees_position ON employees(position_id);
CREATE INDEX idx_employees_manager ON employees(manager_id);
CREATE INDEX idx_positions_department ON positions(department_id);
CREATE INDEX idx_positions_grade ON positions(grade_id);
CREATE INDEX idx_employment_contracts_employee ON employment_contracts(employee_id);
CREATE INDEX idx_payroll_entries_period ON payroll_entries(period_id);
CREATE INDEX idx_payroll_entries_employee ON payroll_entries(employee_id);
CREATE INDEX idx_leave_requests_employee ON leave_requests(employee_id);
CREATE INDEX idx_leave_requests_type ON leave_requests(leave_type_id);
CREATE INDEX idx_attendance_employee ON attendance(employee_id);
CREATE INDEX idx_attendance_date ON attendance(attendance_date);
CREATE INDEX idx_training_enrollments_program ON training_enrollments(program_id);
CREATE INDEX idx_training_enrollments_employee ON training_enrollments(employee_id);
CREATE INDEX idx_performance_reviews_employee ON performance_reviews(employee_id);
CREATE INDEX idx_performance_reviews_reviewer ON performance_reviews(reviewer_id);
CREATE INDEX idx_employee_benefits_employee ON employee_benefits(employee_id);
CREATE INDEX idx_disciplinary_actions_employee ON disciplinary_actions(employee_id);
CREATE INDEX idx_employee_documents_employee ON employee_documents(employee_id);
