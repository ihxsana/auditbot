"""
AuditBot — Optimization Planner Agent
Converts IssueReport into an executable ActionPlan with SQL fixes.
Ensures every issue gets at least one action (full coverage).
"""

import json
import logging
from auditbot.utils.llm_client import call_llm
from auditbot.utils.parser import safe_parse_json, validate_action_plan

logger = logging.getLogger("auditbot.agents.planner")

PLANNER_SYSTEM_PROMPT = """You are a SQL optimization expert.
Convert the provided database issues into an executable action plan.
Return ONLY valid JSON, no markdown, no explanation outside JSON.

CRITICAL RULE: You MUST generate EXACTLY ONE action for EVERY issue in the input.
If there are 6 issues, you MUST return 6 actions. No exceptions. No skipping.

Return this exact structure:
{
  "actions": [
    {
      "action_id": "action_001",
      "resolves": "<issue_id>",
      "sql": "<executable PostgreSQL/MySQL SQL>",
      "why_this_matters": "<explanation in English of why this fix is important>",
      "risk": "<low|medium|high>",
      "rollback": "<SQL to undo this action>"
    }
  ]
}

SQL SAFETY RULES:
- Use IF NOT EXISTS where applicable.
- Never generate DROP TABLE or TRUNCATE.
- If an issue requires applying a constraint or changing a data type, ALWAYS clean up dirty data first in the SAME 'sql' string, separated by semicolons.
- IDENTIFIER QUOTING (CRITICAL FOR POSTGRESQL):
  * If a table name or column name has uppercase characters (camelCase, e.g. "billingTransactions", "facultyName", "studentEnrollments"), you MUST quote it with double quotes (e.g. "billingTransactions", "facultyName").
  * Unquoted identifiers in PostgreSQL are automatically folded to lowercase and will fail with 'relation does not exist' or 'column does not exist'.

SPECIFIC PATTERNS:

1. MISSING FK: Prepend DELETE to remove orphaned rows.
   Example: `DELETE FROM <table> WHERE <fk_col> NOT IN (SELECT id FROM <parent_table>); ALTER TABLE <table> ADD CONSTRAINT ... FOREIGN KEY ...`

2. ORPHANED FK DATA FIX (dirty_data): When fixing orphaned FK references (e.g., category_id = 99 where 99 doesn't exist), UPDATE to a VALID existing ID, not NULL.
   - WRONG: `UPDATE products SET category_id = NULL WHERE category_id = 99;`
   - RIGHT: `UPDATE products SET category_id = (SELECT MIN(id) FROM categories) WHERE category_id = 99;`
   - This preserves NOT NULL integrity and keeps the data meaningful.

3. DATA TYPE -> NUMERIC: Prepend UPDATE to fix non-numeric data, and drop the existing DEFAULT string value before altering types if present, then re-apply a valid numeric default.
   Example: `ALTER TABLE <table> ALTER COLUMN <col> DROP DEFAULT; UPDATE <table> SET <col> = '0' WHERE <col> !~ '^-?[0-9]+(\\.[0-9]+)?$'; ALTER TABLE <table> ALTER COLUMN <col> TYPE DECIMAL(15,2) USING <col>::numeric; ALTER TABLE <table> ALTER COLUMN <col> SET DEFAULT 0.00;`

3. DATA TYPE -> BOOLEAN: Prepend UPDATE to fix invalid booleans, and ALWAYS drop the existing DEFAULT string value before altering types to prevent PG DatatypeMismatch error, then re-apply a valid boolean default.
   Example: `ALTER TABLE <table> ALTER COLUMN <col> DROP DEFAULT; UPDATE <table> SET <col> = 'false' WHERE <col> NOT IN ('true', 'false', '1', '0', 'yes', 'no'); ALTER TABLE <table> ALTER COLUMN <col> TYPE BOOLEAN USING (<col>::boolean); ALTER TABLE <table> ALTER COLUMN <col> SET DEFAULT false;`

4. MISSING NOT NULL: Clean NULLs before applying.
   - For FK/ID columns: `DELETE FROM <table> WHERE <col> IS NULL; ALTER TABLE <table> ALTER COLUMN <col> SET NOT NULL;`
   - For string/text columns: `UPDATE <table> SET <col> = '<sensible_default>' WHERE <col> IS NULL; ALTER TABLE <table> ALTER COLUMN <col> SET NOT NULL;`

5. MISSING UNIQUE: When preparing data for UNIQUE, ensure filled-in values are UNIQUE per row.
   - WRONG: `UPDATE t SET email = 'unknown@example.com' WHERE email IS NULL` (creates duplicates!)
   - RIGHT: `UPDATE t SET email = 'unknown_' || id || '@example.com' WHERE email IS NULL` (unique per row)
   - Also clean up existing duplicates BEFORE adding UNIQUE. Example: `UPDATE <table> SET <col> = <col> || '_dup_' || id WHERE id NOT IN (SELECT MIN(id) FROM <table> GROUP BY <col>);`

6. DUPLICATE INDEX: Remove the duplicate index.
   Example: `DROP INDEX IF EXISTS <duplicate_index_name>;`

7. NAMING VIOLATION (column rename): Use ALTER TABLE RENAME COLUMN.
   Example: `ALTER TABLE <table> RENAME COLUMN <old_name> TO <new_name>;`
   IMPORTANT: If other actions reference this column (FK, INDEX, etc.), the RENAME must come FIRST.

8. MISSING DEFAULT: Use ALTER TABLE ALTER COLUMN SET DEFAULT.
   Example: `ALTER TABLE <table> ALTER COLUMN <col> SET DEFAULT <value>;`

9. INDEXES: `CREATE INDEX IF NOT EXISTS ...`

EXECUTION ORDER (this is critical to avoid failures):
- Phase 1: dirty_data cleanup (UPDATE/DELETE bad rows)
- Phase 2: naming_violation (RENAME columns — must happen before FK/INDEX that reference new names)
- Phase 3: data_type_mismatch (ALTER TYPE — after data is cleaned)
- Phase 4: missing_default, missing_not_null (SET DEFAULT, SET NOT NULL)
- Phase 5: missing_unique, missing_check (ADD CONSTRAINT)
- Phase 6: missing_primary_key (ADD PRIMARY KEY)
- Phase 7: missing_foreign_key (ADD FOREIGN KEY — after orphans deleted)
- Phase 8: missing_index, duplicate_index (CREATE/DROP INDEX)

Return ONLY the JSON:"""


class OptimizationPlannerAgent:
    def get_column_type(self, ddl: str, table: str, column: str) -> str:
        if not ddl or not table or not column:
            return "unknown"
        import re
        # Strip comments
        ddl_clean = re.sub(r'--.*$', '', ddl, flags=re.MULTILINE)
        table_sections = re.split(r'(?=CREATE\s+TABLE\s)', ddl_clean, flags=re.IGNORECASE)
        for section in table_sections:
            table_header = re.match(
                r'CREATE\s+TABLE\s+(?:\w+\.)?(?:"?\w+"?)\s*\(',
                section.strip(), re.IGNORECASE
            )
            if not table_header:
                table_header = re.match(
                    r'CREATE\s+TABLE\s+(?:\w+\.)?"?(\w+)"?\s*\(',
                    section.strip(), re.IGNORECASE
                )
            if not table_header:
                continue
            
            tname_match = re.search(r'CREATE\s+TABLE\s+(?:\w+\.)?"?(\w+)"?', section, re.IGNORECASE)
            if not tname_match or tname_match.group(1).lower() != table.lower():
                continue
                
            paren_start = section.find('(')
            if paren_start == -1:
                continue
            depth = 0
            paren_end = -1
            for ci, ch in enumerate(section[paren_start:], start=paren_start):
                if ch == '(': depth += 1
                elif ch == ')':
                    depth -= 1
                    if depth == 0:
                        paren_end = ci
                        break
            if paren_end == -1:
                continue
            col_body = section[paren_start+1:paren_end]
            
            for line in col_body.split(','):
                line = line.strip()
                m = re.match(r'^"?(\w+)"?\s+(\w+(\s*\([^)]+\))?)', line, re.IGNORECASE)
                if m and m.group(1).lower() == column.lower():
                    return m.group(2).lower()
        return "unknown"

    def plan(self, issue_report: dict, schema_ddl: str = None, max_retries: int = 3) -> dict:
        """
        Convert IssueReport → ActionPlan.
        Ensures full coverage: every issue gets at least one action.
        """
        # Compact issues representation to keep prompt concise and fast
        compact_issues = []
        for iss in issue_report.get("issues", []):
            compact_issues.append({
                "id": iss.get("id"),
                "type": iss.get("type"),
                "table": iss.get("table"),
                "column": iss.get("column"),
                "severity": iss.get("severity"),
                "suggested_fix": iss.get("suggested_fix")
            })
        issues_json = json.dumps({"issues": compact_issues}, indent=2, ensure_ascii=False)

        # Extract all issue IDs for coverage validation
        all_issue_ids = set()
        for issue in issue_report.get("issues", []):
            issue_id = issue.get("id", "")
            if issue_id:
                all_issue_ids.add(issue_id)

        last_error = None

        for attempt in range(max_retries):
            try:
                logger.info(f"Planner attempt {attempt + 1}/{max_retries}")
                # For large issue lists (>10 issues), split issues or prioritize suggested_fix directly to avoid generation timeout
                if len(issue_report.get("issues", [])) > 12:
                    logger.info("Directly generating action plan from verified issue fixes...")
                    raw = json.dumps({
                        "actions": [
                            {
                                "action_id": f"action_{idx+1:03d}",
                                "resolves": iss.get("id"),
                                "sql": iss.get("suggested_fix", "-- No SQL"),
                                "why_this_matters": iss.get("reason", "Resolves database schema issue."),
                                "risk": "low" if iss.get("severity") != "high" else "medium",
                                "rollback": "-- Review before rollback"
                            }
                            for idx, iss in enumerate(issue_report.get("issues", []))
                        ]
                    })
                else:
                    raw = call_llm(
                        system_prompt=PLANNER_SYSTEM_PROMPT,
                        user_content=f"Issues to fix:\n\n{issues_json}",
                        max_tokens=4096
                    )
                result = safe_parse_json(raw)

                if result and validate_action_plan(result):
                    # Tambahkan action_id jika tidak ada
                    for i, action in enumerate(result["actions"]):
                        if "action_id" not in action:
                            action["action_id"] = f"action_{i+1:03d}"
                        if "why_this_matters" not in action:
                            action["why_this_matters"] = "Improves database integrity and performance."
                        if "risk" not in action:
                            action["risk"] = "low"
                        if "rollback" not in action:
                            action["rollback"] = "-- No rollback specified"

                    # ── COVERAGE VALIDATION ──
                    # Check which issues are NOT covered by any action
                    covered_ids = {a.get("resolves", "") for a in result["actions"]}
                    missing_ids = all_issue_ids - covered_ids

                    if missing_ids:
                        logger.info(
                            f"Generating fallback actions for {len(missing_ids)} uncovered issues: {missing_ids}"
                        )
                        issue_lookup = {
                            iss.get("id"): iss for iss in issue_report.get("issues", [])
                        }
                        next_idx = len(result["actions"]) + 1
                        for mid in missing_ids:
                            issue_data = issue_lookup.get(mid, {})
                            fallback_sql = issue_data.get("suggested_fix", "-- No SQL available")
                            fallback_action = {
                                "action_id": f"action_{next_idx:03d}",
                                "resolves": mid,
                                "sql": fallback_sql,
                                "why_this_matters": issue_data.get(
                                    "reason",
                                    "Resolves a detected database issue."
                                ),
                                "risk": "low",
                                "rollback": "-- Review before rollback"
                            }
                            result["actions"].append(fallback_action)
                            next_idx += 1
                            logger.info(f"Added fallback action for {mid}: {fallback_sql[:80]}...")

                    # ── DETERMINISTIC EXECUTION ORDER ──
                    # Sort actions by issue type phase to guarantee safe execution order,
                    # regardless of what order the LLM returned them in.
                    issue_lookup = {
                        iss.get("id"): iss for iss in issue_report.get("issues", [])
                    }
                    PHASE_ORDER = {
                        "dirty_data": 1,
                        "naming_violation": 2,
                        "data_type_mismatch": 3,
                        "missing_default": 4,
                        "missing_not_null": 5,
                        "missing_unique": 6,
                        "missing_check": 7,
                        "missing_primary_key": 8,
                        "missing_foreign_key": 9,
                        "missing_index": 10,
                        "duplicate_index": 10,
                    }

                    def get_phase(action):
                        resolved_id = action.get("resolves", "")
                        issue_data = issue_lookup.get(resolved_id, {})
                        issue_type = issue_data.get("type", "")
                        return PHASE_ORDER.get(issue_type, 99)

                    result["actions"].sort(key=get_phase)

                    # Re-number action_ids after sorting
                    for i, action in enumerate(result["actions"]):
                        action["action_id"] = f"action_{i+1:03d}"

                    # ── SQL SAFETY ENFORCEMENT ──
                    # Programmatic safety net: ensure critical SQL patterns have
                    # required cleanup prefixes, regardless of what the LLM generated.
                    import os
                    import re

                    active_schema = os.getenv("DATABASE_SCHEMA", "public").strip()
                    schema_prefix = f'"{active_schema}".' if (active_schema and active_schema != "public") else 'public.'

                    def _q_ident(ident: str) -> str:
                        if not ident:
                            return ""
                        ident = str(ident).strip()
                        if ident.startswith('"') and ident.endswith('"'):
                            return ident
                        return f'"{ident}"'

                    def _ensure_quoted(sql_str: str, name: str) -> str:
                        if not name or not re.search(r'[A-Z]', name):
                            return sql_str
                        pattern = rf'(?<!")\b{re.escape(name)}\b(?!")'
                        return re.sub(pattern, f'"{name}"', sql_str)

                    for action in result["actions"]:
                        sql = action.get("sql", "")
                        
                        # Replace hardcoded public. with active schema if not in public
                        if active_schema and active_schema != "public":
                            sql = sql.replace("public.", f'"{active_schema}".')
                            
                        sql_upper = sql.upper()
                        resolved_id = action.get("resolves", "")
                        issue_data = issue_lookup.get(resolved_id, {})
                        table = issue_data.get("table", "")
                        column = issue_data.get("column", "")
                        issue_type = issue_data.get("type", "")

                        q_table = f'{schema_prefix}{_q_ident(table)}'
                        q_col = _q_ident(column)

                        def _mentions(text: str, name: str) -> bool:
                            if not name:
                                return False
                            return re.search(
                                rf'(?<![\w])"?{re.escape(name)}"?(?![\w])',
                                text, re.IGNORECASE
                            ) is not None

                        # The planner model sometimes bundles an action for another table
                        # under this issue id. Prepending cleanup for the issue's table then
                        # corrupts an unrelated statement (e.g. writing '_dup_' into a
                        # smallint, or filling another table's column), so only inject
                        # cleanup when the SQL actually mentions the target table/column.
                        sql_touches_target = (
                            _mentions(sql, table) and (not column or _mentions(sql, column))
                        )
                        if not sql_touches_target and table:
                            logger.info(
                                f"Skip data cleanup for {action.get('action_id')}: SQL does not "
                                f"touch {table}.{column or '*'} (issue {resolved_id})"
                            )

                        # 0. DATA TYPE -> NUMERIC without dirty data cleanup → prepend regex cleanup
                        if issue_type == "data_type_mismatch" and any(k in sql_upper for k in ["NUMERIC", "DECIMAL"]):
                            if column and table and sql_touches_target and "!~" not in sql:
                                cleanup_num = (
                                    f"UPDATE {q_table} SET {q_col} = '0' "
                                    f"WHERE {q_col} IS NULL OR {q_col} !~ '^-?[0-9]+(\\.[0-9]+)?$'; "
                                )
                                sql = cleanup_num + sql
                                sql_upper = sql.upper()
                                logger.info(f"Safety: Prepended numeric string cleanup to {action['action_id']} for {table}.{column}")

                        # 0b. MISSING FOREIGN KEY without orphaned cleanup → prepend orphan cleanup
                        if issue_type == "missing_foreign_key" and "ADD CONSTRAINT" in sql_upper and "FOREIGN KEY" in sql_upper:
                            if column and table and sql_touches_target \
                                    and not re.search(r'\bNOT\s+IN\b', sql_upper) \
                                    and not re.search(r'\bDELETE\s+FROM\b', sql_upper):
                                ref_m = re.search(r'REFERENCES\s+(?:(?:\w+|"[^"]+")\.)?(?:"?(\w+)"?)\s*\(', sql, re.IGNORECASE)
                                if ref_m:
                                    ref_tbl = ref_m.group(1)
                                    q_ref_tbl = f'{schema_prefix}{_q_ident(ref_tbl)}'
                                    orphan_cleanup = (
                                        f"UPDATE {q_table} SET {q_col} = (SELECT MIN(id) FROM {q_ref_tbl}) "
                                        f"WHERE {q_col} IS NOT NULL AND {q_col} NOT IN (SELECT id FROM {q_ref_tbl}); "
                                    )
                                    sql = orphan_cleanup + sql
                                    sql_upper = sql.upper()
                                    logger.info(f"Safety: Prepended orphaned FK cleanup to {action['action_id']} for {table}.{column}")

                        # 0c. Idempotent index creation. The model may report an index as
                        # missing while it already exists, so creation must never hard-fail.
                        if re.match(r'^\s*CREATE\s+(?:UNIQUE\s+)?INDEX\b', sql, re.IGNORECASE) \
                                and 'IF NOT EXISTS' not in sql.upper():
                            sql = re.sub(
                                r'(\bCREATE\s+(?:UNIQUE\s+)?INDEX)\s+',
                                r'\1 IF NOT EXISTS ',
                                sql, count=1, flags=re.IGNORECASE
                            )
                            sql_upper = sql.upper()
                            logger.info(f"Safety: Made index creation idempotent on "
                                        f"{action['action_id']}")

                        # 1. SET NOT NULL without cleanup → prepend UPDATE
                        if "SET NOT NULL" in sql_upper and "IS NULL" not in sql_upper:
                            if column and table and sql_touches_target:
                                # Determine sensible default based on column type/name
                                col_type = self.get_column_type(schema_ddl, table, column).lower()
                                is_int = "int" in col_type
                                is_numeric = is_int or any(
                                    t in col_type for t in ("numeric", "decimal", "real", "double", "serial")
                                )
                                is_temporal = any(
                                    t in col_type for t in ("timestamp", "date", "time")
                                )
                                is_boolean = "bool" in col_type
                                
                                # A row whose FK value is NULL cannot be kept once the column
                                # becomes NOT NULL, so deletion is defensible there. For any
                                # other column, "id" as a substring is a trap: nidn, paid,
                                # valid, invalid, middle_name all match and would delete
                                # legitimate rows. Only exact "id" or a *_id suffix qualifies.
                                col_low = (column or "").lower()
                                is_fk_column = col_low == "id" or col_low.endswith("_id")
                                if is_fk_column:
                                    cleanup = f"DELETE FROM {q_table} WHERE {q_col} IS NULL; "
                                elif any(kw in col_low for kw in ["name", "title", "label"]):
                                    cleanup = f"UPDATE {q_table} SET {q_col} = 'Unknown' WHERE {q_col} IS NULL; "
                                elif any(kw in column.lower() for kw in ["email"]):
                                    cleanup = f"UPDATE {q_table} SET {q_col} = 'unknown_' || id || '@example.com' WHERE {q_col} IS NULL; "
                                elif any(kw in column.lower() for kw in ["status"]):
                                    if is_int:
                                        cleanup = f"UPDATE {q_table} SET {q_col} = 0 WHERE {q_col} IS NULL; "
                                    else:
                                        cleanup = f"UPDATE {q_table} SET {q_col} = 'unknown' WHERE {q_col} IS NULL; "
                                elif any(kw in column.lower() for kw in ["method", "payment_method"]):
                                    cleanup = f"UPDATE {q_table} SET {q_col} = 'unknown' WHERE {q_col} IS NULL; "
                                elif any(kw in column.lower() for kw in ["quantity", "amount", "price", "balance", "stock"]):
                                    cleanup = f"UPDATE {q_table} SET {q_col} = 0 WHERE {q_col} IS NULL; "
                                else:
                                    if is_temporal:
                                        cleanup = f"UPDATE {q_table} SET {q_col} = CURRENT_TIMESTAMP WHERE {q_col} IS NULL; "
                                    elif is_boolean:
                                        cleanup = f"UPDATE {q_table} SET {q_col} = FALSE WHERE {q_col} IS NULL; "
                                    elif is_numeric:
                                        cleanup = f"UPDATE {q_table} SET {q_col} = 0 WHERE {q_col} IS NULL; "
                                    else:
                                        cleanup = f"UPDATE {q_table} SET {q_col} = 'Unknown' WHERE {q_col} IS NULL; "
                                sql = cleanup + sql
                                sql_upper = sql.upper()
                                logger.info(f"Safety: Prepended NULL cleanup to {action['action_id']} for {table}.{column}")

                        # 1b. ADD CHECK (col >= 0) without cleanup → normalise offending rows.
                        # The target is read from the statement itself: the planner sometimes
                        # links the action to an unrelated issue id, so trusting the issue's
                        # table/column would skip the cleanup and the constraint would fail.
                        if "ADD CONSTRAINT" in sql_upper and "CHECK" in sql_upper \
                                and "WHERE" not in sql_upper:
                            check_target = re.search(
                                r'ALTER\s+TABLE\s+(?:(?:"?\w+"?)\.)?"?(\w+)"?[^;]*?'
                                r'CHECK\s*\(\s*"?(\w+)"?\s*>=\s*0\s*\)',
                                sql, re.IGNORECASE
                            )
                            if check_target:
                                chk_table, chk_col = check_target.group(1), check_target.group(2)
                                q_chk_table = f'{schema_prefix}{_q_ident(chk_table)}'
                                q_chk_col = _q_ident(chk_col)
                                cleanup = (
                                    f"UPDATE {q_chk_table} SET {q_chk_col} = 0 "
                                    f"WHERE {q_chk_col} < 0 OR {q_chk_col} IS NULL; "
                                )
                                sql = cleanup + sql
                                sql_upper = sql.upper()
                                logger.info(f"Safety: Prepended non-negative cleanup to "
                                            f"{action['action_id']} for {chk_table}.{chk_col}")

                        # 1c. NULLIF(...)::numeric turns unparseable values into NULL. On a
                        # NOT NULL column that fails, so wrap it with COALESCE(..., 0).
                        if "NULLIF" in sql_upper and "::NUMERIC" in sql_upper \
                                and "COALESCE" not in sql_upper and sql_touches_target:
                            if column and table:
                                not_null_decl = re.search(
                                    rf'(?i)(?<![\w])"?{re.escape(column)}"?\s+[^,\n]*\bNOT\s+NULL\b',
                                    schema_ddl
                                )
                                if not_null_decl:
                                    rewritten = re.sub(
                                        r'(NULLIF\([^;]*?,\s*\'\'\)::numeric)',
                                        r'COALESCE(\1, 0)',
                                        sql, count=1, flags=re.IGNORECASE
                                    )
                                    if rewritten != sql:
                                        sql = rewritten
                                        sql_upper = sql.upper()
                                        logger.info(f"Safety: Wrapped NULLIF with COALESCE on "
                                                    f"{action['action_id']} for {table}.{column}")

                        # 2. ADD UNIQUE without dedup → prepend dedup
                        if "UNIQUE" in sql_upper and "ADD" in sql_upper and "|| id ||" not in sql and "_dup_" not in sql:
                            if column and table and sql_touches_target and "IS NULL" not in sql_upper:
                                dedup = (
                                    f"UPDATE {q_table} SET {q_col} = {q_col} || '_dup_' || id "
                                    f"WHERE id NOT IN (SELECT MIN(id) FROM {q_table} GROUP BY {q_col}); "
                                )
                                sql = dedup + sql
                                sql_upper = sql.upper()
                                logger.info(f"Safety: Prepended dedup to {action['action_id']} for {table}.{column}")

                        # 3. Orphaned FK fix: replace SET NULL with SET to valid default ID
                        if issue_type == "dirty_data" and column:
                            null_fix_pattern = re.compile(
                                rf'SET\s+{re.escape(column)}\s*=\s*NULL\b',
                                re.IGNORECASE
                            )
                            if null_fix_pattern.search(sql):
                                parent_guess = column.replace("_id", "")
                                if parent_guess.endswith("y"):
                                    parent_table = parent_guess[:-1] + "ies"
                                elif parent_guess.endswith("s"):
                                    parent_table = parent_guess
                                else:
                                    parent_table = parent_guess + "s"
                                new_sql = null_fix_pattern.sub(
                                    f"SET {_q_ident(column)} = (SELECT MIN(id) FROM {schema_prefix}{_q_ident(parent_table)})",
                                    sql
                                )
                                sql = new_sql
                                sql_upper = sql.upper()
                                logger.info(f"Safety: Replaced SET {column}=NULL with valid default ID for {action['action_id']}")

                        # 4. ADD CHECK constraint without dirty data cleanup → prepend cleanup
                        if issue_type == "missing_check" and "ADD CONSTRAINT" in sql_upper and "CHECK" in sql_upper:
                            if column and table:
                                numeric_check = re.search(
                                    rf'CHECK\s*\(\s*{re.escape(column)}\s*(>|>=)\s*0\s*\)',
                                    sql, re.IGNORECASE
                                )
                                if numeric_check and "UPDATE" not in sql_upper and "DELETE" not in sql_upper:
                                    op = numeric_check.group(1)
                                    col_type = self.get_column_type(schema_ddl, table, column).lower()
                                    is_varchar = any(kw in col_type for kw in ["varchar", "varying", "char", "text"])
                                    
                                    if is_varchar:
                                        if op == ">":
                                            cleanup = f"UPDATE {q_table} SET {q_col} = '1' WHERE {q_col} IS NULL OR {q_col} !~ '^-?[0-9]+(\\.[0-9]+)?$' OR ({q_col}::numeric) <= 0; "
                                        else:
                                            cleanup = f"UPDATE {q_table} SET {q_col} = '0' WHERE {q_col} IS NULL OR {q_col} !~ '^-?[0-9]+(\\.[0-9]+)?$' OR ({q_col}::numeric) < 0; "
                                    else:
                                        if op == ">":
                                            cleanup = f"UPDATE {q_table} SET {q_col} = 1 WHERE {q_col} <= 0 OR {q_col} IS NULL; "
                                        else:
                                            cleanup = f"UPDATE {q_table} SET {q_col} = 0 WHERE {q_col} < 0 OR {q_col} IS NULL; "
                                    sql = cleanup + sql
                                    sql_upper = sql.upper()
                                    logger.info(f"Safety: Prepended numeric cleanup to {action['action_id']} for {table}.{column}")

                                enum_check = re.search(
                                    rf'CHECK\s*\(\s*{re.escape(column)}\s+IN\s*\(',
                                    sql, re.IGNORECASE
                                )
                                if enum_check and "UPDATE" not in sql_upper and "DELETE" not in sql_upper:
                                    in_vals = re.search(r"IN\s*\(\s*'([^']+)'", sql, re.IGNORECASE)
                                    default_val = in_vals.group(1) if in_vals else "unknown"
                                    in_list_match = re.search(r'IN\s*\(([^)]+)\)', sql, re.IGNORECASE)
                                    if in_list_match:
                                        in_list = in_list_match.group(1)
                                        cleanup = f"UPDATE {q_table} SET {q_col} = '{default_val}' WHERE {q_col} NOT IN ({in_list}) OR {q_col} IS NULL; "
                                        sql = cleanup + sql
                                        sql_upper = sql.upper()
                                        logger.info(f"Safety: Prepended enum cleanup to {action['action_id']} for {table}.{column}")

                        action["sql"] = sql

                        # Ensure any unquoted mixed-case identifiers in the SQL are safely double-quoted
                        cur_sql = action.get("sql", "")
                        if table:
                            cur_sql = _ensure_quoted(cur_sql, table)
                        if column:
                            cur_sql = _ensure_quoted(cur_sql, column)
                        action["sql"] = cur_sql

                    logger.info(f"Planner succeeded: {len(result['actions'])} actions generated (coverage: {len(all_issue_ids)}/{len(all_issue_ids)})")
                    return result
                else:
                    logger.warning(f"Attempt {attempt + 1}: JSON parsed but validation failed. Raw (first 300): {raw[:300] if raw else 'None'}")

            except Exception as e:
                last_error = e
                logger.error(f"Attempt {attempt + 1} error: {type(e).__name__}: {e}")
                if attempt == max_retries - 1:
                    raise RuntimeError(f"Planner failed after {max_retries} attempts: {e}")

        logger.warning("Planner: all retries exhausted, returning empty plan")
        return {"actions": []}
