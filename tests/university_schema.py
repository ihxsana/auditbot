
# ═══════════════════════════════════════════════════════════
# SCHEMA 10: UNIVERSITY — Academic/education domain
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
    (1, 'A-101', 'Gedung A', 40, 'lecture', TRUE, NOW()),
    (2, 'A-201', 'Gedung A', 30, 'lab', TRUE, NOW()),
    (3, 'B-101', 'Gedung B', 50, 'lecture', TRUE, NOW()),
    (4, 'C-301', 'Gedung C', -10, 'seminar', FALSE, NOW());

CREATE TABLE courses (
    id SERIAL PRIMARY KEY,
    course_code VARCHAR(15) NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT,
    credits INTEGER NOT NULL DEFAULT 3,
    department_id INTEGER NOT NULL,
    course_type VARCHAR(20) DEFAULT 'wajib',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO courses (id, course_code, title, description, credits, department_id, course_type, is_active, created_at) VALUES
    (1, 'IF101', 'Pemrograman Dasar', 'Mata kuliah pengantar pemrograman', 3, 1, 'wajib', TRUE, NOW()),
    (2, 'IF201', 'Struktur Data dan Algoritma', 'Mata kuliah struktur data', 3, 1, 'wajib', TRUE, NOW()),
    (3, 'IF301', 'Basis Data', 'Mata kuliah basis data relasional', 3, 1, 'wajib', TRUE, NOW()),
    (4, 'SI101', 'Pengantar Sistem Informasi', 'Mata kuliah pengantar SI', 2, 2, 'wajib', TRUE, NOW()),
    (5, 'SI201', 'Analisis dan Perancangan SI', 'Mata kuliah analisis SI', 3, 2, 'wajib', TRUE, NOW()),
    (6, 'IF401', 'Kecerdasan Buatan', 'Mata kuliah AI', 3, 1, 'pilihan', TRUE, NOW()),
    (7, 'XX001', '', NULL, -2, 99, 'unknown_type', TRUE, NOW());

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
    (1, 1, 3, 1, 'A', 'Senin 08:00-10:00', 1, 40, 35, 'open', NOW()),
    (2, 2, 3, 2, 'A', 'Selasa 10:00-12:00', 2, 30, 28, 'open', NOW()),
    (3, 3, 3, 2, 'A', 'Rabu 13:00-15:00', 1, 40, 40, 'closed', NOW()),
    (4, 4, 3, 3, 'A', 'Kamis 08:00-10:00', 3, 50, 45, 'open', NOW()),
    (5, 1, 3, 1, 'B', 'Jumat 08:00-10:00', 1, 40, 0, 'open', NOW()),
    (6, 6, 3, 99, 'A', 'Sabtu 08:00-10:00', 99, 25, 10, 'unknown_status', NOW());

CREATE TABLE prerequisites (
    id SERIAL PRIMARY KEY,
    course_id INTEGER NOT NULL,
    prerequisite_course_id INTEGER NOT NULL,
    is_mandatory BOOLEAN DEFAULT TRUE,
    min_grade CHAR(2) DEFAULT 'D',
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO prerequisites (id, course_id, prerequisite_course_id, is_mandatory, min_grade, created_at) VALUES
    (1, 2, 1, TRUE, 'C', NOW()),
    (2, 3, 2, TRUE, 'C', NOW()),
    (3, 6, 3, TRUE, 'B', NOW()),
    (4, 5, 4, TRUE, 'D', NOW()),
    (5, 3, 99, TRUE, 'D', NOW());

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
    (1, 1, 1, '2024-08-15', 3.75, 'A-', 'completed', 'Lulus dengan baik', NOW(), NOW()),
    (2, 1, 2, '2024-08-15', 3.50, 'B+', 'completed', NULL, NOW(), NOW()),
    (3, 2, 1, '2024-08-16', 3.00, 'B', 'completed', NULL, NOW(), NOW()),
    (4, 2, 3, '2024-08-16', NULL, NULL, 'enrolled', 'Sedang berlangsung', NOW(), NULL),
    (5, 3, 4, '2024-08-17', 2.50, 'C+', 'completed', NULL, NOW(), NOW()),
    (6, 99, 1, '2024-08-18', NULL, NULL, 'enrolled', NULL, NOW(), NULL),
    (7, 4, 99, '2024-08-18', NULL, NULL, 'unknown_status', NULL, NOW(), NULL),
    (8, 5, 1, '2024-08-19', -1.00, 'F', 'completed', 'Nilai negatif error', NOW(), NOW());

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
    (1, 1, 1, 'utama', '2024-01-10', TRUE, 'Topik: Machine Learning', NOW()),
    (2, 1, 2, 'pendamping', '2024-01-10', TRUE, NULL, NOW()),
    (3, 2, 3, 'utama', '2024-02-15', TRUE, 'Topik: Sistem Informasi', NOW()),
    (4, 99, 1, 'utama', '2024-03-01', TRUE, NULL, NOW()),
    (5, 3, 99, 'utama', '2024-04-01', TRUE, NULL, NOW());
"""

UNIVERSITY_GROUND_TRUTH = {
    "schema_name": "university",
    "expected_issues": [
        {"type": "missing_not_null", "table": "departments", "column": "dept_code", "reason": "dept_code is business-critical"},
        {"type": "missing_unique", "table": "departments", "column": "dept_code", "reason": "dept_code should be unique"},
        {"type": "dirty_data", "table": "departments", "column": "budget", "reason": "negative budget -5000000"},
        {"type": "dirty_data", "table": "departments", "column": "name", "reason": "empty string name"},
        {"type": "missing_foreign_key", "table": "programs", "column": "department_id", "reason": "FK to departments"},
        {"type": "missing_unique", "table": "programs", "column": "program_code", "reason": "program_code should be unique"},
        {"type": "dirty_data", "table": "programs", "column": "department_id", "reason": "orphaned FK department_id=99"},
        {"type": "missing_foreign_key", "table": "students", "column": "program_id", "reason": "FK to programs"},
        {"type": "missing_not_null", "table": "students", "column": "email", "reason": "email is business-critical"},
        {"type": "missing_unique", "table": "students", "column": "nim", "reason": "NIM should be unique"},
        {"type": "missing_check", "table": "students", "column": "gpa", "reason": "gpa must be between 0 and 4"},
        {"type": "dirty_data", "table": "students", "column": "email", "reason": "duplicate email"},
        {"type": "dirty_data", "table": "students", "column": "email", "reason": "empty string email"},
        {"type": "dirty_data", "table": "students", "column": "gpa", "reason": "negative GPA -0.50"},
        {"type": "dirty_data", "table": "students", "column": "status", "reason": "invalid status unknown_status"},
        {"type": "dirty_data", "table": "students", "column": "program_id", "reason": "orphaned FK program_id=99"},
        {"type": "missing_foreign_key", "table": "faculty", "column": "department_id", "reason": "FK to departments"},
        {"type": "missing_unique", "table": "faculty", "column": "nip", "reason": "NIP should be unique"},
        {"type": "dirty_data", "table": "faculty", "column": "department_id", "reason": "orphaned FK department_id=99"},
        {"type": "dirty_data", "table": "faculty", "column": "salary", "reason": "negative salary -5000000"},
        {"type": "missing_unique", "table": "classrooms", "column": "room_code", "reason": "room_code should be unique"},
        {"type": "dirty_data", "table": "classrooms", "column": "capacity", "reason": "negative capacity -10"},
        {"type": "missing_foreign_key", "table": "courses", "column": "department_id", "reason": "FK to departments"},
        {"type": "missing_unique", "table": "courses", "column": "course_code", "reason": "course_code should be unique"},
        {"type": "dirty_data", "table": "courses", "column": "department_id", "reason": "orphaned FK department_id=99"},
        {"type": "dirty_data", "table": "courses", "column": "title", "reason": "empty string title"},
        {"type": "dirty_data", "table": "courses", "column": "credits", "reason": "negative credits -2"},
        {"type": "missing_foreign_key", "table": "course_sections", "column": "course_id", "reason": "FK to courses"},
        {"type": "missing_foreign_key", "table": "course_sections", "column": "semester_id", "reason": "FK to semesters"},
        {"type": "missing_foreign_key", "table": "course_sections", "column": "faculty_id", "reason": "FK to faculty"},
        {"type": "missing_foreign_key", "table": "course_sections", "column": "room_id", "reason": "FK to classrooms"},
        {"type": "missing_index", "table": "course_sections", "column": "course_id", "reason": "FK column without index"},
        {"type": "missing_index", "table": "course_sections", "column": "semester_id", "reason": "FK column without index"},
        {"type": "missing_index", "table": "course_sections", "column": "faculty_id", "reason": "FK column without index"},
        {"type": "missing_index", "table": "course_sections", "column": "room_id", "reason": "FK column without index"},
        {"type": "dirty_data", "table": "course_sections", "column": "faculty_id", "reason": "orphaned FK faculty_id=99"},
        {"type": "dirty_data", "table": "course_sections", "column": "room_id", "reason": "orphaned FK room_id=99"},
        {"type": "dirty_data", "table": "course_sections", "column": "status", "reason": "invalid status unknown_status"},
        {"type": "missing_foreign_key", "table": "prerequisites", "column": "course_id", "reason": "FK to courses"},
        {"type": "missing_foreign_key", "table": "prerequisites", "column": "prerequisite_course_id", "reason": "FK to courses"},
        {"type": "missing_index", "table": "prerequisites", "column": "course_id", "reason": "FK column without index"},
        {"type": "missing_index", "table": "prerequisites", "column": "prerequisite_course_id", "reason": "FK column without index"},
        {"type": "dirty_data", "table": "prerequisites", "column": "prerequisite_course_id", "reason": "orphaned FK prerequisite_course_id=99"},
        {"type": "naming_violation", "table": "enrollments", "column": "enrollmentdate", "reason": "flatcase enrollmentDate"},
        {"type": "naming_violation", "table": "enrollments", "column": "gradevalue", "reason": "flatcase gradeValue"},
        {"type": "naming_violation", "table": "enrollments", "column": "gradelletter", "reason": "flatcase gradeLetter"},
        {"type": "naming_violation", "table": "enrollments", "column": "createdat", "reason": "flatcase createdAt"},
        {"type": "naming_violation", "table": "enrollments", "column": "updatedat", "reason": "flatcase updatedAt"},
        {"type": "missing_foreign_key", "table": "enrollments", "column": "studentId", "reason": "FK to students"},
        {"type": "dirty_data", "table": "enrollments", "column": "studentId", "reason": "orphaned FK studentId=99"},
        {"type": "dirty_data", "table": "enrollments", "column": "sectionId", "reason": "orphaned FK sectionId=99"},
        {"type": "dirty_data", "table": "enrollments", "column": "status", "reason": "invalid status unknown_status"},
        {"type": "dirty_data", "table": "enrollments", "column": "gradeValue", "reason": "negative grade -1.00"},
        {"type": "naming_violation", "table": "thesis_advisors", "column": "advisorrole", "reason": "flatcase advisorRole"},
        {"type": "naming_violation", "table": "thesis_advisors", "column": "assigneddate", "reason": "flatcase assignedDate"},
        {"type": "naming_violation", "table": "thesis_advisors", "column": "isactive", "reason": "flatcase isActive"},
        {"type": "naming_violation", "table": "thesis_advisors", "column": "createdat", "reason": "flatcase createdAt"},
        {"type": "missing_foreign_key", "table": "thesis_advisors", "column": "studentId", "reason": "FK to students"},
        {"type": "missing_foreign_key", "table": "thesis_advisors", "column": "facultyId", "reason": "FK to faculty"},
        {"type": "dirty_data", "table": "thesis_advisors", "column": "studentId", "reason": "orphaned FK studentId=99"},
        {"type": "dirty_data", "table": "thesis_advisors", "column": "facultyId", "reason": "orphaned FK facultyId=99"},
        {"type": "missing_index", "table": "programs", "column": "department_id", "reason": "FK column without index"},
        {"type": "missing_index", "table": "students", "column": "program_id", "reason": "FK column without index"},
        {"type": "missing_index", "table": "faculty", "column": "department_id", "reason": "FK column without index"},
        {"type": "missing_index", "table": "courses", "column": "department_id", "reason": "FK column without index"},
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
