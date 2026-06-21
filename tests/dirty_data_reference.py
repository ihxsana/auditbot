"""Reference data for DIRTY_DATA schema — extracted from Supabase patterns"""
# Used by test_schemas.py for schema #8
DIRTY_DATA_DDL = """
-- DIRTY DATA TEST SCHEMA
-- Contains a clean DDL with deliberately dirty sample data
-- to test dirty_data detection capability

CREATE TABLE departments (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(10) NOT NULL
);

INSERT INTO departments (id, name, code) VALUES
    (1, 'Engineering', 'ENG'),
    (2, 'Marketing', 'MKT'),
    (3, 'Sales', 'SAL');

CREATE TABLE employees (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(255) NOT NULL,
    department_id INTEGER,
    salary VARCHAR(20),
    status VARCHAR(20),
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO employees (id, full_name, email, department_id, salary, status, created_at) VALUES
    (1, 'Alice', 'alice@co.com', 1, '8500000', 'active', NOW()),
    (2, 'Bob', NULL, 1, 'not_a_number', 'active', NOW()),
    (3, NULL, 'charlie@co.com', 2, '7000000', 'unknown_status', NOW()),
    (4, 'Dave', 'dave@co.com', 99, NULL, 'active', NOW()),
    (5, 'Eve', 'alice@co.com', 1, '-500000', 'inactive', NOW()),
    (6, 'Frank', 'frank@co.com', 3, '9000000', 'suspended', NOW());

CREATE TABLE projects (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    budget VARCHAR(30),
    status VARCHAR(20) NOT NULL DEFAULT 'planning'
);

INSERT INTO projects (id, name, budget, status) VALUES
    (1, 'Project Alpha', '50000000', 'active'),
    (2, 'Project Beta', 'free', 'active'),
    (3, 'Project Gamma', NULL, 'on_hold'),
    (4, NULL, '25000000', 'planning');

CREATE TABLE tasks (
    id SERIAL PRIMARY KEY,
    project_id INTEGER NOT NULL,
    assignee_id INTEGER,
    title VARCHAR(200) NOT NULL,
    estimate_hours INTEGER,
    status VARCHAR(20) NOT NULL DEFAULT 'todo'
);

INSERT INTO tasks (id, project_id, assignee_id, title, estimate_hours, status) VALUES
    (1, 1, 1, 'Design API', 40, 'done'),
    (2, 1, 2, 'Write tests', NULL, 'in_progress'),
    (3, 2, 99, 'Review PR', 4, 'todo'),
    (4, 99, 1, 'Deploy', -2, 'invalid_status'),
    (5, 1, 1, '', 8, 'todo');

CREATE TABLE timesheets (
    id SERIAL PRIMARY KEY,
    task_id INTEGER NOT NULL,
    employee_id INTEGER,
    hours_logged VARCHAR(10),
    entry_date DATE NOT NULL
);

INSERT INTO timesheets (id, task_id, employee_id, hours_logged, entry_date) VALUES
    (1, 1, 1, '8', '2026-06-01'),
    (2, 2, 99, NULL, '2026-06-01'),
    (3, 1, 1, 'not_a_number', '2026-06-02'),
    (4, 99, 1, '0', '2026-06-02'),
    (5, 1, NULL, '10', '2026-06-03');
"""
