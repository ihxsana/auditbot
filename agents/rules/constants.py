GLOBAL_FLATCASE_MAP = {
    # firstname/lastname dll.
    "firstname": "first_name",
    "lastname": "last_name",
    "customerid": "customer_id",
    "orderid": "order_id",
    "productid": "product_id",
    "categoryid": "category_id",
    "paymentid": "payment_id",
    "userid": "user_id",
    "unitprice": "unit_price",
    "totalprice": "total_price",
    "totalamount": "total_amount",
    "authorid": "author_id",
    "postid": "post_id",
    "commentid": "comment_id",
    "tagid": "tag_id",
    "likeid": "like_id",
    "warehouseid": "warehouse_id",
    "supplierid": "supplier_id",
    "inventoryid": "inventory_id",
    "poid": "po_id",
    "companyname": "company_name",
    "contactemail": "contact_email",
    "productname": "product_name",
    "orderdate": "order_date",
    "totalcost": "total_cost",
    "expecteddelivery": "expected_delivery",
    "actualdelivery": "actual_delivery",
    "quantityordered": "quantity_ordered",
    "quantityreceived": "quantity_received",
    "reorderlevel": "reorder_level",
    "lastrestocked": "last_restocked",
    "fromwarehouseid": "from_warehouse_id",
    "towarehouseid": "to_warehouse_id",
    "movementtype": "movement_type",
    "movedat": "moved_at",
    "movedby": "moved_by",
    "createdat": "created_at",
    "updatedat": "updated_at",
    "gradelletter": "grade_letter",
    "gradeletter": "grade_letter",
    "publishedat": "published_at",
    "viewcount": "view_count",
    "isactive": "is_active",
    "isapproved": "is_approved",
    "parentid": "parent_id",
    "tenantid": "tenant_id",
    "planname": "plan_name",
    "monthlyprice": "monthly_price",
    "startdate": "start_date",
    "enddate": "end_date",
    "paymentmethod": "payment_method",
    "ipaddress": "ip_address",
    "invoicedate": "invoice_date",
    "duedate": "due_date",
    "expecteddate": "expected_date",
    "displayname": "display_name",
    "profilepic": "profile_pic",
    "isverified": "is_verified",
    "followercount": "follower_count",
    "likecount": "like_count",
    "commentcount": "comment_count",
    "isdeleted": "is_deleted",
    "mediaurl": "media_url",
    "usagecount": "usage_count",
    "tagname": "tag_name",
    "followerid": "follower_id",
    "followingid": "following_id",
    "subscriptionid": "subscription_id",
    "departmentid": "department_id",
    "appointmentid": "appointment_id",
    "entityid": "entity_id",
    "entitytype": "entity_type",
    "scheduleid": "schedule_id",
    "sessionid": "session_id",
}

GLOBAL_MUST_NOT_NULL_COLUMNS = {"status", "paymentmethod", "payment_status", "paymentstatus", "payment_method", "reference_number", "dept_code"}

GLOBAL_MUST_NOT_NULL_SKIP_TABLES = {"patients"}

GLOBAL_MUST_NOT_NULL_SKIP_BUSINESS = {
    ("customers", "address"),
    ("orders", "notes"),
    ("branches", "address"),
    ("transactions", "notes"),
}

GLOBAL_MUST_CHECK_POSITIVE = {
    "amount": ("> 0", "must be positive"),
    "price": ("> 0", "must be positive"),
    "total_amount": ("> 0", "must be positive"),
    "quantity": ("> 0", "must be positive"),
    "stock": (">= 0", "cannot be negative"),
    "balance": (">= 0", "cannot be negative"),
    "likecount": (">= 0", "cannot be negative"),
    "commentcount": (">= 0", "cannot be negative"),
    "followercount": (">= 0", "cannot be negative"),
    "monthlyprice": ("> 0", "must be positive"),
    "fee": (">= 0", "cannot be negative"),
    "unitcost": ("> 0", "must be positive"),
    "gpa": (">= 0", "cannot be negative"),
}

GLOBAL_MUST_CHECK_ENUM = {}

GLOBAL_FINANCIAL_VARCHAR_COLUMNS = {
    "amount", "price", "total_amount", "total_price", "unit_price",
    "balance", "monthlyprice", "fee", "totalamount", "unitcost",
}

GLOBAL_BOOLEAN_VARCHAR_COLUMNS = {
    "is_active", "is_verified", "is_deleted", "is_approved", "isactive", "isverified",
}

GLOBAL_MUST_BE_UNIQUE = {
    "sku", "contactemail", "contact_email", "tagid", "tagname",
    "branch_code", "account_number", "setting_key",
    "nim", "nip", "dept_code", "course_code",
    "semester_code", "program_code", "room_code",
}
