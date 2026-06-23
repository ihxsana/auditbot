# ═══════════════════════════════════════════════════════════
# SCHEMA 10: UNIVERSITY - Academic/education domain
# Patterns: composite PK, self-ref FK, status fields, GPA decimal,
#           many-to-many, audit timestamps, naming violations
# ═══════════════════════════════════════════════════════════
UNIVERSITY_DDL = """
CREATE TABLE departments (
    id SERIAL PRIMARY KEY,
    dept_code VARCHAR(10) NOT NULL,
    name VARCHAR(100) NOT NULL,
    building VARCHAR(50),
    budget NUMERIC(15,2) DEFAULT 0.00,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO departments (id, dept_code, name, building, budget, is_active, created_at) VALUES
    (1, 'IF', 'Informatika', 'Gedung A', 500000000.00, TRUE, NOW()),
    (2, 'SI', 'Sistem Informasi', 'Gedung B', 350000000.00, TRUE, NOW()),
    (3, 'TI', 'Teknologi Informasi', 'Gedung A', 280000000.00, TRUE, NOW()),
    (4, 'MI', 'Manajemen Informatika', NULL, 150000000.00, TRUE, NOW()),
    (5, 'XX', '', 'Gedung C', -5000000.00, TRUE, NOW());

CREATE TABLE programs (
    id SERIAL PRIMARY KEY,
    program_code VARCHAR(10) NOT NULL,
    name VARCHAR(100) NOT NULL,
    degree_level VARCHAR(5) NOT NULL DEFAULT 'S1',
    department_id INTEGER NOT NULL,
    duration_years INTEGER DEFAULT 4,
    accreditation CHAR(1) DEFAULT 'B',
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO programs (id, program_code, name, degree_level, department_id, duration_years, accreditation, created_at) VALUES
    (1, 'IF-S1', 'Teknik Informatika', 'S1', 1, 4, 'A', NOW()),
    (2, 'SI-S1', 'Sistem Informasi', 'S1', 2, 4, 'A', NOW()),
    (3, 'TI-S1', 'Teknologi Informasi', 'S1', 3, 4, 'B', NOW()),
    (4, 'IF-S2', 'Magister Informatika', 'S2', 1, 2, 'A', NOW()),
    (5, 'XX-S1', 'Program Tanpa Nama', 'S1', 99, 4, 'C', NOW());

CREATE TABLE students (
    id SERIAL PRIMARY KEY,
    nim VARCHAR(20) NOT NULL,
    fullname VARCHAR(100) NOT NULL,
    email VARCHAR(100),
    phone VARCHAR(20),
    program_id INTEGER NOT NULL,
    enrollment_year INTEGER NOT NULL,
    gpa NUMERIC(3,2) DEFAULT 0.00,
    status VARCHAR(20) DEFAULT 'active',
    address TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP
);

INSERT INTO students (id, nim, fullname, email, phone, program_id, enrollment_year, gpa, status, address, created_at, updated_at) VALUES
    (1, '2021001', 'Ahmad Rizki', 'ahmad@university.ac.id', '081234567890', 1, 2021, 3.75, 'active', 'Jl. Merdeka No. 10', NOW(), NOW()),
    (2, '2021002', 'Siti Nurhaliza', 'siti@university.ac.id', '081234567891', 1, 2021, 3.50, 'active', 'Jl. Sudirman No. 25', NOW(), NOW()),
    (3, '2022001', 'Budi Santoso', 'budi@university.ac.id', '081234567892', 2, 2022, 2.85, 'active', NULL, NOW(), NULL),
    (4, '2022002', 'Dewi Lestari', 'ahmad@university.ac.id', '081234567893', 2, 2022, 3.90, 'active', 'Jl. Gatot Subroto No. 5', NOW(), NOW()),
    (5, '2023001', 'Eko Prasetyo', 'eko@university.ac.id', '081234567894', 3, 2023, -0.50, 'active', 'Jl. Diponegoro No. 15', NOW(), NOW()),
    (6, '2023002', 'Fitriani', '', '081234567895', 99, 2023, 3.20, 'unknown_status', 'Jl. Ahmad Yani No. 30', NOW(), NOW());

CREATE TABLE faculty (
    id SERIAL PRIMARY KEY,
    nip VARCHAR(20) NOT NULL,
    fullname VARCHAR(100) NOT NULL,
    email VARCHAR(100),
    department_id INTEGER NOT NULL,
    position VARCHAR(50) DEFAULT 'Dosen',
    specialization TEXT,
    hire_date DATE NOT NULL,
    salary NUMERIC(12,2),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO faculty (id, nip, fullname, email, department_id, position, specialization, hire_date, salary, is_active, created_at) VALUES
    (1, '198501012010011001', 'Dr. Ahmad Fauzi', 'fauzi@university.ac.id', 1, 'Lektor Kepala', 'Machine Learning', '2010-01-15', 15000000.00, TRUE, NOW()),
    (2, '198601022012012002', 'Dr. Budi Raharjo', 'budi.r@university.ac.id', 1, 'Lektor', 'Database Systems', '2012-02-01', 12000000.00, TRUE, NOW()),
    (3, '198701032015013003', 'Siti Aminah, M.Kom', 'siti.a@university.ac.id', 2, 'Asisten Ahli', 'Information Systems', '2015-03-10', 8000000.00, TRUE, NOW()),
    (4, '198801042018014004', 'Dr. Dimas Pratama', 'dimas@university.ac.id', 3, 'Lektor', 'Cybersecurity', '2018-04-20', 11000000.00, TRUE, NOW()),
    (5, '199001052020015005', 'Rina Wati, M.T', NULL, 99, 'Dosen', NULL, '2020-05-01', -5000000.00, TRUE, NOW());

CREATE TABLE semesters (
    id SERIAL PRIMARY KEY,
    semester_code VARCHAR(10) NOT NULL,
    name VARCHAR(50) NOT NULL,
    academic_year VARCHAR(10) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    is_current BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO semesters (id, semester_code, name, academic_year, start_date, end_date, is_current, created_at) VALUES
    (1, '20231', 'Ganjil 2023/2024', '2023/2024', '2023-08-14', '2024-01-20', FALSE, NOW()),
    (2, '20232', 'Genap 2023/2024', '2023/2024', '2024-02-05', '2024-07-15', FALSE, NOW()),
    (3, '20241', 'Ganjil 2024/2025', '2024/2025', '2024-08-12', '2025-01-25', TRUE, NOW());

CREATE TABLE classrooms (
    id SERIAL PRIMARY KEY,
    room_code VARCHAR(20) NOT NULL,
    building VARCHAR(50) NOT NULL,
    capacity INTEGER DEFAULT 40,
    room_type VARCHAR(20) DEFAULT 'lecture',
    has_projector BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO classrooms (id, room_code, building, capacity, room_type, has_projector, created_at) VALUES
    (1, 'A101', 'Gedung A', 40, 'lecture', TRUE, NOW()),
    (2, 'A201', 'Gedung A', 80, 'lecture', TRUE, NOW()),
    (3, 'B101', 'Gedung B', 30, 'lab', TRUE, NOW()),
    (4, 'B102', 'Gedung B', -10, 'lab', TRUE, NOW());

CREATE TABLE courses (
    id SERIAL PRIMARY KEY,
    course_code VARCHAR(10) NOT NULL,
    name VARCHAR(100) NOT NULL,
    credits INTEGER NOT NULL,
    department_id INTEGER NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO courses (id, course_code, name, credits, department_id, description, created_at) VALUES
    (1, 'CS101', 'Algoritma Pemrograman', 3, 1, 'Dasar algoritma dan pemrograman', NOW()),
    (2, 'CS201', 'Struktur Data', 3, 1, 'Struktur data fundamental', NOW()),
    (3, 'CS301', 'Basis Data', 3, 1, 'Sistem manajemen basis data', NOW()),
    (4, 'IS101', 'Sistem Informasi', 3, 2, 'Pengantar sistem informasi', NOW()),
    (5, 'IS201', 'Analisis Sistem', 3, 2, 'Analisis dan desain sistem', NOW()),
    (6, 'IT101', 'Jaringan Komputer', 3, 3, 'Dasar jaringan komputer', NOW()),
    (7, 'XX000', '', -2, 99, NULL, NOW());

CREATE TABLE course_sections (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL,
    semester_id INTEGER NOT NULL,
    faculty_id INTEGER NOT NULL,
    section_code VARCHAR(10) NOT NULL,
    schedule VARCHAR(100),
    room_id INTEGER,
    max_students INTEGER DEFAULT 40,
    enrolled_count INTEGER DEFAULT 0,
    status VARCHAR(20) DEFAULT 'open',
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO course_sections (id, course_id, semester_id, faculty_id, section_code, schedule, room_id, max_students, enrolled_count, status, created_at) VALUES
    (1, 1, 1, 1, 'A', 'Senin 08:00-09:30', 1, 40, 35, 'open', NOW()),
    (2, 1, 1, 2, 'B', 'Senin 10:00-11:30', 2, 40, 32, 'open', NOW()),
    (3, 2, 1, 1, 'A', 'Selasa 08:00-09:30', 1, 40, 28, 'open', NOW()),
    (4, 3, 1, 3, 'A', 'Rabu 13:00-14:30', 4, 40, 30, 'open', NOW()),
    (5, 4, 1, 4, 'A', 'Kamis 08:00-09:30', 3, 30, 25, 'full', NOW()),
    (6, 1, 3, 99, 'C', 'Jumat 08:00-09:30', 99, 40, 0, 'unknown_status', NOW());

CREATE TABLE prerequisites (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL,
    prerequisite_course_id INTEGER NOT NULL,
    is_mandatory BOOLEAN DEFAULT TRUE,
    min_grade CHAR(2) DEFAULT 'D',
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO prerequisites (id, course_id, prerequisite_course_id, is_mandatory, min_grade, created_at) VALUES
    (1, 1, NULL, TRUE, 'D', NOW()),
    (2, 2, 1, TRUE, 'C', NOW()),
    (3, 3, 1, TRUE, 'C', NOW()),
    (4, 5, 4, FALSE, 'D', NOW()),
    (5, 7, 99, TRUE, 'D', NOW());

CREATE TABLE enrollments (
    id SERIAL PRIMARY KEY,
    studentId INTEGER NOT NULL,
    sectionId INTEGER NOT NULL,
    enrollmentDate DATE NOT NULL DEFAULT CURRENT_DATE,
    gradeValue NUMERIC(4,2),
    gradeLetter CHAR(2),
    status VARCHAR(20) DEFAULT 'enrolled',
    notes TEXT,
    createdAt TIMESTAMP DEFAULT NOW(),
    updatedAt TIMESTAMP
);

INSERT INTO enrollments (id, studentId, sectionId, enrollmentDate, gradeValue, gradeLetter, status, notes, createdAt, updatedAt) VALUES
    (1, 1, 1, '2024-08-14', 4.00, 'A', 'completed', NULL, NOW(), NOW()),
    (2, 1, 3, '2024-08-14', 3.50, 'B+', 'completed', NULL, NOW(), NOW()),
    (3, 2, 1, '2024-08-14', 3.00, 'B', 'completed', NULL, NOW(), NOW()),
    (4, 2, 4, '2024-08-14', 2.75, 'B-', 'completed', NULL, NOW(), NOW()),
    (5, 3, 2, '2024-08-14', NULL, NULL, 'enrolled', NULL, NOW(), NULL),
    (6, 99, 1, '2024-08-14', NULL, NULL, 'enrolled', NULL, NOW(), NULL),
    (7, 5, 99, '2024-08-14', NULL, NULL, 'unknown_status', NULL, NOW(), NULL),
    (8, 4, 5, '2024-08-14', -1.00, 'F', 'enrolled', NULL, NOW(), NULL);

CREATE TABLE thesis_advisors (
    id SERIAL PRIMARY KEY,
    studentId INTEGER NOT NULL,
    facultyId INTEGER NOT NULL,
    advisorRole VARCHAR(20) NOT NULL DEFAULT 'utama',
    assignedDate DATE NOT NULL DEFAULT CURRENT_DATE,
    isActive BOOLEAN DEFAULT TRUE,
    notes TEXT,
    createdAt TIMESTAMP DEFAULT NOW()
);

INSERT INTO thesis_advisors (id, studentId, facultyId, advisorRole, assignedDate, isActive, notes, createdAt) VALUES
    (1, 1, 1, 'utama', '2024-09-01', TRUE, NULL, NOW()),
    (2, 2, 1, 'pendamping', '2024-09-01', TRUE, NULL, NOW()),
    (3, 3, 2, 'utama', '2024-09-15', TRUE, NULL, NOW()),
    (4, 99, 1, 'utama', '2024-10-01', FALSE, NULL, NOW()),
    (5, 4, 99, 'pendamping', '2024-10-15', TRUE, NULL, NOW());
"""


UNIVERSITY_GROUND_TRUTH = {
    "schema_name": "university",
    "expected_issues": [
        {"type": "dirty_data", "table": "classrooms", "column": "capacity"},
        {"type": "missing_unique", "table": "classrooms", "column": "room_code"},
        {"type": "dirty_data", "table": "course_sections", "column": "faculty_id"},
        {"type": "dirty_data", "table": "course_sections", "column": "status"},
        {"type": "missing_foreign_key", "table": "course_sections", "column": "course_id"},
        {"type": "missing_foreign_key", "table": "course_sections", "column": "faculty_id"},
        {"type": "missing_foreign_key", "table": "course_sections", "column": "room_id"},
        {"type": "missing_foreign_key", "table": "course_sections", "column": "semester_id"},
        {"type": "missing_index", "table": "course_sections", "column": "course_id"},
        {"type": "missing_index", "table": "course_sections", "column": "faculty_id"},
        {"type": "missing_index", "table": "course_sections", "column": "room_id"},
        {"type": "missing_index", "table": "course_sections", "column": "semester_id"},
        {"type": "dirty_data", "table": "courses", "column": "name"},
        {"type": "dirty_data", "table": "courses", "column": "credits"},
        {"type": "dirty_data", "table": "courses", "column": "department_id"},
        {"type": "missing_foreign_key", "table": "courses", "column": "department_id"},
        {"type": "missing_index", "table": "courses", "column": "department_id"},
        {"type": "missing_unique", "table": "courses", "column": "course_code"},
        {"type": "dirty_data", "table": "departments", "column": "budget"},
        {"type": "dirty_data", "table": "departments", "column": "name"},
        {"type": "missing_unique", "table": "departments", "column": "dept_code"},
        {"type": "dirty_data", "table": "enrollments", "column": "gradevalue"},
        {"type": "dirty_data", "table": "enrollments", "column": "status"},
        {"type": "dirty_data", "table": "enrollments", "column": "studentid"},
        {"type": "missing_foreign_key", "table": "enrollments", "column": "studentId"},
        {"type": "missing_index", "table": "enrollments", "column": "studentId"},
        {"type": "naming_violation", "table": "enrollments", "column": "createdat"},
        {"type": "naming_violation", "table": "enrollments", "column": "enrollmentdate"},
        {"type": "naming_violation", "table": "enrollments", "column": "gradeletter"},
        {"type": "naming_violation", "table": "enrollments", "column": "gradevalue"},
        {"type": "naming_violation", "table": "enrollments", "column": "updatedat"},
        {"type": "dirty_data", "table": "faculty", "column": "department_id"},
        {"type": "dirty_data", "table": "faculty", "column": "email"},
        {"type": "dirty_data", "table": "faculty", "column": "salary"},
        {"type": "missing_foreign_key", "table": "faculty", "column": "department_id"},
        {"type": "missing_index", "table": "faculty", "column": "department_id"},
        {"type": "missing_unique", "table": "faculty", "column": "nip"},
        {"type": "missing_foreign_key", "table": "prerequisites", "column": "course_id"},
        {"type": "missing_foreign_key", "table": "prerequisites", "column": "prerequisite_course_id"},
        {"type": "missing_index", "table": "prerequisites", "column": "course_id"},
        {"type": "missing_index", "table": "prerequisites", "column": "prerequisite_course_id"},
        {"type": "dirty_data", "table": "prerequisites", "column": "prerequisite_course_id"},
        {"type": "dirty_data", "table": "programs", "column": "department_id"},
        {"type": "missing_foreign_key", "table": "programs", "column": "department_id"},
        {"type": "missing_index", "table": "programs", "column": "department_id"},
        {"type": "missing_unique", "table": "programs", "column": "program_code"},
        {"type": "missing_unique", "table": "semesters", "column": "semester_code"},
        {"type": "dirty_data", "table": "students", "column": "email",
         "reason": "duplicate email ahmad@university.ac.id"},
        {"type": "dirty_data", "table": "students", "column": "email",
         "reason": "empty string email for student 6"},
        {"type": "dirty_data", "table": "students", "column": "gpa"},
        {"type": "dirty_data", "table": "students", "column": "program_id"},
        {"type": "dirty_data", "table": "students", "column": "status"},
        {"type": "missing_check", "table": "students", "column": "gpa"},
        {"type": "missing_foreign_key", "table": "students", "column": "program_id"},
        {"type": "missing_index", "table": "students", "column": "program_id"},
        {"type": "missing_unique", "table": "students", "column": "nim"},
        {"type": "dirty_data", "table": "thesis_advisors", "column": "facultyid"},
        {"type": "dirty_data", "table": "thesis_advisors", "column": "studentid"},
        {"type": "missing_foreign_key", "table": "thesis_advisors", "column": "facultyId"},
        {"type": "missing_foreign_key", "table": "thesis_advisors", "column": "studentId"},
        {"type": "missing_index", "table": "thesis_advisors", "column": "facultyId"},
        {"type": "missing_index", "table": "thesis_advisors", "column": "studentId"},
        {"type": "naming_violation", "table": "thesis_advisors", "column": "advisorrole"},
        {"type": "naming_violation", "table": "thesis_advisors", "column": "assigneddate"},
        {"type": "naming_violation", "table": "thesis_advisors", "column": "createdat"},
        {"type": "naming_violation", "table": "thesis_advisors", "column": "isactive"},
    ],
    "deterministic_must_catch": [
        {"type": "naming_violation", "table": "enrollments", "column": "createdat"},
        {"type": "missing_foreign_key", "table": "course_sections", "column": "course_id"},
        {"type": "missing_unique", "table": "students", "column": "nim"},
        {"type": "dirty_data", "table": "students", "column": "email"},
        {"type": "dirty_data", "table": "enrollments", "column": "studentId"},
    ],
    "max_false_positives": 2
}
