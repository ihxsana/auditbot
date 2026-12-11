CREATE TABLE policy_types (
    policy_type_id SERIAL PRIMARY KEY,
    type_code VARCHAR(30) NOT NULL UNIQUE,
    type_name VARCHAR(150) NOT NULL,
    coverage_category VARCHAR(100) NOT NULL,
    description TEXT,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE agents (
    agent_id SERIAL PRIMARY KEY,
    agent_code VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    id_card_number VARCHAR(30) NOT NULL UNIQUE,
    license_number VARCHAR(50) NOT NULL UNIQUE,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    join_date DATE NOT NULL,
    commission_rate NUMERIC(5,2) DEFAULT 10.00,
    agent_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE policyholders (
    policyholder_id SERIAL PRIMARY KEY,
    policyholder_number VARCHAR(30) NOT NULL UNIQUE,
    policyholder_type VARCHAR(20) NOT NULL,
    full_name VARCHAR(200),
    company_name VARCHAR(200),
    tax_id VARCHAR(50),
    id_card_number VARCHAR(30),
    birth_date DATE,
    phone VARCHAR(30) NOT NULL,
    email VARCHAR(100) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20),
    registration_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE policies (
    policy_id SERIAL PRIMARY KEY,
    policy_number VARCHAR(50) NOT NULL UNIQUE,
    policy_type_id INTEGER NOT NULL REFERENCES policy_types(policy_type_id),
    policyholder_id INTEGER NOT NULL REFERENCES policyholders(policyholder_id),
    agent_id INTEGER REFERENCES agents(agent_id),
    issue_date DATE NOT NULL,
    effective_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    sum_insured NUMERIC(18,2) NOT NULL,
    premium_amount NUMERIC(15,2) NOT NULL,
    admin_fee NUMERIC(12,2) DEFAULT 0,
    total_premium NUMERIC(15,2) NOT NULL,
    payment_frequency VARCHAR(20) NOT NULL,
    policy_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE policy_coverages (
    coverage_id SERIAL PRIMARY KEY,
    policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    coverage_name VARCHAR(200) NOT NULL,
    coverage_limit NUMERIC(15,2) NOT NULL,
    deductible NUMERIC(12,2) DEFAULT 0,
    premium_allocation NUMERIC(12,2) NOT NULL,
    description TEXT
);

CREATE TABLE beneficiaries (
    beneficiary_id SERIAL PRIMARY KEY,
    policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    full_name VARCHAR(150) NOT NULL,
    relationship VARCHAR(50) NOT NULL,
    id_card_number VARCHAR(30),
    birth_date DATE,
    phone VARCHAR(30),
    allocation_percentage NUMERIC(5,2) NOT NULL,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE premium_invoices (
    invoice_id SERIAL PRIMARY KEY,
    invoice_number VARCHAR(30) NOT NULL UNIQUE,
    policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    invoice_date DATE NOT NULL,
    due_date DATE NOT NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    premium_amount NUMERIC(15,2) NOT NULL,
    late_fee NUMERIC(12,2) DEFAULT 0,
    total_amount NUMERIC(15,2) NOT NULL,
    paid_amount NUMERIC(15,2) DEFAULT 0,
    payment_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE payments (
    payment_id SERIAL PRIMARY KEY,
    payment_number VARCHAR(30) NOT NULL UNIQUE,
    invoice_id INTEGER NOT NULL REFERENCES premium_invoices(invoice_id),
    payment_date DATE NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    payment_amount NUMERIC(15,2) NOT NULL,
    payment_reference VARCHAR(100),
    received_by VARCHAR(100),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE claims (
    claim_id SERIAL PRIMARY KEY,
    claim_number VARCHAR(50) NOT NULL UNIQUE,
    policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    incident_date DATE NOT NULL,
    report_date DATE NOT NULL,
    incident_location VARCHAR(200) NOT NULL,
    incident_description TEXT NOT NULL,
    estimated_loss NUMERIC(15,2) NOT NULL,
    claim_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE claim_documents (
    document_id SERIAL PRIMARY KEY,
    claim_id INTEGER NOT NULL REFERENCES claims(claim_id),
    document_type VARCHAR(100) NOT NULL,
    document_url VARCHAR(500) NOT NULL,
    uploaded_at TIMESTAMP NOT NULL,
    uploaded_by VARCHAR(100)
);

CREATE TABLE claim_assessments (
    assessment_id SERIAL PRIMARY KEY,
    claim_id INTEGER NOT NULL REFERENCES claims(claim_id),
    assessor_name VARCHAR(100) NOT NULL,
    assessment_date DATE NOT NULL,
    assessed_loss NUMERIC(15,2) NOT NULL,
    coverage_applicable NUMERIC(15,2) NOT NULL,
    deductible_amount NUMERIC(12,2) DEFAULT 0,
    approved_amount NUMERIC(15,2) NOT NULL,
    assessment_notes TEXT,
    recommendation TEXT
);

CREATE TABLE claim_payments (
    claim_payment_id SERIAL PRIMARY KEY,
    claim_id INTEGER NOT NULL REFERENCES claims(claim_id),
    payment_number VARCHAR(30) NOT NULL UNIQUE,
    payment_date DATE NOT NULL,
    payment_amount NUMERIC(15,2) NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    recipient_name VARCHAR(150) NOT NULL,
    recipient_account VARCHAR(50),
    bank_name VARCHAR(100),
    payment_reference VARCHAR(100),
    approved_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE endorsements (
    endorsement_id SERIAL PRIMARY KEY,
    endorsement_number VARCHAR(30) NOT NULL UNIQUE,
    policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    endorsement_type VARCHAR(50) NOT NULL,
    effective_date DATE NOT NULL,
    description TEXT NOT NULL,
    sum_insured_adjustment NUMERIC(15,2) DEFAULT 0,
    premium_adjustment NUMERIC(12,2) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE renewals (
    renewal_id SERIAL PRIMARY KEY,
    old_policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    new_policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    renewal_date DATE NOT NULL,
    renewal_type VARCHAR(50) NOT NULL,
    sum_insured_change NUMERIC(15,2) DEFAULT 0,
    premium_change NUMERIC(12,2) DEFAULT 0,
    notes TEXT,
    UNIQUE(old_policy_id, new_policy_id)
);

CREATE TABLE underwriting_rules (
    rule_id SERIAL PRIMARY KEY,
    policy_type_id INTEGER NOT NULL REFERENCES policy_types(policy_type_id),
    rule_name VARCHAR(200) NOT NULL,
    age_min INTEGER,
    age_max INTEGER,
    sum_insured_min NUMERIC(15,2),
    sum_insured_max NUMERIC(15,2),
    loading_factor NUMERIC(5,2) DEFAULT 0,
    exclusions TEXT,
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE reinsurance_treaties (
    treaty_id SERIAL PRIMARY KEY,
    treaty_number VARCHAR(30) NOT NULL UNIQUE,
    reinsurer_name VARCHAR(200) NOT NULL,
    treaty_type VARCHAR(50) NOT NULL,
    coverage_type VARCHAR(100) NOT NULL,
    retention_limit NUMERIC(18,2) NOT NULL,
    cession_rate NUMERIC(5,2) NOT NULL,
    effective_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    treaty_status VARCHAR(50) NOT NULL
);

CREATE TABLE ceded_premiums (
    cession_id SERIAL PRIMARY KEY,
    policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    treaty_id INTEGER NOT NULL REFERENCES reinsurance_treaties(treaty_id),
    cession_date DATE NOT NULL,
    original_premium NUMERIC(15,2) NOT NULL,
    ceded_premium NUMERIC(15,2) NOT NULL,
    commission_earned NUMERIC(12,2) DEFAULT 0,
    net_ceded_premium NUMERIC(15,2) NOT NULL
);

CREATE TABLE agent_commissions (
    commission_id SERIAL PRIMARY KEY,
    agent_id INTEGER NOT NULL REFERENCES agents(agent_id),
    policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    commission_type VARCHAR(50) NOT NULL,
    commission_date DATE NOT NULL,
    premium_base NUMERIC(15,2) NOT NULL,
    commission_rate NUMERIC(5,2) NOT NULL,
    commission_amount NUMERIC(12,2) NOT NULL,
    payment_status VARCHAR(50) NOT NULL,
    paid_date DATE
);

CREATE TABLE policy_cancellations (
    cancellation_id SERIAL PRIMARY KEY,
    policy_id INTEGER NOT NULL REFERENCES policies(policy_id),
    cancellation_date DATE NOT NULL,
    cancellation_reason VARCHAR(100) NOT NULL,
    cancellation_type VARCHAR(50) NOT NULL,
    refund_amount NUMERIC(15,2) DEFAULT 0,
    cancellation_notes TEXT,
    processed_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE audit_trails (
    audit_id BIGSERIAL PRIMARY KEY,
    table_name VARCHAR(100) NOT NULL,
    record_id INTEGER NOT NULL,
    action_type VARCHAR(50) NOT NULL,
    old_values JSONB,
    new_values JSONB,
    changed_by VARCHAR(100) NOT NULL,
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_policies_type ON policies(policy_type_id);
CREATE INDEX idx_policies_holder ON policies(policyholder_id);
CREATE INDEX idx_policies_agent ON policies(agent_id);
CREATE INDEX idx_policies_status ON policies(policy_status);
CREATE INDEX idx_policy_coverages_policy ON policy_coverages(policy_id);
CREATE INDEX idx_beneficiaries_policy ON beneficiaries(policy_id);
CREATE INDEX idx_premium_invoices_policy ON premium_invoices(policy_id);
CREATE INDEX idx_payments_invoice ON payments(invoice_id);
CREATE INDEX idx_claims_policy ON claims(policy_id);
CREATE INDEX idx_claim_documents_claim ON claim_documents(claim_id);
CREATE INDEX idx_claim_assessments_claim ON claim_assessments(claim_id);
CREATE INDEX idx_claim_payments_claim ON claim_payments(claim_id);
CREATE INDEX idx_endorsements_policy ON endorsements(policy_id);
CREATE INDEX idx_underwriting_rules_type ON underwriting_rules(policy_type_id);
CREATE INDEX idx_ceded_premiums_policy ON ceded_premiums(policy_id);
CREATE INDEX idx_ceded_premiums_treaty ON ceded_premiums(treaty_id);
CREATE INDEX idx_agent_commissions_agent ON agent_commissions(agent_id);
CREATE INDEX idx_policy_cancellations_policy ON policy_cancellations(policy_id);
CREATE INDEX idx_audit_trails_table ON audit_trails(table_name, record_id);
