"""
DB-Doctor — Test Schemas with Ground Truth
Each schema has known issues that the bot SHOULD detect.
Ground truth is annotated for accuracy measurement.
"""

# ═══════════════════════════════════════════════════════════
# SCHEMA 1: E-commerce classic (mix of all issue types)
# ═══════════════════════════════════════════════════════════
ECOMMERCE_DDL = """
CREATE TABLE users (
    userId SERIAL,
    email VARCHAR(255),
    fullName VARCHAR(100),
    password VARCHAR(50),
    phone VARCHAR(20),
    created TIMESTAMP
);

CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    user_id INTEGER,
    status VARCHAR(20),
    total_amount VARCHAR(50),
    order_date TIMESTAMP DEFAULT NOW()
);

CREATE TABLE order_items (
    order_id INTEGER,
    product_id INTEGER,
    quantity INTEGER,
    unit_price DECIMAL(10,2)
);

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category_id INTEGER,
    price DECIMAL(10,2),
    stock INTEGER
);

CREATE TABLE categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50),
    parent_id INTEGER
);
"""

ECOMMERCE_GROUND_TRUTH = {
    "schema_name": "ecommerce",
    "expected_issues": [
        # --- Deterministic post-process should catch these ---
        {"type": "naming_violation", "table": "users", "column": "userid",
         "reason": "camelCase userId -> snake_case user_id (post-process flatcase)"},
        {"type": "naming_violation", "table": "users", "column": "fullname",
         "reason": "flatcase fullName -> snake_case full_name (post-process flatcase)"},
        {"type": "missing_primary_key", "table": "users", "column": None,
         "reason": "users table has no PRIMARY KEY"},
        {"type": "missing_primary_key", "table": "order_items", "column": None,
         "reason": "order_items has no PRIMARY KEY"},
        {"type": "missing_not_null", "table": "orders", "column": "status",
         "reason": "status column should be NOT NULL (post-process S4)"},
        {"type": "missing_not_null", "table": "users", "column": "email",
         "reason": "email is business-critical"},
        {"type": "missing_foreign_key", "table": "orders", "column": "user_id",
         "reason": "user_id references users but no FK"},
        {"type": "missing_foreign_key", "table": "order_items", "column": "order_id",
         "reason": "order_id references orders but no FK"},
        {"type": "missing_foreign_key", "table": "order_items", "column": "product_id",
         "reason": "product_id references products but no FK"},
        {"type": "missing_foreign_key", "table": "products", "column": "category_id",
         "reason": "category_id references categories but no FK"},
        {"type": "missing_index", "table": "orders", "column": "user_id",
         "reason": "FK column without index"},
        {"type": "missing_index", "table": "users", "column": "email",
         "reason": "email column without index (post-process S3)"},
        {"type": "missing_check", "table": "order_items", "column": "quantity",
         "reason": "quantity > 0 needs CHECK (post-process S5)"},
        {"type": "missing_check", "table": "products", "column": "price",
         "reason": "price > 0 needs CHECK (post-process S5)"},
        {"type": "missing_check", "table": "products", "column": "stock",
         "reason": "stock >= 0 needs CHECK (post-process S5)"},
        {"type": "data_type_mismatch", "table": "orders", "column": "total_amount",
         "reason": "total_amount is VARCHAR but should be NUMERIC/DECIMAL"},
        {"type": "missing_default", "table": "users", "column": "created",
         "reason": "timestamp without DEFAULT NOW()"},
    ],
    # These are the ones deterministic post-processing MUST catch (no LLM needed)
    "deterministic_must_catch": [
        {"type": "naming_violation", "table": "users", "column": "fullname"},
        {"type": "missing_index", "table": "users", "column": "email"},
        {"type": "missing_not_null", "table": "orders", "column": "status"},
        {"type": "missing_check", "table": "order_items", "column": "quantity"},
        {"type": "missing_check", "table": "products", "column": "price"},
        {"type": "missing_check", "table": "products", "column": "stock"},
    ]
}


# ═══════════════════════════════════════════════════════════
# SCHEMA 2: SaaS app (focus on data type + naming issues)
# ═══════════════════════════════════════════════════════════
SAAS_DDL = """
CREATE TABLE tenants (
    id SERIAL PRIMARY KEY,
    companyName VARCHAR(200),
    isActive BOOLEAN DEFAULT TRUE,
    createdAt TIMESTAMP DEFAULT NOW()
);

CREATE TABLE subscriptions (
    id SERIAL PRIMARY KEY,
    tenantId INTEGER,
    planName VARCHAR(100),
    monthlyPrice VARCHAR(20),
    startDate DATE,
    endDate DATE,
    status VARCHAR(20),
    paymentMethod VARCHAR(50)
);

CREATE TABLE invoices (
    id SERIAL PRIMARY KEY,
    subscription_id INTEGER,
    amount VARCHAR(30),
    paid BOOLEAN,
    invoiceDate TIMESTAMP,
    dueDate TIMESTAMP
);

CREATE TABLE audit_log (
    id SERIAL,
    tenantId INTEGER,
    action VARCHAR(100),
    details TEXT,
    ipAddress VARCHAR(45),
    createdAt TIMESTAMP
);
"""

SAAS_GROUND_TRUTH = {
    "schema_name": "saas",
    "expected_issues": [
        {"type": "naming_violation", "table": "tenants", "column": "companyname",
         "reason": "flatcase companyName"},
        {"type": "naming_violation", "table": "tenants", "column": "isactive",
         "reason": "flatcase isActive"},
        {"type": "naming_violation", "table": "tenants", "column": "createdat",
         "reason": "flatcase createdAt"},
        {"type": "naming_violation", "table": "subscriptions", "column": "tenantid",
         "reason": "flatcase tenantId"},
        {"type": "naming_violation", "table": "subscriptions", "column": "planname",
         "reason": "flatcase planName"},
        {"type": "naming_violation", "table": "subscriptions", "column": "monthlyprice",
         "reason": "flatcase monthlyPrice"},
        {"type": "naming_violation", "table": "subscriptions", "column": "startdate",
         "reason": "flatcase startDate"},
        {"type": "naming_violation", "table": "subscriptions", "column": "enddate",
         "reason": "flatcase endDate"},
        {"type": "naming_violation", "table": "subscriptions", "column": "paymentmethod",
         "reason": "flatcase paymentMethod"},
        {"type": "naming_violation", "table": "invoices", "column": "invoicedate",
         "reason": "flatcase invoiceDate"},
        {"type": "naming_violation", "table": "invoices", "column": "duedate",
         "reason": "flatcase dueDate"},
        {"type": "naming_violation", "table": "audit_log", "column": "tenantid",
         "reason": "flatcase tenantId"},
        {"type": "naming_violation", "table": "audit_log", "column": "ipaddress",
         "reason": "flatcase ipAddress"},
        {"type": "naming_violation", "table": "audit_log", "column": "createdat",
         "reason": "flatcase createdAt"},
        {"type": "data_type_mismatch", "table": "subscriptions", "column": "monthlyprice",
         "reason": "monthlyPrice is VARCHAR should be NUMERIC"},
        {"type": "data_type_mismatch", "table": "invoices", "column": "amount",
         "reason": "amount is VARCHAR should be NUMERIC"},
        {"type": "missing_primary_key", "table": "audit_log", "column": None,
         "reason": "audit_log id is SERIAL but no PRIMARY KEY constraint"},
        {"type": "missing_not_null", "table": "subscriptions", "column": "status",
         "reason": "status should NOT NULL"},
        {"type": "missing_not_null", "table": "subscriptions", "column": "paymentmethod",
         "reason": "payment_method should NOT NULL"},
        {"type": "missing_foreign_key", "table": "subscriptions", "column": "tenantId",
         "reason": "tenantId references tenants"},
        {"type": "missing_foreign_key", "table": "invoices", "column": "subscription_id",
         "reason": "subscription_id references subscriptions"},
        {"type": "missing_foreign_key", "table": "audit_log", "column": "tenantId",
         "reason": "tenantId references tenants"},
        {"type": "missing_index", "table": "subscriptions", "column": "tenantId",
         "reason": "FK without index"},
        {"type": "missing_index", "table": "invoices", "column": "subscription_id",
         "reason": "FK without index"},
        {"type": "missing_check", "table": "subscriptions", "column": "monthlyprice",
         "reason": "monthlyPrice > 0"},
        {"type": "missing_check", "table": "invoices", "column": "amount",
         "reason": "amount > 0"},
    ],
    "deterministic_must_catch": [
        {"type": "naming_violation", "table": "tenants", "column": "companyname"},
        {"type": "naming_violation", "table": "tenants", "column": "isactive"},
        {"type": "naming_violation", "table": "tenants", "column": "createdat"},
        {"type": "naming_violation", "table": "subscriptions", "column": "tenantid"},
        {"type": "naming_violation", "table": "subscriptions", "column": "planname"},
        {"type": "naming_violation", "table": "subscriptions", "column": "monthlyprice"},
        {"type": "naming_violation", "table": "subscriptions", "column": "startdate"},
        {"type": "naming_violation", "table": "subscriptions", "column": "enddate"},
        {"type": "naming_violation", "table": "invoices", "column": "invoicedate"},
        {"type": "naming_violation", "table": "invoices", "column": "duedate"},
        {"type": "naming_violation", "table": "audit_log", "column": "ipaddress"},
        {"type": "missing_not_null", "table": "subscriptions", "column": "status"},
        {"type": "missing_not_null", "table": "subscriptions", "column": "paymentmethod"},
        {"type": "missing_check", "table": "subscriptions", "column": "monthlyprice"},
        {"type": "missing_check", "table": "invoices", "column": "amount"},
    ]
}


# ═══════════════════════════════════════════════════════════
# SCHEMA 3: Hospital Management (focus on constraints + indexes)
# ═══════════════════════════════════════════════════════════
HOSPITAL_DDL = """
CREATE TABLE patients (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(255),
    date_of_birth DATE,
    blood_type VARCHAR(5),
    status VARCHAR(20)
);

CREATE TABLE doctors (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    specialty VARCHAR(100),
    email VARCHAR(255),
    department_id INTEGER
);

CREATE TABLE appointments (
    id SERIAL PRIMARY KEY,
    patient_id INTEGER,
    doctor_id INTEGER,
    appointment_date TIMESTAMP,
    status VARCHAR(30),
    fee VARCHAR(20)
);

CREATE TABLE prescriptions (
    id SERIAL PRIMARY KEY,
    appointment_id INTEGER,
    medication VARCHAR(200),
    dosage VARCHAR(50),
    quantity INTEGER,
    price DECIMAL(10,2)
);

CREATE TABLE departments (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100)
);

CREATE TABLE billing (
    id SERIAL PRIMARY KEY,
    appointment_id INTEGER,
    total_amount VARCHAR(30),
    payment_status VARCHAR(20),
    payment_date TIMESTAMP
);

CREATE INDEX idx_appointments_patient ON appointments(patient_id);
CREATE INDEX idx_appointments_patient ON appointments(patient_id);
"""

HOSPITAL_GROUND_TRUTH = {
    "schema_name": "hospital",
    "expected_issues": [
        {"type": "missing_foreign_key", "table": "appointments", "column": "patient_id"},
        {"type": "missing_foreign_key", "table": "appointments", "column": "doctor_id"},
        {"type": "missing_foreign_key", "table": "prescriptions", "column": "appointment_id"},
        {"type": "missing_foreign_key", "table": "doctors", "column": "department_id"},
        {"type": "missing_foreign_key", "table": "billing", "column": "appointment_id"},
        {"type": "missing_index", "table": "doctors", "column": "department_id"},
        {"type": "missing_index", "table": "prescriptions", "column": "appointment_id"},
        {"type": "missing_index", "table": "billing", "column": "appointment_id"},
        {"type": "missing_index", "table": "patients", "column": "email"},
        {"type": "missing_index", "table": "doctors", "column": "email"},
        {"type": "duplicate_index", "table": "appointments", "column": "patient_id"},
        {"type": "missing_not_null", "table": "appointments", "column": "status"},
        {"type": "missing_not_null", "table": "billing", "column": "payment_status"},
        {"type": "data_type_mismatch", "table": "appointments", "column": "fee",
         "reason": "fee is VARCHAR should be NUMERIC"},
        {"type": "data_type_mismatch", "table": "billing", "column": "total_amount",
         "reason": "total_amount is VARCHAR should be NUMERIC"},
        {"type": "missing_check", "table": "prescriptions", "column": "quantity",
         "reason": "quantity > 0"},
        {"type": "missing_check", "table": "prescriptions", "column": "price",
         "reason": "price > 0"},
        {"type": "missing_check", "table": "appointments", "column": "fee",
         "reason": "fee > 0"},
        {"type": "missing_check", "table": "billing", "column": "total_amount",
         "reason": "total_amount > 0"},
    ],
    "deterministic_must_catch": [
        {"type": "duplicate_index", "table": "appointments", "column": "patient_id"},
        {"type": "missing_not_null", "table": "appointments", "column": "status"},
        {"type": "missing_not_null", "table": "billing", "column": "payment_status"},
        {"type": "missing_check", "table": "prescriptions", "column": "quantity"},
        {"type": "missing_check", "table": "prescriptions", "column": "price"},
        {"type": "missing_index", "table": "patients", "column": "email"},
        {"type": "missing_index", "table": "doctors", "column": "email"},
    ]
}


# ═══════════════════════════════════════════════════════════
# SCHEMA 4: Clean schema (SHOULD produce few/no issues)
# Used for false-positive testing
# ═══════════════════════════════════════════════════════════
CLEAN_DDL = """
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE posts (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    title VARCHAR(300) NOT NULL,
    body TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'draft',
    created_at TIMESTAMP DEFAULT NOW(),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE INDEX idx_posts_user_id ON posts(user_id);
CREATE INDEX idx_users_email ON users(email);
"""

CLEAN_GROUND_TRUTH = {
    "schema_name": "clean",
    "expected_issues": [
        # A clean schema should have minimal issues
        # Maybe missing CHECK on status, but that's debatable
    ],
    "deterministic_must_catch": [],
    "max_false_positives": 2  # posts.status missing_check is arguably valid (no CHECK constraint)
}


# ═══════════════════════════════════════════════════════════
# SCHEMA 5: Inventory (focus on dirty data + edge cases)
# ═══════════════════════════════════════════════════════════
INVENTORY_DDL = """
CREATE TABLE warehouses (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    location VARCHAR(200),
    capacity INTEGER
);

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    sku VARCHAR(50),
    name VARCHAR(200) NOT NULL,
    price DECIMAL(10,2),
    category VARCHAR(50),
    status VARCHAR(20)
);

CREATE TABLE inventory (
    id SERIAL PRIMARY KEY,
    product_id INTEGER,
    warehouse_id INTEGER,
    quantity INTEGER,
    last_restock TIMESTAMP
);

CREATE TABLE suppliers (
    id SERIAL PRIMARY KEY,
    company_name VARCHAR(200),
    contactEmail VARCHAR(255),
    phone VARCHAR(20),
    rating INTEGER
);

CREATE TABLE purchase_orders (
    id SERIAL PRIMARY KEY,
    supplier_id INTEGER,
    orderDate TIMESTAMP DEFAULT NOW(),
    totalAmount VARCHAR(30),
    status VARCHAR(30),
    expectedDate DATE
);

CREATE TABLE purchase_order_items (
    po_id INTEGER,
    product_id INTEGER,
    quantity INTEGER,
    unitCost DECIMAL(10,2)
);
"""

INVENTORY_GROUND_TRUTH = {
    "schema_name": "inventory",
    "expected_issues": [
        {"type": "missing_primary_key", "table": "purchase_order_items", "column": None},
        {"type": "naming_violation", "table": "suppliers", "column": "contactemail",
         "reason": "flatcase contactEmail"},
        {"type": "naming_violation", "table": "purchase_orders", "column": "orderdate",
         "reason": "flatcase orderDate"},
        {"type": "naming_violation", "table": "purchase_orders", "column": "totalamount",
         "reason": "flatcase totalAmount"},
        {"type": "naming_violation", "table": "purchase_orders", "column": "expecteddate",
         "reason": "flatcase expectedDate"},
        {"type": "data_type_mismatch", "table": "purchase_orders", "column": "totalamount",
         "reason": "totalAmount VARCHAR should be NUMERIC"},
        {"type": "missing_foreign_key", "table": "inventory", "column": "product_id"},
        {"type": "missing_foreign_key", "table": "inventory", "column": "warehouse_id"},
        {"type": "missing_foreign_key", "table": "purchase_orders", "column": "supplier_id"},
        {"type": "missing_foreign_key", "table": "purchase_order_items", "column": "po_id"},
        {"type": "missing_foreign_key", "table": "purchase_order_items", "column": "product_id"},
        {"type": "missing_index", "table": "inventory", "column": "product_id"},
        {"type": "missing_index", "table": "inventory", "column": "warehouse_id"},
        {"type": "missing_index", "table": "purchase_orders", "column": "supplier_id"},
        {"type": "missing_not_null", "table": "products", "column": "status"},
        {"type": "missing_not_null", "table": "purchase_orders", "column": "status"},
        {"type": "missing_not_null", "table": "products", "column": "sku"},
        {"type": "missing_check", "table": "inventory", "column": "quantity",
         "reason": "quantity >= 0"},
        {"type": "missing_check", "table": "products", "column": "price",
         "reason": "price > 0"},
        {"type": "missing_check", "table": "purchase_order_items", "column": "quantity",
         "reason": "quantity > 0"},
        {"type": "missing_check", "table": "purchase_order_items", "column": "unitcost",
         "reason": "unitCost > 0"},
        {"type": "missing_unique", "table": "products", "column": "sku",
         "reason": "SKU should be unique"},
        {"type": "missing_unique", "table": "suppliers", "column": "contactemail",
         "reason": "email should be unique"},
    ],
    "deterministic_must_catch": [
        {"type": "naming_violation", "table": "suppliers", "column": "contactemail"},
        {"type": "naming_violation", "table": "purchase_orders", "column": "orderdate"},
        {"type": "naming_violation", "table": "purchase_orders", "column": "totalamount"},
        {"type": "naming_violation", "table": "purchase_orders", "column": "expecteddate"},
        {"type": "missing_not_null", "table": "products", "column": "status"},
        {"type": "missing_not_null", "table": "purchase_orders", "column": "status"},
        {"type": "missing_check", "table": "inventory", "column": "quantity"},
        {"type": "missing_check", "table": "products", "column": "price"},
        {"type": "missing_check", "table": "purchase_order_items", "column": "quantity"},
        {"type": "missing_check", "table": "purchase_order_items", "column": "unitcost"},
    ]
}


# ═══════════════════════════════════════════════════════════
# SCHEMA 6: Social Media (complex relationships + edge cases)
# ═══════════════════════════════════════════════════════════
SOCIAL_DDL = """
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) NOT NULL,
    email VARCHAR(255) NOT NULL,
    displayName VARCHAR(100),
    profilePic VARCHAR(500),
    isVerified BOOLEAN DEFAULT FALSE,
    followerCount INTEGER,
    createdAt TIMESTAMP DEFAULT NOW()
);

CREATE TABLE posts (
    id SERIAL PRIMARY KEY,
    userId INTEGER NOT NULL,
    content TEXT,
    mediaUrl VARCHAR(500),
    likeCount INTEGER DEFAULT 0,
    commentCount INTEGER DEFAULT 0,
    isDeleted BOOLEAN DEFAULT FALSE,
    createdAt TIMESTAMP DEFAULT NOW(),
    FOREIGN KEY (userId) REFERENCES users(id)
);

CREATE TABLE comments (
    id SERIAL PRIMARY KEY,
    postId INTEGER NOT NULL,
    userId INTEGER NOT NULL,
    parentId INTEGER,
    content TEXT NOT NULL,
    createdAt TIMESTAMP DEFAULT NOW(),
    FOREIGN KEY (postId) REFERENCES posts(id),
    FOREIGN KEY (userId) REFERENCES users(id)
);

CREATE TABLE likes (
    userId INTEGER NOT NULL,
    postId INTEGER NOT NULL,
    createdAt TIMESTAMP DEFAULT NOW()
);

CREATE TABLE follows (
    followerId INTEGER NOT NULL,
    followingId INTEGER NOT NULL,
    createdAt TIMESTAMP DEFAULT NOW()
);

CREATE TABLE hashtags (
    id SERIAL PRIMARY KEY,
    tagName VARCHAR(100),
    usageCount INTEGER DEFAULT 0
);

CREATE TABLE post_tags (
    postId INTEGER NOT NULL,
    tagId INTEGER NOT NULL
);
"""

SOCIAL_GROUND_TRUTH = {
    "schema_name": "social",
    "expected_issues": [
        {"type": "naming_violation", "table": "users", "column": "displayname",
         "reason": "flatcase displayName"},
        {"type": "naming_violation", "table": "users", "column": "profilepic",
         "reason": "flatcase profilePic"},
        {"type": "naming_violation", "table": "users", "column": "isverified",
         "reason": "flatcase isVerified"},
        {"type": "naming_violation", "table": "users", "column": "followercount",
         "reason": "flatcase followerCount"},
        {"type": "naming_violation", "table": "users", "column": "createdat",
         "reason": "flatcase createdAt"},
        {"type": "naming_violation", "table": "posts", "column": "userid",
         "reason": "flatcase userId"},
        {"type": "naming_violation", "table": "posts", "column": "mediaurl",
         "reason": "flatcase mediaUrl"},
        {"type": "naming_violation", "table": "posts", "column": "likecount",
         "reason": "flatcase likeCount"},
        {"type": "naming_violation", "table": "posts", "column": "commentcount",
         "reason": "flatcase commentCount"},
        {"type": "naming_violation", "table": "posts", "column": "isdeleted",
         "reason": "flatcase isDeleted"},
        {"type": "naming_violation", "table": "posts", "column": "createdat",
         "reason": "flatcase createdAt"},
        {"type": "naming_violation", "table": "comments", "column": "postid",
         "reason": "flatcase postId"},
        {"type": "naming_violation", "table": "comments", "column": "userid",
         "reason": "flatcase userId"},
        {"type": "naming_violation", "table": "comments", "column": "parentid",
         "reason": "flatcase parentId"},
        {"type": "naming_violation", "table": "comments", "column": "createdat",
         "reason": "flatcase createdAt"},
        {"type": "naming_violation", "table": "likes", "column": "userid",
         "reason": "flatcase userId"},
        {"type": "naming_violation", "table": "likes", "column": "postid",
         "reason": "flatcase postId"},
        {"type": "naming_violation", "table": "likes", "column": "createdat",
         "reason": "flatcase createdAt"},
        {"type": "naming_violation", "table": "follows", "column": "followerid",
         "reason": "flatcase followerId"},
        {"type": "naming_violation", "table": "follows", "column": "followingid",
         "reason": "flatcase followingId"},
        {"type": "naming_violation", "table": "follows", "column": "createdat",
         "reason": "flatcase createdAt"},
        {"type": "naming_violation", "table": "hashtags", "column": "tagname",
         "reason": "flatcase tagName"},
        {"type": "naming_violation", "table": "hashtags", "column": "usagecount",
         "reason": "flatcase usageCount"},
        {"type": "naming_violation", "table": "post_tags", "column": "postid",
         "reason": "flatcase postId"},
        {"type": "naming_violation", "table": "post_tags", "column": "tagid",
         "reason": "flatcase tagId"},
        {"type": "missing_primary_key", "table": "likes", "column": None},
        {"type": "missing_primary_key", "table": "follows", "column": None},
        {"type": "missing_primary_key", "table": "post_tags", "column": None},
        {"type": "missing_foreign_key", "table": "comments", "column": "parentId",
         "reason": "parentId self-ref FK"},
        {"type": "missing_foreign_key", "table": "likes", "column": "userId",
         "reason": "userId references users"},
        {"type": "missing_foreign_key", "table": "likes", "column": "postId",
         "reason": "postId references posts"},
        {"type": "missing_foreign_key", "table": "follows", "column": "followerId",
         "reason": "followerId references users"},
        {"type": "missing_foreign_key", "table": "follows", "column": "followingId",
         "reason": "followingId references users"},
        {"type": "missing_foreign_key", "table": "post_tags", "column": "postId",
         "reason": "postId references posts"},
        {"type": "missing_foreign_key", "table": "post_tags", "column": "tagId",
         "reason": "tagId references hashtags"},
        {"type": "missing_index", "table": "likes", "column": "userId"},
        {"type": "missing_index", "table": "likes", "column": "postId"},
        {"type": "missing_index", "table": "follows", "column": "followerId"},
        {"type": "missing_index", "table": "follows", "column": "followingId"},
        {"type": "missing_index", "table": "post_tags", "column": "postId"},
        {"type": "missing_index", "table": "post_tags", "column": "tagId"},
        {"type": "missing_unique", "table": "likes", "column": None,
         "reason": "(userId, postId) should be unique"},
        {"type": "missing_unique", "table": "hashtags", "column": "tagName",
         "reason": "tagName should be unique"},
        {"type": "missing_check", "table": "posts", "column": "likecount",
         "reason": "likeCount >= 0"},
        {"type": "missing_check", "table": "posts", "column": "commentcount",
         "reason": "commentCount >= 0"},
        {"type": "missing_check", "table": "users", "column": "followercount",
         "reason": "followerCount >= 0"},
    ],
    "deterministic_must_catch": [
        {"type": "naming_violation", "table": "users", "column": "displayname"},
        {"type": "naming_violation", "table": "users", "column": "profilepic"},
        {"type": "naming_violation", "table": "users", "column": "isverified"},
        {"type": "naming_violation", "table": "users", "column": "followercount"},
        {"type": "naming_violation", "table": "users", "column": "createdat"},
        {"type": "naming_violation", "table": "posts", "column": "userid"},
        {"type": "naming_violation", "table": "posts", "column": "mediaurl"},
        {"type": "naming_violation", "table": "posts", "column": "likecount"},
        {"type": "naming_violation", "table": "posts", "column": "commentcount"},
        {"type": "naming_violation", "table": "posts", "column": "isdeleted"},
        {"type": "naming_violation", "table": "comments", "column": "postid"},
        {"type": "naming_violation", "table": "comments", "column": "parentid"},
        {"type": "naming_violation", "table": "follows", "column": "followerid"},
        {"type": "naming_violation", "table": "follows", "column": "followingid"},
        {"type": "naming_violation", "table": "hashtags", "column": "tagname"},
        {"type": "naming_violation", "table": "hashtags", "column": "usagecount"},
        {"type": "naming_violation", "table": "post_tags", "column": "tagid"},
        {"type": "missing_index", "table": "users", "column": "email"},
        {"type": "missing_check", "table": "posts", "column": "likecount"},
        {"type": "missing_check", "table": "posts", "column": "commentcount"},
        {"type": "missing_check", "table": "users", "column": "followercount"},
    ]
}


# ═══════════════════════════════════════════════════════════
# All schemas bundled
# ═══════════════════════════════════════════════════════════


# ═══════════════════════════════════════════════════════════
# SCHEMA 7: Supabase Live — extracted from production DB
# ═══════════════════════════════════════════════════════════
SUPABASE_DDL = """
CREATE TABLE categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO categories (id, name, description, created_at) VALUES
    (1, 'Electronics', 'Perangkat elektronik dan gadget', NOW()),
    (2, 'Clothing', 'Pakaian dan fashion', NOW()),
    (3, 'Books', 'Buku dan majalah', NOW()),
    (4, 'None', 'Kategori tidak teridentifikasi', NOW());

CREATE TABLE customers (
    id SERIAL PRIMARY KEY,
    fullname VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(20),
    address TEXT,
    birth_date DATE,
    balance VARCHAR(50),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

INSERT INTO customers (id, fullname, email, phone, address, birth_date, balance, is_active, created_at, updated_at) VALUES
    (1, 'John Doe', 'john@example.com', '081234567890', 'Jakarta Selatan', NULL, '1500000', TRUE, NOW(), NOW()),
    (2, 'Jane Smith', 'jane@example.com', '081234567891', 'Surabaya', NULL, '250000', TRUE, NOW(), NOW()),
    (3, 'Bob Wilson', NULL, '081234567892', 'Bandung', NULL, 'not_a_number', TRUE, NOW(), NOW()),
    (4, 'Alice Brown', 'john@example.com', NULL, NULL, NULL, '0', NULL, NOW(), NOW());

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255),
    category_id INTEGER,
    price VARCHAR(50),
    stock INTEGER NOT NULL DEFAULT 0,
    weight DOUBLE PRECISION,
    is_active VARCHAR(10),
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

INSERT INTO products (id, name, category_id, price, stock, weight, is_active, created_at, updated_at) VALUES
    (1, 'Laptop Asus VivoBook', 1, '15000000', 10, NULL, 'true', NOW(), NOW()),
    (2, 'T-Shirt Cotton', 2, '150000', 100, NULL, 'yes', NOW(), NOW()),
    (3, 'Python Programming', 3, 'free', 50, NULL, 'true', NOW(), NOW()),
    (4, NULL, 99, '50000', -5, NULL, 'false', NOW(), NOW());

CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    customerid INTEGER,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    total_amount VARCHAR(100),
    notes TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP
);

INSERT INTO orders (id, customerid, status, total_amount, notes, created_at, updated_at) VALUES
    (1, 1, 'pending', '15000000', NULL, NOW(), NOW()),
    (2, 2, 'shipped', '300000', NULL, NOW(), NOW()),
    (3, 999, 'invalid_status', 'not_a_number', NULL, NOW(), NULL);

CREATE TABLE order_items (
    order_id INTEGER,
    product_id INTEGER,
    quantity INTEGER,
    unit_price VARCHAR(50),
    discount DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_order_id_dup ON order_items (order_id);

INSERT INTO order_items (order_id, product_id, quantity, unit_price, discount) VALUES
    (1, 1, 1, '15000000', 0.0),
    (1, 2, 2, '150000', 0.0),
    (2, 999, 1, '50000', 0.0),
    (999, 1, 0, '15000000', 0.0);

CREATE TABLE payments (
    id SERIAL PRIMARY KEY,
    orderid INTEGER,
    amount VARCHAR(50),
    payment_method VARCHAR(50),
    status VARCHAR(50),
    payment_date TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

INSERT INTO payments (id, orderid, amount, payment_method, status, payment_date, created_at) VALUES
    (1, 1, '15000000', 'bank_transfer', 'completed', '2026-05-30', NOW()),
    (2, 999, '-50000', 'cash', 'unknown_status', NOW(), NOW()),
    (3, 2, '300000', NULL, 'pending', '2026-06-02', NOW());
"""

SUPABASE_GROUND_TRUTH = {
    "schema_name": "supabase",
    "expected_issues": [
        # --- Structural: naming violations ---
        {"type": "naming_violation", "table": "orders", "column": "customerid",
         "reason": "flatcase customerid -> customer_id"},
        {"type": "naming_violation", "table": "payments", "column": "orderid",
         "reason": "flatcase orderid -> order_id"},
        # --- Structural: missing PK ---
        {"type": "missing_primary_key", "table": "order_items", "column": None,
         "reason": "bridge table without PK"},
        # --- Structural: missing FK ---
        {"type": "missing_foreign_key", "table": "products", "column": "category_id",
         "reason": "FK reference to categories"},
        {"type": "missing_foreign_key", "table": "orders", "column": "customerid",
         "reason": "FK reference to customers"},
        {"type": "missing_foreign_key", "table": "order_items", "column": "order_id",
         "reason": "FK reference to orders"},
        {"type": "missing_foreign_key", "table": "order_items", "column": "product_id",
         "reason": "FK reference to products"},
        {"type": "missing_foreign_key", "table": "payments", "column": "orderid",
         "reason": "FK reference to orders"},
        # --- Structural: missing NOT NULL ---
        {"type": "missing_not_null", "table": "customers", "column": "email",
         "reason": "email is business-critical"},
        {"type": "missing_not_null", "table": "payments", "column": "payment_method",
         "reason": "payment method is business-critical"},
        {"type": "missing_not_null", "table": "payments", "column": "status",
         "reason": "payment status is business-critical"},
        # --- Structural: missing CHECK ---
        {"type": "missing_check", "table": "customers", "column": "balance",
         "reason": "balance >= 0"},
        {"type": "missing_check", "table": "products", "column": "price",
         "reason": "price >= 0"},
        {"type": "missing_check", "table": "products", "column": "stock",
         "reason": "stock >= 0"},
        {"type": "missing_check", "table": "order_items", "column": "quantity",
         "reason": "quantity > 0"},
        {"type": "missing_check", "table": "payments", "column": "amount",
         "reason": "amount > 0"},
        # --- Structural: data type mismatch ---
        {"type": "data_type_mismatch", "table": "customers", "column": "balance",
         "reason": "VARCHAR should be NUMERIC"},
        {"type": "data_type_mismatch", "table": "products", "column": "price",
         "reason": "VARCHAR should be NUMERIC"},
        {"type": "data_type_mismatch", "table": "products", "column": "is_active",
         "reason": "VARCHAR should be BOOLEAN"},
        {"type": "data_type_mismatch", "table": "orders", "column": "total_amount",
         "reason": "VARCHAR should be NUMERIC"},
        {"type": "data_type_mismatch", "table": "order_items", "column": "unit_price",
         "reason": "VARCHAR should be NUMERIC"},
        {"type": "data_type_mismatch", "table": "payments", "column": "amount",
         "reason": "VARCHAR should be NUMERIC"},
        # --- Structural: missing index on FK/lookup columns ---
        {"type": "missing_index", "table": "orders", "column": "customerid",
         "reason": "FK column without index"},
        {"type": "missing_index", "table": "order_items", "column": "product_id",
         "reason": "FK column without index"},
        {"type": "missing_index", "table": "payments", "column": "orderid",
         "reason": "FK column without index"},
        {"type": "missing_index", "table": "products", "column": "category_id",
         "reason": "FK column without index"},
        {"type": "missing_index", "table": "customers", "column": "email",
         "reason": "lookup column without index"},
        # --- Structural: duplicate index ---
        {"type": "duplicate_index", "table": "order_items", "column": "order_id",
         "reason": "duplicate index on order_id"},
        # --- Structural: missing default ---
        {"type": "missing_default", "table": "orders", "column": "updated_at",
         "reason": "timestamp without DEFAULT NOW()"},
        # --- Dirty data: detected from sample rows ---
        {"type": "dirty_data", "table": "customers", "column": "email",
         "reason": "NULL email for customer 3"},
        {"type": "dirty_data", "table": "customers", "column": "email",
         "reason": "duplicate email for customers 1 and 4"},
        {"type": "dirty_data", "table": "customers", "column": "balance",
         "reason": "non-numeric 'not_a_number' for customer 3"},
        {"type": "dirty_data", "table": "products", "column": "name",
         "reason": "NULL name for product 4"},
        {"type": "dirty_data", "table": "products", "column": "category_id",
         "reason": "orphaned category_id 99 for product 4"},
        {"type": "dirty_data", "table": "products", "column": "price",
         "reason": "non-numeric 'free' for product 3"},
        {"type": "dirty_data", "table": "products", "column": "stock",
         "reason": "negative stock -5 for product 4"},
        {"type": "dirty_data", "table": "orders", "column": "customerid",
         "reason": "orphaned customerid 999 for order 3"},
        {"type": "dirty_data", "table": "orders", "column": "status",
         "reason": "invalid status 'invalid_status' for order 3"},
        {"type": "dirty_data", "table": "orders", "column": "total_amount",
         "reason": "non-numeric 'not_a_number' for order 3"},
        {"type": "dirty_data", "table": "order_items", "column": "product_id",
         "reason": "orphaned product_id 999"},
        {"type": "dirty_data", "table": "order_items", "column": "order_id",
         "reason": "orphaned order_id 999"},
        {"type": "dirty_data", "table": "order_items", "column": "quantity",
         "reason": "zero quantity"},
        {"type": "dirty_data", "table": "payments", "column": "orderid",
         "reason": "orphaned orderid 999 for payment 2"},
        {"type": "dirty_data", "table": "payments", "column": "amount",
         "reason": "negative amount -50000 for payment 2"},
        {"type": "dirty_data", "table": "payments", "column": "status",
         "reason": "invalid status 'unknown_status' for payment 2"},
        {"type": "dirty_data", "table": "payments", "column": "payment_method",
         "reason": "NULL payment_method for payment 3"},
    ],
    "deterministic_must_catch": [
        {"type": "naming_violation", "table": "orders", "column": "customerid"},
        {"type": "naming_violation", "table": "payments", "column": "orderid"},
        {"type": "missing_primary_key", "table": "order_items", "column": None},
        {"type": "missing_foreign_key", "table": "products", "column": "category_id"},
        {"type": "missing_foreign_key", "table": "order_items", "column": "order_id"},
        {"type": "missing_foreign_key", "table": "payments", "column": "orderid"},
        {"type": "missing_not_null", "table": "customers", "column": "email"},
        {"type": "missing_check", "table": "order_items", "column": "quantity"},
        {"type": "missing_check", "table": "products", "column": "stock"},
        {"type": "data_type_mismatch", "table": "customers", "column": "balance"},
        {"type": "data_type_mismatch", "table": "orders", "column": "total_amount"},
        {"type": "missing_index", "table": "customers", "column": "email"},
        {"type": "duplicate_index", "table": "order_items", "column": "order_id"},
    ],
    "max_false_positives": 0
}

ALL_TEST_SCHEMAS = [
    {"ddl": ECOMMERCE_DDL, "ground_truth": ECOMMERCE_GROUND_TRUTH},
    {"ddl": SAAS_DDL, "ground_truth": SAAS_GROUND_TRUTH},
    {"ddl": HOSPITAL_DDL, "ground_truth": HOSPITAL_GROUND_TRUTH},
    {"ddl": CLEAN_DDL, "ground_truth": CLEAN_GROUND_TRUTH},
    {"ddl": INVENTORY_DDL, "ground_truth": INVENTORY_GROUND_TRUTH},
    {"ddl": SOCIAL_DDL, "ground_truth": SOCIAL_GROUND_TRUTH},
    {"ddl": SUPABASE_DDL, "ground_truth": SUPABASE_GROUND_TRUTH},
]


# ═══════════════════════════════════════════════════════════
# SCHEMA 8: FINANCE — Banking/transactions domain
# ═══════════════════════════════════════════════════════════
FINANCE_DDL = """
CREATE TABLE branches (
    id SERIAL PRIMARY KEY,
    branch_code VARCHAR(10) NOT NULL,
    name VARCHAR(100) NOT NULL,
    address TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO branches (id, branch_code, name, address, is_active, created_at) VALUES
    (1, 'JKT001', 'Jakarta Pusat', 'Jl. Sudirman No. 1', TRUE, NOW()),
    (2, 'BDG001', 'Bandung', 'Jl. Asia Afrika No. 100', TRUE, NOW()),
    (3, 'SUB001', 'Surabaya', 'Jl. Tunjungan No. 50', FALSE, NOW());

CREATE TABLE accounts (
    id BIGSERIAL PRIMARY KEY,
    account_number VARCHAR(20) NOT NULL,
    customer_id INTEGER,
    branch_id INTEGER,
    balance NUMERIC(15,2) DEFAULT 0.00,
    currency CHAR(3) DEFAULT 'IDR',
    account_type VARCHAR(20) NOT NULL DEFAULT 'savings',
    opened_at TIMESTAMP DEFAULT NOW(),
    closed_at TIMESTAMP
);

INSERT INTO accounts (id, account_number, customer_id, branch_id, balance, currency, account_type, opened_at, closed_at) VALUES
    (1, 'JKT001-0001', 1, 1, '5000000.00', 'IDR', 'savings', NOW(), NULL),
    (2, 'BDG001-0001', 2, 2, '12000000.00', 'IDR', 'checking', NOW(), NULL),
    (3, 'JKT001-0002', 3, 1, '0.00', 'IDR', 'savings', NOW(), NULL);

CREATE TABLE transactions (
    id BIGSERIAL PRIMARY KEY,
    from_account_id BIGINT,
    to_account_id BIGINT,
    amount NUMERIC(15,2) NOT NULL,
    fee NUMERIC(8,2) DEFAULT 0.00,
    currency CHAR(3) NOT NULL DEFAULT 'IDR',
    transaction_type VARCHAR(30) NOT NULL,
    reference_number VARCHAR(50),
    notes TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

INSERT INTO transactions (id, from_account_id, to_account_id, amount, fee, currency, transaction_type, reference_number, notes, status, created_at) VALUES
    (1, 1, 2, '1000000.00', '2500.00', 'IDR', 'transfer', 'TXN-20260621-0001', 'Monthly transfer', 'completed', NOW()),
    (2, 2, 3, '500000.00', '0.00', 'IDR', 'transfer', 'TXN-20260621-0002', 'Loan payment', 'completed', NOW()),
    (3, NULL, 1, '2000000.00', '0.00', 'IDR', 'deposit', 'DEP-20260621-0001', NULL, 'completed', NOW()),
    (4, 3, NULL, '100000.00', '0.00', 'IDR', 'withdrawal', 'WDL-20260621-0001', NULL, 'invalid_status', NOW());

CREATE TABLE audit_log (
    id BIGSERIAL PRIMARY KEY,
    table_name VARCHAR(50) NOT NULL,
    record_id BIGINT NOT NULL,
    action VARCHAR(20) NOT NULL,
    old_data JSONB,
    new_data JSONB,
    changed_by VARCHAR(50),
    changed_at TIMESTAMP NOT NULL
);

INSERT INTO audit_log (id, table_name, record_id, action, old_data, new_data, changed_by, changed_at) VALUES
    (1, 'accounts', 1, 'UPDATE', '{"balance": 5000000}', '{"balance": 4000000}', 'admin', NOW()),
    (2, 'transactions', 1, 'INSERT', NULL, '{"status": "completed"}', 'system', NOW());
"""

FINANCE_GROUND_TRUTH = {
    "schema_name": "finance",
    "expected_issues": [
        {"type": "missing_not_null", "table": "branches", "column": "address",
         "reason": "branch address is business-critical"},
        {"type": "missing_not_null", "table": "transactions", "column": "reference_number",
         "reason": "reference number is business-critical for audit trail"},
        {"type": "missing_not_null", "table": "transactions", "column": "notes",
         "reason": "transaction notes may be required for compliance"},
        {"type": "missing_check", "table": "accounts", "column": "balance",
         "reason": "balance >= 0"},
        {"type": "missing_check", "table": "transactions", "column": "amount",
         "reason": "amount > 0"},
        {"type": "missing_check", "table": "transactions", "column": "fee",
         "reason": "fee >= 0"},
        {"type": "missing_foreign_key", "table": "accounts", "column": "customer_id",
         "reason": "FK reference to customers"},
        {"type": "missing_foreign_key", "table": "accounts", "column": "branch_id",
         "reason": "FK reference to branches"},
        {"type": "missing_foreign_key", "table": "transactions", "column": "from_account_id",
         "reason": "FK reference to accounts"},
        {"type": "missing_foreign_key", "table": "transactions", "column": "to_account_id",
         "reason": "FK reference to accounts"},
        {"type": "missing_index", "table": "accounts", "column": "branch_id",
         "reason": "FK column without index"},
        {"type": "missing_index", "table": "transactions", "column": "from_account_id",
         "reason": "FK column without index"},
        {"type": "missing_index", "table": "transactions", "column": "to_account_id",
         "reason": "FK column without index"},
        {"type": "missing_unique", "table": "branches", "column": "branch_code",
         "reason": "branch code should be unique"},
        {"type": "missing_unique", "table": "accounts", "column": "account_number",
         "reason": "account number should be unique"},
        {"type": "dirty_data", "table": "transactions", "column": "status",
         "reason": "invalid status 'invalid_status' for transaction 4"},
    ],
    "deterministic_must_catch": [
        {"type": "missing_check", "table": "accounts", "column": "balance"},
        {"type": "missing_check", "table": "transactions", "column": "amount"},
        {"type": "missing_foreign_key", "table": "transactions", "column": "from_account_id"},
        {"type": "missing_foreign_key", "table": "transactions", "column": "to_account_id"},
        {"type": "missing_unique", "table": "branches", "column": "branch_code"},
    ],
    "max_false_positives": 0
}


# ═══════════════════════════════════════════════════════════
# SCHEMA 9: EDGE_CASES — Comprehensive edge case injection
# ═══════════════════════════════════════════════════════════
EDGE_CASES_DDL = """
-- Edge case 1: Composite primary key
CREATE TABLE user_roles (
    userId INTEGER NOT NULL,
    roleId INTEGER NOT NULL,
    grantedAt TIMESTAMP DEFAULT NOW(),
    grantedBy VARCHAR(50),
    PRIMARY KEY (userId, roleId)
);

INSERT INTO user_roles (userId, roleId, grantedAt, grantedBy) VALUES
    (1, 1, NOW(), 'admin'),
    (1, 2, NOW(), 'admin'),
    (2, 1, NOW(), 'admin');

-- Edge case 2: Mixed default styles
CREATE TABLE config_settings (
    id SERIAL PRIMARY KEY,
    setting_key VARCHAR(50) NOT NULL,
    setting_value TEXT,
    data_type VARCHAR(20) DEFAULT 'string',
    is_sensitive BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO config_settings (id, setting_key, setting_value, data_type, is_sensitive, created_at) VALUES
    (1, 'max_login_attempts', '5', 'integer', FALSE, NOW()),
    (2, 'session_timeout', '3600', 'integer', FALSE, NOW()),
    (3, 'api_key', 'sk-xxxxx', 'string', TRUE, NOW()),
    (4, '', NULL, 'string', FALSE, NOW()),
    (5, 'maintenance_mode', 'enabled', 'string', FALSE, NOW());

-- Edge case 3: Numeric edge values
CREATE TABLE measurements (
    id SERIAL PRIMARY KEY,
    sensor_id INTEGER NOT NULL,
    temperature NUMERIC(8,4),
    humidity NUMERIC(5,2),
    pressure NUMERIC(10,3),
    battery_percent SMALLINT,
    recorded_at TIMESTAMP NOT NULL DEFAULT NOW()
);

INSERT INTO measurements (id, sensor_id, temperature, humidity, pressure, battery_percent, recorded_at) VALUES
    (1, 1, '23.4567', '65.00', '1013.250', 87, NOW()),
    (2, 1, '24.1000', '66.50', '1013.500', 85, NOW()),
    (3, 1, '-40.0000', '95.00', '1005.000', 5, NOW()),
    (4, 2, NULL, NULL, NULL, NULL, NOW()),
    (5, 2, '22.0000', '50.00', '1010.000', -5, NOW());

-- Edge case 4: TEXT vs VARCHAR(255) + camelCase columns
CREATE TABLE content_articles (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(200) NOT NULL,
    title VARCHAR(300),
    summary TEXT,
    body TEXT,
    authorId INTEGER,
    status VARCHAR(20) DEFAULT 'draft',
    view_count INTEGER DEFAULT 0,
    published_at TIMESTAMP
);

INSERT INTO content_articles (id, slug, title, summary, body, authorId, status, view_count, published_at) VALUES
    (1, 'how-to-train-dragon', 'How to Train Your Dragon', 'A guide', '<p>Full article here</p>', 1, 'published', 1500, NOW()),
    (2, 'cooking-101', 'Cooking 101', 'Beginner guide', '<p>Recipes</p>', NULL, 'draft', 0, NULL),
    (3, 'deleted-article', NULL, NULL, NULL, NULL, 'archived', -10, NULL);

-- Edge case 5: Polymorphic FK via entity_type + entity_id
CREATE TABLE comments (
    id SERIAL PRIMARY KEY,
    entityType VARCHAR(20) NOT NULL,
    entityId INTEGER NOT NULL,
    userId INTEGER,
    body TEXT NOT NULL,
    createdAt TIMESTAMP DEFAULT NOW()
);

INSERT INTO comments (id, entityType, entityId, userId, body, createdAt) VALUES
    (1, 'article', 1, 1, 'Great post!', NOW()),
    (2, 'article', 1, 2, 'Thanks for sharing', NOW()),
    (3, 'photo', 99, 1, 'Nice photo', NOW()),
    (4, 'video', 1, 999, 'Cool video', NOW());

-- Edge case 6: Status with complex values + JSONB
CREATE TABLE task_queue (
    id BIGSERIAL PRIMARY KEY,
    taskName VARCHAR(200) NOT NULL,
    priority SMALLINT DEFAULT 5,
    status VARCHAR(20) DEFAULT 'queued',
    payload JSONB,
    attempts INTEGER DEFAULT 0,
    lastError TEXT,
    scheduledFor TIMESTAMP,
    createdAt TIMESTAMP DEFAULT NOW()
);

INSERT INTO task_queue (id, taskName, priority, status, payload, attempts, lastError, scheduledFor, createdAt) VALUES
    (1, 'send_email', 1, 'completed', '{"to": "user@example.com"}', 1, NULL, NULL, NOW()),
    (2, 'process_image', 5, 'failed', '{"path": "/tmp/img.jpg"}', 3, 'Out of memory', NULL, NOW()),
    (3, 'invalid_task', 10, 'unknown', '{}', 0, NULL, NULL, NOW());

-- Edge case 7: Primary key on non-id column
CREATE TABLE currencies (
    code CHAR(3) PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    symbol VARCHAR(5) NOT NULL,
    decimals SMALLINT DEFAULT 2
);

INSERT INTO currencies (code, name, symbol, decimals) VALUES
    ('IDR', 'Indonesian Rupiah', 'Rp', 0),
    ('USD', 'US Dollar', '$', 2),
    ('EUR', 'Euro', '€', 2);
"""

EDGE_CASES_GROUND_TRUTH = {
    "schema_name": "edge_cases",
    "expected_issues": [
        # --- user_roles (composite PK — PK columns are valid naming) ---
        # userId/roleId are composite PK columns, not naming violations
        # grantedBy still needs NOT NULL
        # Non-PK columns still flagged
        {"type": "naming_violation", "table": "user_roles", "column": "grantedat",
         "reason": "flatcase grantedAt -> granted_at"},
        {"type": "naming_violation", "table": "user_roles", "column": "grantedby",
         "reason": "flatcase grantedBy -> granted_by"},
        # --- config_settings ---
        {"type": "missing_unique", "table": "config_settings", "column": "setting_key",
         "reason": "setting_key should be unique"},
        {"type": "dirty_data", "table": "config_settings", "column": "setting_key",
         "reason": "empty string in setting_key"},
        # --- content_articles ---
        {"type": "naming_violation", "table": "content_articles", "column": "authorid",
         "reason": "flatcase authorid -> author_id"},
        {"type": "dirty_data", "table": "content_articles", "column": "title",
         "reason": "NULL title in row 3"},
        {"type": "dirty_data", "table": "content_articles", "column": "status",
         "reason": "invalid status 'archived' for row 3"},
        {"type": "missing_not_null", "table": "content_articles", "column": "status",
         "reason": "status is business-critical"},
        # --- comments (polymorphic FK) ---
        {"type": "naming_violation", "table": "comments", "column": "entitytype",
         "reason": "flatcase entityType -> entity_type"},
        {"type": "naming_violation", "table": "comments", "column": "entityid",
         "reason": "flatcase entityId -> entity_id"},
        {"type": "naming_violation", "table": "comments", "column": "userid",
         "reason": "flatcase userId -> user_id"},
        {"type": "naming_violation", "table": "comments", "column": "createdat",
         "reason": "flatcase createdAt -> created_at"},
        # --- task_queue ---
        {"type": "naming_violation", "table": "task_queue", "column": "taskname",
         "reason": "flatcase taskName -> task_name"},
        {"type": "naming_violation", "table": "task_queue", "column": "lasterror",
         "reason": "flatcase lastError -> last_error"},
        {"type": "naming_violation", "table": "task_queue", "column": "scheduledfor",
         "reason": "flatcase scheduledFor -> scheduled_for"},
        {"type": "naming_violation", "table": "task_queue", "column": "createdat",
         "reason": "flatcase createdAt -> created_at"},
        {"type": "missing_not_null", "table": "task_queue", "column": "status",
         "reason": "status is business-critical"},
        {"type": "dirty_data", "table": "task_queue", "column": "status",
         "reason": "invalid status 'unknown' for task 3"},
        # --- Dirty data ---
        {"type": "dirty_data", "table": "measurements", "column": "battery_percent",
         "reason": "negative battery_percent -5"},
        {"type": "dirty_data", "table": "content_articles", "column": "view_count",
         "reason": "negative view_count -10"},
    ],
    "deterministic_must_catch": [
        {"type": "naming_violation", "table": "content_articles", "column": "authorid"},
        {"type": "naming_violation", "table": "comments", "column": "userid"},
        {"type": "missing_unique", "table": "config_settings", "column": "setting_key"},
        {"type": "dirty_data", "table": "measurements", "column": "battery_percent"},
    ],
    "max_false_positives": 2
}


ALL_TEST_SCHEMAS = [
    {"ddl": ECOMMERCE_DDL, "ground_truth": ECOMMERCE_GROUND_TRUTH},
    {"ddl": SAAS_DDL, "ground_truth": SAAS_GROUND_TRUTH},
    {"ddl": HOSPITAL_DDL, "ground_truth": HOSPITAL_GROUND_TRUTH},
    {"ddl": CLEAN_DDL, "ground_truth": CLEAN_GROUND_TRUTH},
    {"ddl": INVENTORY_DDL, "ground_truth": INVENTORY_GROUND_TRUTH},
    {"ddl": SOCIAL_DDL, "ground_truth": SOCIAL_GROUND_TRUTH},
    {"ddl": SUPABASE_DDL, "ground_truth": SUPABASE_GROUND_TRUTH},
    {"ddl": FINANCE_DDL, "ground_truth": FINANCE_GROUND_TRUTH},
    {"ddl": EDGE_CASES_DDL, "ground_truth": EDGE_CASES_GROUND_TRUTH},
]
