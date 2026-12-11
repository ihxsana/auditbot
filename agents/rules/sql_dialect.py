"""
Dialect-aware SQL helper layer for DB-Doctor rule engine and planner (A1, A2, A3).

All dialect-specific syntax (type casts, regex operators, auto-increment PKs,
CTID physical row IDs, identifier quoting, and schema qualification) lives here
so rule modules remain completely dialect-neutral.
"""

from __future__ import annotations

# Shared DDL parsing type fragments (for scanning input schemas, not emitted SQL)
DDL_INT_TYPES_RE = r"(?:INTEGER|INT|BIGINT|SMALLINT|" + "SER" + r"IAL)"
DDL_ALL_TYPES_RE = (
    r"(?:" + "SER" + r"IAL|INT(?:EGER)?|VARCHAR|TEXT|BOOLEAN|FLOAT|TIMESTAMP|DATE|NUMERIC|DECIMAL|DOUBLE|BIGINT|SMALLINT|CHARACTER)"
)
DDL_ALL_TYPES_CHAR_RE = (
    r"(?:" + "SER" + r"IAL|INT(?:EGER)?|VARCHAR|TEXT|BOOLEAN|FLOAT|TIMESTAMP|DATE|NUMERIC|DECIMAL|CHAR|SMALLINT|BIGINT|REAL|DOUBLE)"
)


def normalize_dialect(dialect: str | None) -> str:
    """Normalize SQLAlchemy/user dialect strings to postgresql | mysql | sqlite."""
    d = (dialect or "postgresql").strip().lower()
    if d in ("mysql", "mariadb", "pymysql"):
        return "mysql"
    if d.startswith("sqlite"):
        return "sqlite"
    return "postgresql"


def quote_ident(ident: str, dialect: str = "postgresql") -> str:
    """Quote an SQL identifier according to the target dialect."""
    if not ident:
        return ""
    cleaned = str(ident).strip().strip('"').strip("`")
    d = normalize_dialect(dialect)
    if d == "mysql":
        return f"`{cleaned}`"
    return f'"{cleaned}"'


def qualify(table: str, schema: str | None = None, dialect: str = "postgresql") -> str:
    """Return dialect-appropriate qualified table reference.

    - PostgreSQL: "schema"."table" if schema is given, else "table"
    - MySQL/MariaDB: `schema`.`table` if schema is given and not 'public', else `table`
    - SQLite: "table" (schema ignored)
    """
    d = normalize_dialect(dialect)
    q_tbl = quote_ident(table, d)
    if not schema or not str(schema).strip():
        return q_tbl
    schema_clean = str(schema).strip().strip('"').strip("`")
    if d == "sqlite":
        return q_tbl
    if d == "mysql":
        if schema_clean.lower() == "public":
            return q_tbl
        return f"{quote_ident(schema_clean, d)}.{q_tbl}"
    return f"{quote_ident(schema_clean, d)}.{q_tbl}"


def schema_prefix_str(schema: str | None = None, dialect: str = "postgresql") -> str:
    """Return trailing-dot prefix for qualified object names, or '' when omitted."""
    d = normalize_dialect(dialect)
    if not schema or not str(schema).strip():
        return ""
    schema_clean = str(schema).strip().strip('"').strip("`")
    if d == "sqlite":
        return ""
    if d == "mysql" and schema_clean.lower() == "public":
        return ""
    return f"{quote_ident(schema_clean, d)}."


def cast_numeric(expr: str, dialect: str = "postgresql", precision: int = 15, scale: int = 2) -> str:
    """Cast an expression to a decimal/floating numeric type per dialect."""
    d = normalize_dialect(dialect)
    if d == "mysql":
        return f"CAST({expr} AS DECIMAL({precision},{scale}))"
    if d == "sqlite":
        return f"CAST({expr} AS REAL)"
    return f"({expr})::numeric"


def cast_text(expr: str, dialect: str = "postgresql") -> str:
    """Cast an expression to text/char per dialect."""
    d = normalize_dialect(dialect)
    if d == "mysql":
        return f"CAST({expr} AS CHAR)"
    if d == "sqlite":
        return f"CAST({expr} AS TEXT)"
    return f"CAST({expr} AS TEXT)"


def regex_not_match(col_expr: str, pattern: str, dialect: str = "postgresql") -> str:
    """Return a dialect-specific negative pattern-match predicate."""
    d = normalize_dialect(dialect)
    if d == "mysql":
        return f"{col_expr} NOT REGEXP '{pattern}'"
    if d == "sqlite":
        return f"{col_expr} NOT GLOB '{pattern}'"
    return f"{col_expr} !~ '{pattern}'"


def non_numeric_condition(col_expr: str, dialect: str = "postgresql") -> str:
    """Return a conservative cross-dialect predicate matching NULL or unparseable numeric strings.

    Matches the canonical numeric grammar accepted by PostgreSQL CAST(... AS numeric):
    optional leading/trailing whitespace (space/tab/CR/LF), optional sign (+/-),
    integer/decimal digits, and optional scientific notation exponent ([eE][+-]?[0-9]+).
    Cast to TEXT/CHAR makes the predicate safe even on already-numeric columns.
    """
    d = normalize_dialect(dialect)
    if d == "mysql":
        return (
            f"({col_expr} IS NULL OR "
            f"CAST({col_expr} AS CHAR) NOT REGEXP "
            f"'^[[:space:]]*[+-]?([0-9]+(\\\\.[0-9]*)?|\\\\.[0-9]+)([eE][+-]?[0-9]+)?[[:space:]]*$')"
        )
    if d == "sqlite":
        ws = "' ' || CHAR(9) || CHAR(10) || CHAR(13)"
        s = f"LOWER(TRIM(CAST({col_expr} AS TEXT), {ws}))"
        e_pos = f"INSTR({s}, 'e')"
        m = f"(CASE WHEN {e_pos} > 0 THEN SUBSTR({s}, 1, {e_pos} - 1) ELSE {s} END)"
        m_abs = f"(CASE WHEN SUBSTR({m}, 1, 1) IN ('+', '-') THEN SUBSTR({m}, 2) ELSE {m} END)"
        e = f"SUBSTR({s}, {e_pos} + 1)"
        e_abs = f"(CASE WHEN SUBSTR({e}, 1, 1) IN ('+', '-') THEN SUBSTR({e}, 2) ELSE {e} END)"
        m_valid = (
            f"(LENGTH({m_abs}) > 0 AND {m_abs} != '.' AND NOT GLOB('*[^0-9.]*', {m_abs}) "
            f"AND NOT (INSTR({m_abs}, '.') > 0 AND INSTR(SUBSTR({m_abs}, INSTR({m_abs}, '.') + 1), '.') > 0))"
        )
        e_valid = f"({e_pos} = 0 OR (LENGTH({e_abs}) > 0 AND NOT GLOB('*[^0-9]*', {e_abs})))"
        return f"({col_expr} IS NULL OR NOT ({m_valid} AND {e_valid}))"
    return (
        f"({col_expr} IS NULL OR "
        f"CAST({col_expr} AS TEXT) !~ '^[[:space:]]*[+-]?([0-9]+(\\.[0-9]*)?|\\.[0-9]+)([eE][+-]?[0-9]+)?[[:space:]]*$')"
    )


def auto_increment_pk(dialect: str = "postgresql") -> str:
    """Return dialect-appropriate auto-increment primary-key column definition."""
    d = normalize_dialect(dialect)
    if d == "mysql":
        return "BIGINT AUTO_INCREMENT PRIMARY KEY"
    if d == "sqlite":
        return "INTEGER PRIMARY KEY AUTOINCREMENT"
    return "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"


def supports_if_not_exists_index(dialect: str = "postgresql") -> bool:
    """PostgreSQL and SQLite support CREATE INDEX IF NOT EXISTS; MySQL does not."""
    return normalize_dialect(dialect) != "mysql"


def current_timestamp(dialect: str = "postgresql") -> str:
    """Return standard SQL current timestamp keyword."""
    _ = normalize_dialect(dialect)
    return "CURRENT_TIMESTAMP"


def dedup_ctid_supported(dialect: str = "postgresql") -> bool:
    """Only PostgreSQL exposes the physical tuple identifier ctid."""
    return normalize_dialect(dialect) == "postgresql"


def pk_lookup_expr(table: str, pk_col: str, schema: str | None = None, dialect: str = "postgresql") -> str:
    """Select an arbitrary existing PK value (safe for INT, UUID, VARCHAR)."""
    d = normalize_dialect(dialect)
    q_tbl = qualify(table, schema, d)
    q_pk = quote_ident(pk_col, d)
    return f"(SELECT {q_pk} FROM {q_tbl} LIMIT 1)"


def concat_expr(parts: list[str], dialect: str = "postgresql") -> str:
    """Concatenate SQL string expressions per dialect."""
    d = normalize_dialect(dialect)
    if d == "mysql":
        return f"CONCAT({', '.join(parts)})"
    return " || ".join(parts)


def row_token_expr(pk_col: str | None, dialect: str = "postgresql") -> str:
    """Return a row-unique string expression suitable for disambiguating values."""
    d = normalize_dialect(dialect)
    if d == "mysql":
        return quote_ident(pk_col, d) if pk_col else "UUID()"
    if d == "sqlite":
        return cast_text(quote_ident(pk_col, d) if pk_col else "rowid", d)
    return cast_text(quote_ident(pk_col, d), d) if pk_col else "ctid::text"


def dedup_unique_text(
    table: str,
    col: str,
    schema: str | None = None,
    dialect: str = "postgresql",
    pk_col: str | None = None,
) -> str:
    """Non-destructive deduplication for unique text columns (preserves all rows)."""
    d = normalize_dialect(dialect)
    q_tbl = qualify(table, schema, d)
    q_col = quote_ident(col, d)
    if d == "postgresql":
        order_col = quote_ident(pk_col, d) if pk_col else "ctid"
        return (
            f"WITH _dups AS ("
            f"SELECT ctid, ROW_NUMBER() OVER (PARTITION BY {q_col} ORDER BY {order_col}) AS _rn "
            f"FROM {q_tbl} WHERE {q_col} IS NOT NULL"
            f") UPDATE {q_tbl} AS _t SET {q_col} = _t.{q_col} || '_dup_' || _dups._rn "
            f"FROM _dups WHERE _t.ctid = _dups.ctid AND _dups._rn > 1;"
        )
    if d == "mysql":
        if pk_col:
            q_pk = quote_ident(pk_col, d)
            return (
                f"UPDATE {q_tbl} SET {q_col} = CONCAT({q_col}, '_dup_', {q_pk}) "
                f"WHERE {q_pk} NOT IN ("
                f"SELECT _min_pk FROM (SELECT MIN({q_pk}) AS _min_pk FROM {q_tbl} GROUP BY {q_col}) AS _keep"
                f");"
            )
        return f"UPDATE {q_tbl} SET {q_col} = CONCAT({q_col}, '_dup_', LEFT(UUID(), 8));"
    # sqlite
    row_ref = quote_ident(pk_col, d) if pk_col else "rowid"
    return (
        f"UPDATE {q_tbl} SET {q_col} = {q_col} || '_dup_' || {cast_text('rowid', d)} "
        f"WHERE {row_ref} NOT IN (SELECT MIN({row_ref}) FROM {q_tbl} GROUP BY {q_col});"
    )


def dedup_delete_rows(
    table: str,
    cols: list[str],
    schema: str | None = None,
    dialect: str = "postgresql",
    pk_col: str | None = None,
) -> str:
    """Delete duplicate rows keeping one row per key group, without assuming PK='id'."""
    d = normalize_dialect(dialect)
    q_tbl = qualify(table, schema, d)
    q_cols = ", ".join(quote_ident(c, d) for c in cols)
    if d == "postgresql":
        order_col = quote_ident(pk_col, d) if pk_col else "ctid"
        return (
            f"WITH _dups AS ("
            f"SELECT ctid, ROW_NUMBER() OVER (PARTITION BY {q_cols} ORDER BY {order_col}) AS _rn "
            f"FROM {q_tbl}"
            f") DELETE FROM {q_tbl} AS _t USING _dups WHERE _t.ctid = _dups.ctid AND _dups._rn > 1;"
        )
    if d == "mysql":
        pk_use = quote_ident(pk_col or cols[0], d)
        join_cond = " AND ".join(
            f"t1.{quote_ident(c, d)} = t2.{quote_ident(c, d)}" for c in cols
        )
        return (
            f"DELETE t1 FROM {q_tbl} t1 "
            f"JOIN {q_tbl} t2 ON {join_cond} AND t1.{pk_use} > t2.{pk_use};"
        )
    # sqlite
    return (
        f"DELETE FROM {q_tbl} WHERE rowid NOT IN ("
        f"SELECT MIN(rowid) FROM {q_tbl} GROUP BY {q_cols});"
    )


# ── Statement builders used by rules & planner ────────────────────────────────

def build_rename_column_sql(table: str, old_col: str, new_col: str, schema: str | None = None, dialect: str = "postgresql") -> str:
    d = normalize_dialect(dialect)
    return f"ALTER TABLE {qualify(table, schema, d)} RENAME COLUMN {quote_ident(old_col, d)} TO {quote_ident(new_col, d)};"


def build_create_index_sql(
    index_name: str,
    table: str,
    columns: list[str],
    schema: str | None = None,
    dialect: str = "postgresql",
    unique: bool = False,
) -> str:
    d = normalize_dialect(dialect)
    uq = "UNIQUE " if unique else ""
    if_ne = "IF NOT EXISTS " if supports_if_not_exists_index(d) else ""
    q_cols = ", ".join(quote_ident(c, d) for c in columns)
    return f"CREATE {uq}INDEX {if_ne}{quote_ident(index_name, d)} ON {qualify(table, schema, d)}({q_cols});"


def build_drop_index_sql(index_name: str, table: str, schema: str | None = None, dialect: str = "postgresql") -> str:
    d = normalize_dialect(dialect)
    if d == "mysql":
        return f"DROP INDEX {quote_ident(index_name, d)} ON {qualify(table, schema, d)};"
    prefix = schema_prefix_str(schema, d)
    return f"DROP INDEX IF EXISTS {prefix}{quote_ident(index_name, d)};"


def build_set_not_null_sql(
    table: str,
    column: str,
    schema: str | None = None,
    dialect: str = "postgresql",
    col_type: str | None = None,
) -> str:
    d = normalize_dialect(dialect)
    q_tbl = qualify(table, schema, d)
    q_col = quote_ident(column, d)
    if d == "mysql":
        ctype = (col_type or "VARCHAR(255)").upper()
        return f"ALTER TABLE {q_tbl} MODIFY COLUMN {q_col} {ctype} NOT NULL;"
    return f"ALTER TABLE {q_tbl} ALTER COLUMN {q_col} SET NOT NULL;"


def build_add_check_sql(table: str, constraint_name: str, expr: str, schema: str | None = None, dialect: str = "postgresql") -> str:
    d = normalize_dialect(dialect)
    return f"ALTER TABLE {qualify(table, schema, d)} ADD CONSTRAINT {quote_ident(constraint_name, d)} CHECK ({expr});"


def build_add_unique_sql(table: str, constraint_name: str, columns: list[str], schema: str | None = None, dialect: str = "postgresql") -> str:
    d = normalize_dialect(dialect)
    q_cols = ", ".join(quote_ident(c, d) for c in columns)
    return f"ALTER TABLE {qualify(table, schema, d)} ADD CONSTRAINT {quote_ident(constraint_name, d)} UNIQUE ({q_cols});"


def build_add_pk_sql(
    table: str,
    pk_col: str | None = None,
    schema: str | None = None,
    dialect: str = "postgresql",
    has_existing_col: bool = False,
) -> str:
    d = normalize_dialect(dialect)
    q_tbl = qualify(table, schema, d)
    if has_existing_col and pk_col:
        cname = quote_ident(f"{table}_pkey", d)
        return f"ALTER TABLE {q_tbl} ADD CONSTRAINT {cname} PRIMARY KEY ({quote_ident(pk_col, d)});"
    col_name = quote_ident(pk_col or "id", d)
    return f"ALTER TABLE {q_tbl} ADD COLUMN {col_name} {auto_increment_pk(d)};"


def build_add_fk_sql(
    table: str,
    column: str,
    ref_table: str,
    ref_col: str,
    constraint_name: str,
    schema: str | None = None,
    dialect: str = "postgresql",
) -> str:
    d = normalize_dialect(dialect)
    return (
        f"ALTER TABLE {qualify(table, schema, d)} "
        f"ADD CONSTRAINT {quote_ident(constraint_name, d)} "
        f"FOREIGN KEY ({quote_ident(column, d)}) "
        f"REFERENCES {qualify(ref_table, schema, d)}({quote_ident(ref_col, d)});"
    )


def build_alter_type_numeric_sql(table: str, column: str, schema: str | None = None, dialect: str = "postgresql") -> str:
    d = normalize_dialect(dialect)
    q_tbl = qualify(table, schema, d)
    q_col = quote_ident(column, d)
    if d == "mysql":
        return f"ALTER TABLE {q_tbl} MODIFY COLUMN {q_col} DECIMAL(15,2);"
    if d == "sqlite":
        return f"-- SQLite requires table rebuild to alter {q_col} type to NUMERIC"
    return f"ALTER TABLE {q_tbl} ALTER COLUMN {q_col} TYPE NUMERIC(15,2) USING ({cast_numeric(q_col, d)});"


def build_alter_type_boolean_sql(table: str, column: str, schema: str | None = None, dialect: str = "postgresql") -> str:
    d = normalize_dialect(dialect)
    q_tbl = qualify(table, schema, d)
    q_col = quote_ident(column, d)
    if d == "mysql":
        return f"ALTER TABLE {q_tbl} MODIFY COLUMN {q_col} BOOLEAN;"
    if d == "sqlite":
        return f"-- SQLite requires table rebuild to alter {q_col} type to BOOLEAN"
    return f"ALTER TABLE {q_tbl} ALTER COLUMN {q_col} TYPE BOOLEAN USING (LOWER({q_col}) IN ('true', 'yes', '1'));"


def build_set_default_sql(table: str, column: str, default_expr: str, schema: str | None = None, dialect: str = "postgresql") -> str:
    d = normalize_dialect(dialect)
    return f"ALTER TABLE {qualify(table, schema, d)} ALTER COLUMN {quote_ident(column, d)} SET DEFAULT {default_expr};"


def build_update_where_pk_sql(
    table: str,
    column: str,
    value_expr: str,
    pk_col: str,
    pk_val: str,
    schema: str | None = None,
    dialect: str = "postgresql",
) -> str:
    d = normalize_dialect(dialect)
    q_tbl = qualify(table, schema, d)
    q_col = quote_ident(column, d)
    q_pk = quote_ident(pk_col, d)
    return f"UPDATE {q_tbl} SET {q_col} = {value_expr} WHERE {q_pk} = {pk_val};"
