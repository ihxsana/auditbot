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
ALL_TEST_SCHEMAS = [
    {"ddl": ECOMMERCE_DDL, "ground_truth": ECOMMERCE_GROUND_TRUTH},
    {"ddl": SAAS_DDL, "ground_truth": SAAS_GROUND_TRUTH},
    {"ddl": HOSPITAL_DDL, "ground_truth": HOSPITAL_GROUND_TRUTH},
    {"ddl": CLEAN_DDL, "ground_truth": CLEAN_GROUND_TRUTH},
    {"ddl": INVENTORY_DDL, "ground_truth": INVENTORY_GROUND_TRUTH},
    {"ddl": SOCIAL_DDL, "ground_truth": SOCIAL_GROUND_TRUTH},
]
