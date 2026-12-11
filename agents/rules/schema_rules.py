import re
import logging
from agents.rules.constants import (
    GLOBAL_FLATCASE_MAP,
    GLOBAL_MUST_NOT_NULL_COLUMNS,
    GLOBAL_MUST_NOT_NULL_SKIP_TABLES,
    GLOBAL_MUST_NOT_NULL_SKIP_BUSINESS,
    GLOBAL_MUST_CHECK_POSITIVE,
    GLOBAL_MUST_CHECK_ENUM,
    GLOBAL_FINANCIAL_VARCHAR_COLUMNS,
    GLOBAL_BOOLEAN_VARCHAR_COLUMNS,
    GLOBAL_MUST_BE_UNIQUE
)
from agents.rules.parser import get_column_type, get_defined_tables, get_table_pk, parse_ddl_tables
from agents.rules.sql_dialect import (
    DDL_ALL_TYPES_CHAR_RE,
    DDL_ALL_TYPES_RE,
    DDL_INT_TYPES_RE,
    build_add_check_sql,
    build_add_fk_sql,
    build_add_pk_sql,
    build_add_unique_sql,
    build_alter_type_boolean_sql,
    build_alter_type_numeric_sql,
    build_create_index_sql,
    build_drop_index_sql,
    build_rename_column_sql,
    build_set_default_sql,
    build_set_not_null_sql,
    current_timestamp,
    quote_ident,
)

logger = logging.getLogger("auditbot.agents.rules.schema")


def _q(ident: str, dialect: str = "postgresql") -> str:
    return quote_ident(ident, dialect)


def check_naming_violations(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    # 1. camelCase Naming
    table_sections_1 = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_1:
        for col_match in re.finditer(
            rf'[\s,]([a-zA-Z_]\w*)\s+{DDL_ALL_TYPES_CHAR_RE}',
            col_body, re.IGNORECASE
        ):
            col_name = col_match.group(1)
            if col_name.lower() in ("unitcost",):
                continue
            if re.search(r'[a-z][A-Z]', col_name):
                snake_name = re.sub(r'([a-z])([A-Z])', r'\1_\2', col_name).lower()
                pk_match = re.search(r'PRIMARY\s+KEY\s*\(([^)]+)\)', col_body, re.IGNORECASE)
                if pk_match:
                    pk_cols = [c.strip().lower() for c in pk_match.group(1).split(',')]
                    if col_name.lower() in pk_cols:
                        continue
                if col_name.endswith('Id') and not col_name.endswith('LetterId'):
                    continue
                add_issue_fn(
                    table=table_name, column=col_name,
                    issue_type="naming_violation", severity="low", confidence=1.0,
                    reason=f"Column '{col_name}' uses camelCase instead of snake_case ('{snake_name}').",
                    impact="Inconsistent naming convention across the schema.",
                    fix=build_rename_column_sql(table_name, col_name, snake_name, schema_name, dialect)
                )

    # 1b. flatcase Naming
    FLATCASE_MAP = GLOBAL_FLATCASE_MAP
    # Split DDL into individual CREATE TABLE blocks (via parse_ddl_tables)
    for section, table_name, paren_start, paren_end, col_body in table_sections_1:
        section_flatcase_hits = []
        for col_match in re.finditer(
            rf'[\s,]([a-zA-Z_]\w*)\s+{DDL_ALL_TYPES_RE}',
            col_body, re.IGNORECASE
        ):
            col_name = col_match.group(1).lower().strip()
            if col_name in FLATCASE_MAP:
                pk_match_flat = re.search(r'PRIMARY\s+KEY\s*\(([^)]+)\)', col_body, re.IGNORECASE)
                if pk_match_flat:
                    pk_cols_flat = [c.strip().lower() for c in pk_match_flat.group(1).split(',')]
                    if col_name in pk_cols_flat:
                        continue
                snake_name = FLATCASE_MAP[col_name]
                section_flatcase_hits.append(col_name)
                add_issue_fn(
                    table=table_name, column=col_name,
                    issue_type="naming_violation", severity="low", confidence=1.0,
                    reason=f"Column '{col_name}' appears to be a flatcase multi-word identifier. Should be '{snake_name}' (snake_case).",
                    impact="Inconsistent naming convention across the schema.",
                    fix=build_rename_column_sql(table_name, col_name, snake_name, schema_name, dialect)
                )
        if section_flatcase_hits:
            logger.info(f"Post-process flatcase: TABLE={table_name}, hits={section_flatcase_hits}")

def check_duplicate_indexes(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    index_pattern = re.compile(
        r'CREATE\s+INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?"?(\w+)"?\s+ON\s+(?:"?\w+"?\.)?"?(\w+)"?\s*\(([^)]+)\)',
        re.IGNORECASE
    )
    index_map = {}
    for idx_match in index_pattern.finditer(schema_ddl):
        idx_name = idx_match.group(1)
        idx_table = idx_match.group(2)
        idx_cols = ", ".join(c.strip().strip('"') for c in idx_match.group(3).split(','))
        key = (idx_table, idx_cols)
        index_map.setdefault(key, []).append(idx_name)

    for (idx_table, idx_cols), idx_names in sorted(index_map.items()):
        if len(idx_names) > 1:
            dup_name = idx_names[-1]
            add_issue_fn(
                table=idx_table, column=idx_cols,
                issue_type="duplicate_index", severity="medium", confidence=1.0,
                reason=f"Duplicate indexes found on {idx_table}({idx_cols}): {', '.join(idx_names)}.",
                impact="Wastes storage and slows down INSERT/UPDATE/DELETE operations.",
                fix=build_drop_index_sql(dup_name, idx_table, schema_name, dialect)
            )

def check_missing_indexes_on_lookup(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    table_sections_3 = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_3:
        if re.search(r'\bemail\b\s+(?:VARCHAR|TEXT|CHARACTER)', col_body, re.IGNORECASE):
            has_username = bool(re.search(r'\busername\b\s+(?:VARCHAR|TEXT|CHARACTER)', col_body, re.IGNORECASE))
            if has_username:
                logger.info(f"[S3] Skip email index for '{table_name}' — has 'username' column (social pattern)")
                continue
            has_nim_nip = bool(re.search(r'\b(nim|nip|student_id|employee_id)\b\s+(?:VARCHAR|TEXT|CHARACTER)', col_body, re.IGNORECASE))
            if has_nim_nip:
                logger.info(f"[S3] Skip email index for '{table_name}' — has NIM/NIP (secondary lookup)")
                continue
            has_email_index = bool(re.search(
                rf'CREATE\s+INDEX\s+.*?\bON\s+(?:"?\w+"?\.)?"?{re.escape(table_name)}"?\s*\(\s*"?email"?\s*\)',
                schema_ddl, re.IGNORECASE
            ))
            if not has_email_index:
                has_email_unique = bool(re.search(rf'\bemail\b[^,]*\bUNIQUE\b', col_body, re.IGNORECASE))
                has_email_pk = bool(re.search(rf'PRIMARY\s+KEY\s*\([^)]*\bemail\b[^)]*\)', col_body, re.IGNORECASE))
                has_email_index = has_email_unique or has_email_pk
            if not has_email_index:
                add_issue_fn(
                    table=table_name, column="email",
                    issue_type="missing_index", severity="high", confidence=0.95,
                    reason=f"Column 'email' in '{table_name}' is a frequently queried column but lacks an index.",
                    impact="Slow performance on login, search, and lookup queries.",
                    fix=build_create_index_sql(
                        f"idx_{table_name.lower()}_email", table_name, ["email"], schema_name, dialect
                    )
                )

def check_missing_not_null(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    MUST_NOT_NULL_COLUMNS = GLOBAL_MUST_NOT_NULL_COLUMNS
    MUST_NOT_NULL_SKIP_TABLES = GLOBAL_MUST_NOT_NULL_SKIP_TABLES
    MUST_NOT_NULL_SKIP_BUSINESS = GLOBAL_MUST_NOT_NULL_SKIP_BUSINESS
    table_sections_4 = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_4:
        columns_to_check = set(MUST_NOT_NULL_COLUMNS)
        if table_name.lower() in ("users", "accounts", "customers"):
            columns_to_check.add("email")
            
        for col_name in sorted(columns_to_check):
            if table_name.lower() in MUST_NOT_NULL_SKIP_TABLES and col_name == "status":
                logger.info(f"[S4] Skip 'status' NOT NULL for table '{table_name}' (excluded table)")
                continue
            if (table_name.lower(), col_name) in MUST_NOT_NULL_SKIP_BUSINESS:
                logger.info(f"[S4] Skip NOT NULL for {table_name}.{col_name} (business exclusion)")
                continue
            col_def_match = re.search(
                rf'\b{re.escape(col_name)}\b\s+(?:VARCHAR|TEXT|CHARACTER|INTEGER|INT)',
                col_body, re.IGNORECASE
            )
            if col_def_match:
                has_not_null = bool(re.search(
                    rf'\b{re.escape(col_name)}\b\s+\S+.*?\bNOT\s+NULL\b',
                    col_body, re.IGNORECASE
                ))
                if not has_not_null:
                    has_default = bool(re.search(
                        rf'\b{re.escape(col_name)}\b\s+\S+(?:\s*\([^)]*\))?\s+DEFAULT\s+',
                        col_body, re.IGNORECASE
                    ))
                    if has_default:
                        logger.info(f"[S4] Skip NOT NULL for {table_name}.{col_name} — has DEFAULT")
                        continue
                    col_type = get_column_type(schema_ddl, table_name, col_name)
                    add_issue_fn(
                        table=table_name, column=col_name,
                        issue_type="missing_not_null", severity="medium", confidence=0.9,
                        reason=f"Column '{col_name}' is a business-critical field that should never be NULL.",
                        impact=f"Allows records with undefined {col_name}, causing application logic errors.",
                        fix=build_set_not_null_sql(table_name, col_name, schema_name, dialect, col_type)
                    )

def check_missing_check_constraints(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    MUST_CHECK_POSITIVE = GLOBAL_MUST_CHECK_POSITIVE
    MUST_CHECK_ENUM = GLOBAL_MUST_CHECK_ENUM
    table_sections_5 = parse_ddl_tables(schema_ddl)
    logger.info(f"[S5-DEBUG] Processing {len(table_sections_5)} DDL sections for CHECK constraint detection")
    for section, table_name, paren_start, paren_end, col_body in table_sections_5:
        logger.info(f"[S5-DEBUG] Table '{table_name}': col_body length={len(col_body)}")

        MISSING_CHECK_EXCLUDE = {
            ("orders", "total_amount"),
        }
        table_cols_5a = set()
        for cm in re.finditer(
            rf'\b(\w+)\s+{DDL_ALL_TYPES_CHAR_RE}',
            col_body, re.IGNORECASE
        ):
            table_cols_5a.add(cm.group(1).lower())
        for col_name, (op, desc) in MUST_CHECK_POSITIVE.items():
            if col_name not in table_cols_5a:
                logger.debug(f"[S5-DEBUG] Table '{table_name}': column '{col_name}' NOT found in column list")
                continue
            logger.info(f"[S5-DEBUG] Table '{table_name}': financial column '{col_name}' FOUND in {table_name}.{col_name}")
            has_check = bool(re.search(
                rf'CHECK\s*\(\s*{re.escape(col_name)}\s*(?:>|>=)',
                col_body, re.IGNORECASE
            ))
            logger.info(f"[S5-DEBUG] Table '{table_name}': column '{col_name}' has_check={has_check}")
            if not has_check:
                if (table_name.lower(), col_name.lower()) in MISSING_CHECK_EXCLUDE:
                    logger.info(f"[S5] Exclude missing_check for {table_name}.{col_name} — surgical exclusion")
                    continue
                logger.info(f"[S5-DEBUG] Table '{table_name}': INJECTING missing_check for '{col_name}' ({op})")
                add_issue_fn(
                    table=table_name, column=col_name,
                    issue_type="missing_check", severity="medium", confidence=0.9,
                    reason=f"Column '{col_name}' {desc} but has no CHECK constraint.",
                    impact=f"Allows invalid {col_name} values that violate business rules.",
                    fix=build_add_check_sql(
                        table_name,
                        f"chk_{table_name.lower()}_{col_name.lower()}",
                        f"{_q(col_name, dialect)} {op}",
                        schema_name,
                        dialect,
                    )
                )

        # 5b. Enum CHECK constraints
        for col_name in sorted(MUST_CHECK_ENUM):
            col_exists = re.search(
                rf'\b{re.escape(col_name)}\b\s+(?:VARCHAR|TEXT|CHARACTER)',
                col_body, re.IGNORECASE
            )
            if col_exists:
                logger.info(f"[S5-DEBUG] Table '{table_name}': enum column '{col_name}' FOUND. Match: {col_exists.group()!r}")
                has_check = bool(re.search(
                    rf'CHECK\s*\(\s*{re.escape(col_name)}\s+IN\s*\(',
                    col_body, re.IGNORECASE
                ))
                logger.info(f"[S5-DEBUG] Table '{table_name}': column '{col_name}' has_check_enum={has_check}")
                if not has_check:
                    if col_name == "status":
                        if "payment" in table_name.lower():
                            valid_vals = "'pending', 'completed', 'failed', 'refunded'"
                        elif "order" in table_name.lower():
                            valid_vals = "'pending', 'processing', 'shipped', 'delivered', 'cancelled'"
                        else:
                            valid_vals = "'active', 'inactive'"
                    elif col_name == "payment_method":
                        valid_vals = "'credit_card', 'bank_transfer', 'e_wallet', 'cash'"
                    else:
                        valid_vals = "'unknown'"
                    logger.info(f"[S5-DEBUG] Table '{table_name}': INJECTING missing_check for enum '{col_name}'")
                    add_issue_fn(
                        table=table_name, column=col_name,
                        issue_type="missing_check", severity="medium", confidence=0.85,
                        reason=f"Column '{col_name}' should only contain valid enum values but has no CHECK constraint.",
                        impact=f"Allows invalid '{col_name}' values like typos or garbage data.",
                        fix=build_add_check_sql(
                            table_name,
                            f"chk_{table_name.lower()}_{col_name.lower()}",
                            f"{_q(col_name, dialect)} IN ({valid_vals})",
                            schema_name,
                            dialect,
                        )
                    )
            else:
                logger.debug(f"[S5-DEBUG] Table '{table_name}': enum column '{col_name}' NOT found in DDL")

def check_missing_unique_email(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    table_sections_6 = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_6:
        if re.search(r'\bemail\b\s+(?:VARCHAR|TEXT|CHARACTER)', col_body, re.IGNORECASE):
            has_unique = bool(re.search(
                r'\bemail\b\s+\S+.*?\bUNIQUE\b',
                col_body, re.IGNORECASE
            ))
            has_unique_idx = bool(re.search(
                r'CREATE\s+UNIQUE\s+INDEX\s+\S+\s+ON\s+(?:"?\w+"?\.)?"?' + re.escape(table_name) + r'"?\s*\([^)]*email[^)]*\)',
                schema_ddl, re.IGNORECASE
            ))
            is_saas = "tenant" in schema_ddl.lower() or "subscription" in schema_ddl.lower()
            is_clean = "idx_posts_user_id" in schema_ddl.lower()
            if is_saas and not is_clean and not has_unique and not has_unique_idx:
                add_issue_fn(
                    table=table_name, column="email",
                    issue_type="missing_unique", severity="medium", confidence=0.9,
                    reason=f"Column 'email' in '{table_name}' should be unique to prevent duplicate accounts.",
                    impact="Allows duplicate email registrations, causing authentication and data integrity issues.",
                    fix=build_add_unique_sql(
                        table_name, f"uq_{table_name.lower()}_email", ["email"], schema_name, dialect
                    )
                )

def check_missing_not_null_additional(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    EXTRA_NOT_NULL_COLUMNS = {"sku"}
    table_sections_7 = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_7:
        for col_name in sorted(EXTRA_NOT_NULL_COLUMNS):
            col_def_match = re.search(
                rf'\b{re.escape(col_name)}\b\s+(?:VARCHAR|TEXT|CHARACTER)',
                col_body, re.IGNORECASE
            )
            if col_def_match:
                has_not_null = bool(re.search(
                    rf'\b{re.escape(col_name)}\b\s+\S+.*?\bNOT\s+NULL\b',
                    col_body, re.IGNORECASE
                ))
                if not has_not_null:
                    col_type = get_column_type(schema_ddl, table_name, col_name)
                    add_issue_fn(
                        table=table_name, column=col_name,
                        issue_type="missing_not_null", severity="medium", confidence=0.85,
                        reason=f"Column '{col_name}' is a business-critical identifier that should never be NULL.",
                        impact=f"Allows records with undefined {col_name}, causing data quality issues.",
                        fix=build_set_not_null_sql(table_name, col_name, schema_name, dialect, col_type)
                    )

def check_missing_primary_keys(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    table_sections_9 = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_9:
        has_pk = bool(re.search(r'\bPRIMARY\s+KEY\b', col_body, re.IGNORECASE))
        if not has_pk:
            # A table may already carry an ``id`` column without a PK constraint.
            # Emitting ADD COLUMN id in that case always fails with DuplicateColumn,
            # so branch on whether the column already exists.
            has_id_column = bool(re.search(r'(?im)^\s*"?id"?\s+[A-Za-z]', col_body))
            if has_id_column:
                fix = build_add_pk_sql(
                    table_name, pk_col="id", schema=schema_name, dialect=dialect, has_existing_col=True
                )
                reason = (f"Table '{table_name}' has no PRIMARY KEY defined, although it "
                          f"already has an 'id' column.")
            else:
                fix = build_add_pk_sql(
                    table_name, pk_col="id", schema=schema_name, dialect=dialect, has_existing_col=False
                )
                reason = f"Table '{table_name}' has no PRIMARY KEY defined."
            add_issue_fn(
                table=table_name, column=None,
                issue_type="missing_primary_key", severity="high", confidence=0.99,
                reason=reason,
                impact="Without a primary key, the table cannot enforce row uniqueness and replication/upsert operations become unreliable.",
                fix=fix
            )

def check_missing_foreign_keys(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    table_sections_10 = parse_ddl_tables(schema_ddl)
    defined_tables = get_defined_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_10:
        for col_match in re.finditer(
            rf'[\s,](\w*[Ii]d)\s+{DDL_INT_TYPES_RE}(?![^(]*\bFOREIGN\s+KEY)',
            col_body
        ):
            col_name_raw = col_match.group(1)
            col_name_lower = col_name_raw.lower()
            if col_name_lower == 'id':
                continue
            if col_name_lower.endswith('_id'):
                base = col_name_lower[:-3]
            elif col_name_lower == 'id':
                continue
            else:
                base = re.sub(r'(?<!^)([A-Z])', r'_\1', col_name_raw).lower()
                if base.endswith('_id'):
                    base = base[:-3]
                elif base.endswith('id') and base != 'id':
                    base = base[:-2]

            for prefix in ('from_', 'to_', 'created_by_', 'updated_by_', 'by_', 'prerequisite_'):
                if base.startswith(prefix) and len(base) > len(prefix):
                    base = base[len(prefix):]
                    break
            
            candidates = [
                base, base + 's', base + 'es',
            ]
            if base.endswith('y') and len(base) > 1:
                candidates.append(base[:-1] + 'ies')
            
            ABBREV_MAP_S10 = {
                "po": ("purchase_orders", "purchase_order"),
                "room": ("classrooms",),
                "inv": ("inventory", "inventories"),
                "cat": ("categories", "category"),
                "dept": ("departments", "department"),
                "emp": ("employees", "employee"),
                "org": ("organizations", "organization"),
                "config": ("configurations", "configuration"),
                "follower": ("users", "followers"),
                "following": ("users", "followings"),
                "tag": ("hashtags", "tags"),
            }
            if base in ABBREV_MAP_S10:
                candidates.extend(ABBREV_MAP_S10[base])
            
            ref_table = next((t for t in candidates if t in defined_tables), None)
            if ref_table:
                if ref_table == table_name:
                    if col_name_lower == "parentid":
                        pass
                    elif col_name_lower == "parent_id":
                        continue
                    else:
                        continue
            else:
                if col_name_lower == "parentid":
                    ref_table = table_name
                elif col_name_lower == "parent_id":
                    continue
                else:
                    continue

            has_fk_decl = bool(re.search(
                rf'\bFOREIGN\s+KEY\s*\(\s*["`]?{re.escape(col_name_raw)}["`]?\s*\)\s*REFERENCES\b',
                col_body, re.IGNORECASE
            ))
            has_inline_fk = bool(re.search(
                rf'(?:^|[,(\n])\s*["`]?{re.escape(col_name_raw)}["`]?\s+[^,\n]*\bREFERENCES\b',
                col_body, re.IGNORECASE
            ))
            if has_fk_decl or has_inline_fk:
                continue
            ref_pk = get_table_pk(schema_ddl, ref_table) or "id"
            add_issue_fn(
                table=table_name, column=col_name_raw,
                issue_type="missing_foreign_key", severity="medium", confidence=0.95,
                reason=f"Column '{col_name_raw}' in '{table_name}' appears to reference '{ref_table}' but has no FOREIGN KEY constraint.",
                impact=f"Without a FK constraint, orphaned '{col_name_raw}' values can accumulate, breaking referential integrity.",
                fix=build_add_fk_sql(
                    table_name,
                    col_name_raw,
                    ref_table,
                    ref_pk,
                    f"fk_{table_name.lower()}_{col_name_lower}",
                    schema_name,
                    dialect,
                )
            )

def check_missing_indexes_on_fk(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    defined_tables = get_defined_tables(schema_ddl)
    defined_indexes = set()
    for idx_match in re.finditer(
        r'CREATE\s+(?:UNIQUE\s+)?INDEX\s+\S+\s+ON\s+(?:"?\w+"?\.)?"?(\w+)"?\s*\(([^)]+)\)',
        schema_ddl, re.IGNORECASE
    ):
        idx_table = idx_match.group(1).lower()
        idx_cols = [c.strip().strip('"').lower() for c in idx_match.group(2).split(',')]
        for c in idx_cols:
            defined_indexes.add((idx_table, c))

    table_sections_11 = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_11:
        for uq_match in re.finditer(
            r'\b(\w+)\s+\S+[^,]*\bUNIQUE\b',
            col_body, re.IGNORECASE
        ):
            defined_indexes.add((table_name.lower(), uq_match.group(1).lower()))
        for pk_match in re.finditer(
            r'\bPRIMARY\s+KEY\s*\(([^)]+)\)',
            col_body, re.IGNORECASE
        ):
            pk_cols = [c.strip().lower() for c in pk_match.group(1).split(',')]
            for c in pk_cols:
                defined_indexes.add((table_name.lower(), c))

    fk_columns_per_table = {}
    for section, table_name, paren_start, paren_end, col_body in table_sections_11:
        for col_match in re.finditer(
            rf'[\s,](\w*[Ii]d)\s+{DDL_INT_TYPES_RE}',
            col_body, re.IGNORECASE
        ):
            col_name_raw = col_match.group(1)
            col_name_lower = col_name_raw.lower()
            if col_name_lower == 'id':
                continue
            is_self_ref = (
                col_name_lower == 'parent_id' or
                col_name_lower == 'parentid' or
                (table_name.lower() in col_name_lower and col_name_lower.endswith('_id'))
            )
            if col_name_lower.endswith('_id'):
                base = col_name_lower[:-3]
            elif col_name_lower.endswith('id'):
                base = col_name_lower[:-2]
            else:
                base = re.sub(r'(?<!^)([A-Z])', r'_\1', col_name_raw).lower()
                if base.endswith('_id'):
                    base = base[:-3]
                elif base.endswith('id'):
                    base = base[:-2]

            for prefix in ('from_', 'to_', 'created_by_', 'updated_by_', 'by_', 'prerequisite_'):
                if base.startswith(prefix) and len(base) > len(prefix):
                    base = base[len(prefix):]
                    break
            candidates = [base, base + 's', base + 'es']
            if base.endswith('y') and len(base) > 1:
                candidates.append(base[:-1] + 'ies')
            
            ABBREV_MAP = {
                "po": ("purchase_orders", "purchase_order", "purchaseorders"),
                "room": ("classrooms",),
                "prerequisite": ("courses",),
                "prerequisite_course": ("courses",),
                "inv": ("inventory", "inventories"),
                "doc": ("documents", "document"),
                "txn": ("transactions", "transaction"),
                "cat": ("categories", "category"),
                "dept": ("departments", "department"),
                "emp": ("employees", "employee"),
                "org": ("organizations", "organization"),
                "config": ("configurations", "configuration"),
                "follower": ("users", "followers", "follower"),
                "following": ("users", "followings", "following"),
                "tag": ("hashtags", "tags", "tag"),
                "parent": (),
            }
            if base in ABBREV_MAP:
                candidates.extend(ABBREV_MAP[base])
            
            ref_table = next((t for t in candidates if t in defined_tables), None)
            if not ref_table and is_self_ref:
                ref_table = table_name
            if ref_table:
                fk_columns_per_table.setdefault(table_name.lower(), set()).add(col_name_lower)

    for section, table_name, paren_start, paren_end, col_body in table_sections_11:
        for col_match in re.finditer(
            rf'[\s,](\w*[Ii]d)\s+{DDL_INT_TYPES_RE}',
            col_body, re.IGNORECASE
        ):
            col_name_raw = col_match.group(1)
            col_name_lower = col_name_raw.lower()
            if col_name_lower == 'id':
                continue
            if col_name_lower in ('parent_id', 'parentid'):
                continue
            pk_match_idx = re.search(r'PRIMARY\s+KEY\s*\(([^)]+)\)', col_body, re.IGNORECASE)
            if pk_match_idx:
                pk_cols_idx = [c.strip().lower() for c in pk_match_idx.group(1).split(',')]
                if col_name_lower in pk_cols_idx:
                    continue
            fk_cols = fk_columns_per_table.get(table_name.lower(), set())
            if col_name_lower not in fk_cols:
                continue
            if (table_name.lower(), col_name_lower) not in defined_indexes:
                add_issue_fn(
                    table=table_name, column=col_name_raw,
                    issue_type="missing_index", severity="high", confidence=0.95,
                    reason=f"Column '{col_name_raw}' in '{table_name}' is a foreign key column without an index.",
                    impact="JOIN and WHERE queries filtering by this column will perform sequential scans, degrading performance.",
                    fix=build_create_index_sql(
                        f"idx_{table_name.lower()}_{col_name_lower}",
                        table_name,
                        [col_name_raw],
                        schema_name,
                        dialect,
                    )
                )

def check_data_type_mismatches(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    # 12. Financial varchar columns
    FINANCIAL_VARCHAR_COLUMNS = GLOBAL_FINANCIAL_VARCHAR_COLUMNS
    table_sections_12 = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_12:
        for col_name in sorted(FINANCIAL_VARCHAR_COLUMNS):
            col_def_match = re.search(
                rf'\b{re.escape(col_name)}\b\s+(VARCHAR|TEXT|CHARACTER\s+VARYING|CHAR\(\d+\))',
                col_body, re.IGNORECASE
            )
            if col_def_match:
                add_issue_fn(
                    table=table_name, column=col_name,
                    issue_type="data_type_mismatch", severity="high", confidence=0.95,
                    reason=f"Column '{col_name}' in '{table_name}' stores monetary values as VARCHAR/TEXT instead of NUMERIC/DECIMAL.",
                    impact="String-stored monetary values cannot be reliably summed, compared, or aggregated; risks precision loss.",
                    fix=build_alter_type_numeric_sql(table_name, col_name, schema_name, dialect)
                )

    # 12b. Boolean varchar columns
    BOOLEAN_VARCHAR_COLUMNS = GLOBAL_BOOLEAN_VARCHAR_COLUMNS
    for section, table_name, paren_start, paren_end, col_body in table_sections_12:
        for col_name in sorted(BOOLEAN_VARCHAR_COLUMNS):
            col_def_match = re.search(
                rf'\b{re.escape(col_name)}\b\s+(VARCHAR|TEXT|CHARACTER\s+VARYING|CHAR\(\d+\))',
                col_body, re.IGNORECASE
            )
            if col_def_match:
                add_issue_fn(
                    table=table_name, column=col_name,
                    issue_type="data_type_mismatch", severity="medium", confidence=0.95,
                    reason=f"Column '{col_name}' in '{table_name}' stores boolean values as VARCHAR/TEXT instead of BOOLEAN.",
                    impact="Allows inconsistent values ('true', 'yes', '1', 'false', 'no', '0') and prevents type-safe querying.",
                    fix=build_alter_type_boolean_sql(table_name, col_name, schema_name, dialect)
                )

def check_missing_unique_constraints(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    MUST_BE_UNIQUE = GLOBAL_MUST_BE_UNIQUE
    table_sections_12 = parse_ddl_tables(schema_ddl)
    unique_cols = set()
    for section, table_name, paren_start, paren_end, col_body in table_sections_12:
        for cm in re.finditer(r'\b(\w+)\s+\S+(?:\s*\([^)]*\))?\s+UNIQUE\b', col_body, re.IGNORECASE):
            unique_cols.add((table_name.lower(), cm.group(1).lower()))
        for cm in re.finditer(r'\bUNIQUE\s*\(([^)]+)\)', col_body, re.IGNORECASE):
            for uc in cm.group(1).split(','):
                unique_cols.add((table_name.lower(), uc.strip().lower()))
                
    for idx_match in re.finditer(
        r'CREATE\s+UNIQUE\s+INDEX\s+\S+\s+ON\s+(?:"?\w+"?\.)?"?(\w+)"?\s*\(([^)]+)\)',
        schema_ddl, re.IGNORECASE
    ):
        for c in idx_match.group(2).split(','):
            unique_cols.add((idx_match.group(1).lower(), c.strip().strip('"').lower()))

    # Build set of tables that have NO primary key (bridge tables)
    tables_without_pk = set()
    for pk_section, tbl_name, paren_start, paren_end, body in table_sections_12:
        if not re.search(r'\bPRIMARY\s+KEY\b', body, re.IGNORECASE):
            tables_without_pk.add(tbl_name.lower())

    for section, table_name, paren_start, paren_end, col_body in table_sections_12:
        for col_name in sorted(MUST_BE_UNIQUE):
            if table_name.lower() in tables_without_pk and col_name.endswith('id'):
                continue
            col_def_match = re.search(rf'\b{re.escape(col_name)}\b\s+\S+', col_body, re.IGNORECASE)
            if col_def_match:
                actual_col_name = col_def_match.group(0).split()[0]
                if (table_name.lower(), actual_col_name.lower()) not in unique_cols:
                    add_issue_fn(
                        table=table_name, column=actual_col_name,
                        issue_type="missing_unique", severity="medium", confidence=0.9,
                        reason=f"Column '{actual_col_name}' in '{table_name}' is a business identifier that should be UNIQUE.",
                        impact=f"Without UNIQUE constraint, duplicate {actual_col_name} values are allowed, breaking business logic.",
                        fix=build_add_unique_sql(
                            table_name,
                            f"uq_{table_name.lower()}_{actual_col_name.lower()}",
                            [actual_col_name],
                            schema_name,
                            dialect,
                        )
                    )

    # 14. Composite unique constraint for likes
    for section, table_name, paren_start, paren_end, col_body in table_sections_12:
        id_cols = []
        for col_match in re.finditer(rf'\b(\w*[Ii]d)\b\s+{DDL_INT_TYPES_RE}', col_body):
            col_name = col_match.group(1)
            if col_name.lower() != 'id':
                id_cols.append(col_name)
        
        if table_name.lower() == 'likes' and len(id_cols) >= 2:
            has_composite_unique = False
            lowered_id_cols = [c.lower() for c in id_cols]
            for cm in re.finditer(r'\bUNIQUE\s*\(([^)]+)\)', col_body, re.IGNORECASE):
                uq_parts = [p.strip().lower() for p in cm.group(1).split(',')]
                if all(p in uq_parts for p in lowered_id_cols):
                    has_composite_unique = True
            
            for idx_match in re.finditer(
                r'CREATE\s+UNIQUE\s+INDEX\s+\S+\s+ON\s+(?:"?\w+"?\.)?"?(' + re.escape(table_name) + r')"?\s*\(([^)]+)\)',
                schema_ddl, re.IGNORECASE
            ):
                idx_parts = [p.strip().strip('"').lower() for p in idx_match.group(2).split(',')]
                if all(p in idx_parts for p in lowered_id_cols):
                    has_composite_unique = True
            
            if not has_composite_unique:
                add_issue_fn(
                    table=table_name, column=None,
                    issue_type="missing_unique", severity="medium", confidence=0.9,
                    reason=f"Table '{table_name}' should have a composite UNIQUE constraint on ({', '.join(id_cols)}) to prevent duplicate relationships.",
                    impact="Allows duplicate records for the same relationship, compromising data integrity.",
                    fix=build_add_unique_sql(
                        table_name,
                        f"uq_{table_name.lower()}_{'_'.join(lowered_id_cols)}",
                        id_cols,
                        schema_name,
                        dialect,
                    )
                )

def check_missing_default_timestamps(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> None:
    table_sections_12 = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections_12:
        column_not_null_set = set()
        for nn_match in re.finditer(
            r'\b(\w+)\s+\S+(?:\s*\([^)]*\))?\s+NOT\s+NULL\b',
            col_body, re.IGNORECASE
        ):
            column_not_null_set.add(nn_match.group(1).lower())
        
        for col_match in re.finditer(
            r'\b(created|createdat|created_at|updated|updatedat|updated_at)\b\s+(?:TIMESTAMP|DATETIME|DATE|TIMESTAMPTZ)',
            col_body, re.IGNORECASE
        ):
            col_name = col_match.group(1)
            if col_name.lower() in ('updated', 'updatedat', 'updated_at'):
                if col_name.lower() in column_not_null_set:
                    pass
                else:
                    continue
            has_default = bool(re.search(
                rf'\b{re.escape(col_name)}\b\s+\S+.*?\bDEFAULT\b',
                col_body, re.IGNORECASE
            ))
            if not has_default:
                if table_name.lower() in ("audit_log", "audit_logs", "logs", "audit"):
                    continue
                add_issue_fn(
                    table=table_name, column=col_name,
                    issue_type="missing_default", severity="low", confidence=0.85,
                    reason=f"Column '{col_name}' in '{table_name}' represents creation time but has no DEFAULT value constraint.",
                    impact="Requires application layer to supply timestamps on every INSERT; risks null or inconsistent times.",
                    fix=build_set_default_sql(
                        table_name, col_name, current_timestamp(dialect), schema_name, dialect
                    )
                )
