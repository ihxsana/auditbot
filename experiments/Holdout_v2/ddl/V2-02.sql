CREATE TABLE branches (
    branch_id SERIAL PRIMARY KEY,
    branch_code VARCHAR(10) NOT NULL UNIQUE,
    branch_name VARCHAR(150) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    province VARCHAR(100) NOT NULL,
    phone VARCHAR(30),
    manager_name VARCHAR(100),
    opened_date DATE NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE employees (
    employee_id SERIAL PRIMARY KEY,
    employee_number VARCHAR(20) NOT NULL UNIQUE,
    branch_id INTEGER NOT NULL REFERENCES branches(branch_id),
    full_name VARCHAR(150) NOT NULL,
    id_card_number VARCHAR(30) NOT NULL UNIQUE,
    position VARCHAR(100) NOT NULL,
    hire_date DATE NOT NULL,
    salary NUMERIC(15,2),
    phone VARCHAR(30),
    email VARCHAR(100),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE members (
    member_id SERIAL PRIMARY KEY,
    member_number VARCHAR(20) NOT NULL UNIQUE,
    branch_id INTEGER NOT NULL REFERENCES branches(branch_id),
    full_name VARCHAR(150) NOT NULL,
    id_card_number VARCHAR(30) NOT NULL UNIQUE,
    birth_date DATE NOT NULL,
    gender VARCHAR(10),
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    phone VARCHAR(30),
    email VARCHAR(100),
    occupation VARCHAR(100),
    monthly_income NUMERIC(15,2),
    join_date DATE NOT NULL,
    membership_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE savings_products (
    product_id SERIAL PRIMARY KEY,
    product_code VARCHAR(20) NOT NULL UNIQUE,
    product_name VARCHAR(150) NOT NULL,
    description TEXT,
    min_balance NUMERIC(15,2) DEFAULT 0,
    interest_rate NUMERIC(5,2) NOT NULL,
    admin_fee_monthly NUMERIC(10,2) DEFAULT 0,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE savings_accounts (
    account_id SERIAL PRIMARY KEY,
    account_number VARCHAR(30) NOT NULL UNIQUE,
    member_id INTEGER NOT NULL REFERENCES members(member_id),
    product_id INTEGER NOT NULL REFERENCES savings_products(product_id),
    branch_id INTEGER NOT NULL REFERENCES branches(branch_id),
    opened_date DATE NOT NULL,
    current_balance NUMERIC(15,2) DEFAULT 0,
    last_transaction_date DATE,
    account_status VARCHAR(50) NOT NULL,
    closed_date DATE
);

CREATE TABLE loan_products (
    product_id SERIAL PRIMARY KEY,
    product_code VARCHAR(20) NOT NULL UNIQUE,
    product_name VARCHAR(150) NOT NULL,
    description TEXT,
    min_amount NUMERIC(15,2) NOT NULL,
    max_amount NUMERIC(15,2) NOT NULL,
    interest_rate NUMERIC(5,2) NOT NULL,
    admin_fee_pct NUMERIC(5,2) DEFAULT 0,
    max_term_months INTEGER NOT NULL,
    collateral_required BOOLEAN DEFAULT false,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE loan_applications (
    application_id SERIAL PRIMARY KEY,
    application_number VARCHAR(30) NOT NULL UNIQUE,
    member_id INTEGER NOT NULL REFERENCES members(member_id),
    product_id INTEGER NOT NULL REFERENCES loan_products(product_id),
    branch_id INTEGER NOT NULL REFERENCES branches(branch_id),
    requested_amount NUMERIC(15,2) NOT NULL,
    requested_term_months INTEGER NOT NULL,
    purpose TEXT NOT NULL,
    collateral_description TEXT,
    collateral_value NUMERIC(15,2),
    application_date DATE NOT NULL,
    application_status VARCHAR(50) NOT NULL,
    reviewed_by INTEGER REFERENCES employees(employee_id),
    review_date DATE,
    review_notes TEXT,
    approved_amount NUMERIC(15,2),
    approved_term_months INTEGER,
    approved_rate NUMERIC(5,2)
);

CREATE TABLE loans (
    loan_id SERIAL PRIMARY KEY,
    loan_number VARCHAR(30) NOT NULL UNIQUE,
    application_id INTEGER NOT NULL REFERENCES loan_applications(application_id),
    member_id INTEGER NOT NULL REFERENCES members(member_id),
    product_id INTEGER NOT NULL REFERENCES loan_products(product_id),
    branch_id INTEGER NOT NULL REFERENCES branches(branch_id),
    principal_amount NUMERIC(15,2) NOT NULL,
    interest_rate NUMERIC(5,2) NOT NULL,
    admin_fee NUMERIC(12,2) DEFAULT 0,
    term_months INTEGER NOT NULL,
    monthly_installment NUMERIC(12,2) NOT NULL,
    disbursement_date DATE NOT NULL,
    first_due_date DATE NOT NULL,
    maturity_date DATE NOT NULL,
    outstanding_principal NUMERIC(15,2) NOT NULL,
    outstanding_interest NUMERIC(15,2) DEFAULT 0,
    total_paid NUMERIC(15,2) DEFAULT 0,
    loan_status VARCHAR(50) NOT NULL,
    closed_date DATE
);

CREATE TABLE transactions (
    transaction_id BIGSERIAL PRIMARY KEY,
    transaction_number VARCHAR(30) NOT NULL UNIQUE,
    branch_id INTEGER NOT NULL REFERENCES branches(branch_id),
    transaction_date DATE NOT NULL,
    transaction_time TIME NOT NULL,
    transaction_type VARCHAR(50) NOT NULL,
    account_id INTEGER REFERENCES savings_accounts(account_id),
    loan_id INTEGER REFERENCES loans(loan_id),
    amount NUMERIC(15,2) NOT NULL,
    balance_after NUMERIC(15,2),
    description TEXT,
    processed_by INTEGER NOT NULL REFERENCES employees(employee_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE loan_installments (
    installment_id SERIAL PRIMARY KEY,
    loan_id INTEGER NOT NULL REFERENCES loans(loan_id),
    installment_number INTEGER NOT NULL,
    due_date DATE NOT NULL,
    principal_amount NUMERIC(12,2) NOT NULL,
    interest_amount NUMERIC(12,2) NOT NULL,
    penalty_amount NUMERIC(12,2) DEFAULT 0,
    total_amount NUMERIC(12,2) NOT NULL,
    paid_date DATE,
    paid_amount NUMERIC(12,2) DEFAULT 0,
    payment_status VARCHAR(50) NOT NULL,
    UNIQUE(loan_id, installment_number)
);

CREATE TABLE collateral_items (
    collateral_id SERIAL PRIMARY KEY,
    loan_id INTEGER NOT NULL REFERENCES loans(loan_id),
    collateral_type VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    estimated_value NUMERIC(15,2) NOT NULL,
    ownership_document VARCHAR(100),
    valuation_date DATE,
    is_returned BOOLEAN DEFAULT false,
    return_date DATE
);

CREATE TABLE interest_postings (
    posting_id SERIAL PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES savings_accounts(account_id),
    posting_date DATE NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    average_balance NUMERIC(15,2) NOT NULL,
    interest_rate NUMERIC(5,2) NOT NULL,
    interest_amount NUMERIC(12,2) NOT NULL,
    tax_amount NUMERIC(12,2) DEFAULT 0,
    net_interest NUMERIC(12,2) NOT NULL,
    posted_by INTEGER NOT NULL REFERENCES employees(employee_id)
);

CREATE TABLE audit_logs (
    log_id BIGSERIAL,
    log_timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_id INTEGER,
    action_type VARCHAR(50) NOT NULL,
    table_name VARCHAR(100),
    record_id INTEGER,
    old_values JSONB,
    new_values JSONB,
    ip_address VARCHAR(50)
);

CREATE TABLE branch_performance (
    performance_id SERIAL PRIMARY KEY,
    branch_id INTEGER NOT NULL REFERENCES branches(branch_id),
    report_year INTEGER NOT NULL,
    report_month INTEGER NOT NULL,
    total_members INTEGER DEFAULT 0,
    new_members INTEGER DEFAULT 0,
    total_savings NUMERIC(18,2) DEFAULT 0,
    total_loans NUMERIC(18,2) DEFAULT 0,
    total_loan_disbursed NUMERIC(18,2) DEFAULT 0,
    total_loan_collected NUMERIC(18,2) DEFAULT 0,
    non_performing_loans NUMERIC(18,2) DEFAULT 0,
    UNIQUE(branch_id, report_year, report_month)
);

CREATE TABLE member_shares (
    share_id SERIAL PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(member_id),
    share_type VARCHAR(50) NOT NULL,
    share_quantity INTEGER NOT NULL,
    share_value_per_unit NUMERIC(12,2) NOT NULL,
    total_value NUMERIC(15,2) NOT NULL,
    purchase_date DATE NOT NULL,
    certificate_number VARCHAR(50) UNIQUE
);

CREATE TABLE loan_restructuring (
    restructure_id SERIAL PRIMARY KEY,
    loan_id INTEGER NOT NULL REFERENCES loans(loan_id),
    restructure_date DATE NOT NULL,
    reason TEXT NOT NULL,
    old_monthly_installment NUMERIC(12,2) NOT NULL,
    new_monthly_installment NUMERIC(12,2) NOT NULL,
    old_maturity_date DATE NOT NULL,
    new_maturity_date DATE NOT NULL,
    approved_by INTEGER NOT NULL REFERENCES employees(employee_id),
    notes TEXT
);

CREATE TABLE withdrawal_limits (
    limit_id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES savings_products(product_id),
    max_withdrawal_daily NUMERIC(15,2),
    max_withdrawal_monthly NUMERIC(15,2),
    max_transactions_daily INTEGER,
    effective_date DATE NOT NULL
);

CREATE TABLE loan_payment_schedules (
    schedule_id SERIAL PRIMARY KEY,
    loan_id INTEGER NOT NULL REFERENCES loans(loan_id),
    schedule_version INTEGER NOT NULL,
    generated_date DATE NOT NULL,
    schedule_data JSONB NOT NULL,
    is_active BOOLEAN DEFAULT true,
    UNIQUE(loan_id, schedule_version)
);

CREATE TABLE teller_cash_balances (
    balance_id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
    branch_id INTEGER NOT NULL REFERENCES branches(branch_id),
    balance_date DATE NOT NULL,
    opening_balance NUMERIC(15,2) NOT NULL,
    total_deposits NUMERIC(15,2) DEFAULT 0,
    total_withdrawals NUMERIC(15,2) DEFAULT 0,
    closing_balance NUMERIC(15,2) NOT NULL,
    variance NUMERIC(15,2) DEFAULT 0,
    verified_by INTEGER REFERENCES employees(employee_id),
    UNIQUE(employee_id, balance_date)
);

CREATE TABLE member_beneficiaries (
    beneficiary_id SERIAL PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(member_id),
    beneficiary_name VARCHAR(150) NOT NULL,
    relationship VARCHAR(50) NOT NULL,
    id_card_number VARCHAR(30),
    birth_date DATE,
    phone VARCHAR(30),
    allocation_percentage NUMERIC(5,2) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE loan_write_offs (
    write_off_id SERIAL PRIMARY KEY,
    loan_id INTEGER NOT NULL REFERENCES loans(loan_id),
    write_off_date DATE NOT NULL,
    outstanding_amount NUMERIC(15,2) NOT NULL,
    reason TEXT NOT NULL,
    approved_by INTEGER NOT NULL REFERENCES employees(employee_id),
    recovery_status VARCHAR(50) DEFAULT 'not_recovered'
);

CREATE TABLE insurance_policies (
    policy_id SERIAL PRIMARY KEY,
    loan_id INTEGER REFERENCES loans(loan_id),
    member_id INTEGER NOT NULL REFERENCES members(member_id),
    policy_number VARCHAR(50) NOT NULL UNIQUE,
    insurance_type VARCHAR(100) NOT NULL,
    coverage_amount NUMERIC(15,2) NOT NULL,
    premium_amount NUMERIC(12,2) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status VARCHAR(50) NOT NULL
);

CREATE TABLE daily_closings (
    closing_id SERIAL PRIMARY KEY,
    branch_id INTEGER NOT NULL REFERENCES branches(branch_id),
    closing_date DATE NOT NULL,
    total_deposits NUMERIC(18,2) DEFAULT 0,
    total_withdrawals NUMERIC(18,2) DEFAULT 0,
    total_loan_disbursements NUMERIC(18,2) DEFAULT 0,
    total_loan_payments NUMERIC(18,2) DEFAULT 0,
    cash_on_hand NUMERIC(18,2) NOT NULL,
    closed_by INTEGER NOT NULL REFERENCES employees(employee_id),
    closing_time TIMESTAMP NOT NULL,
    UNIQUE(branch_id, closing_date)
);

CREATE TABLE fee_configurations (
    config_id SERIAL,
    fee_type VARCHAR(100) NOT NULL,
    fee_amount NUMERIC(12,2),
    fee_percentage NUMERIC(5,2),
    description TEXT,
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE sms_notifications (
    notification_id BIGSERIAL PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(member_id),
    phone_number VARCHAR(30) NOT NULL,
    message_type VARCHAR(50) NOT NULL,
    message_text TEXT NOT NULL,
    sent_at TIMESTAMP,
    delivery_status VARCHAR(50) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_employees_branch ON employees(branch_id);
CREATE INDEX idx_members_branch ON members(branch_id);
CREATE INDEX idx_savings_accounts_member ON savings_accounts(member_id);
CREATE INDEX idx_savings_accounts_branch ON savings_accounts(branch_id);
CREATE INDEX idx_loan_applications_member ON loan_applications(member_id);
CREATE INDEX idx_loans_member ON loans(member_id);
CREATE INDEX idx_loans_branch ON loans(branch_id);
CREATE INDEX idx_transactions_account ON transactions(account_id);
CREATE INDEX idx_transactions_loan ON transactions(loan_id);
CREATE INDEX idx_transactions_date ON transactions(transaction_date);
CREATE INDEX idx_transactions_account_dup ON transactions(account_id);
CREATE INDEX idx_loan_installments_loan ON loan_installments(loan_id);
CREATE INDEX idx_loan_installments_due_date ON loan_installments(due_date);
CREATE INDEX idx_loan_installments_loan_dup ON loan_installments(loan_id);
CREATE INDEX idx_collateral_loan ON collateral_items(loan_id);
CREATE INDEX idx_interest_postings_account ON interest_postings(account_id);
CREATE INDEX idx_audit_logs_timestamp ON audit_logs(log_timestamp);
CREATE INDEX idx_member_shares_member ON member_shares(member_id);
CREATE INDEX idx_insurance_policies_loan ON insurance_policies(loan_id);
CREATE INDEX idx_insurance_policies_member ON insurance_policies(member_id);
CREATE INDEX idx_sms_notifications_member ON sms_notifications(member_id);
CREATE INDEX idx_sms_notifications_status ON sms_notifications(delivery_status);
