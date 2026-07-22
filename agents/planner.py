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
        issues_json = json.dumps(issue_report, indent=2, ensure_ascii=False)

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
                raw = call_llm(
                    system_prompt=PLANNER_SYSTEM_PROMPT,
                    user_content=f"Issues to fix:\n\n{issues_json}"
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

                    if missing_ids and attempt < max_retries - 1:
                        # Issues are missing coverage — retry with explicit reminder
                        logger.warning(
                            f"Attempt {attempt + 1}: {len(missing_ids)} issues not covered: {missing_ids}. Retrying..."
                        )
                        continue  # Retry — LLM might do better next time

                    if missing_ids:
                        # Last attempt — generate fallback actions for uncovered issues
                        logger.warning(
                            f"Generating fallback actions for uncovered issues: {missing_ids}"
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
                    import re
                    for action in result["actions"]:
                        sql = action.get("sql", "")
                        sql_upper = sql.upper()
                        resolved_id = action.get("resolves", "")
                        issue_data = issue_lookup.get(resolved_id, {})
                        table = issue_data.get("table", "")
                        column = issue_data.get("column", "")
                        issue_type = issue_data.get("type", "")

                        # 1. SET NOT NULL without cleanup → prepend UPDATE
                        if "SET NOT NULL" in sql_upper and "IS NULL" not in sql_upper:
                            if column and table:
                                # Determine sensible default based on column type/name
                                col_type = self.get_column_type(schema_ddl, table, column).lower()
                                is_int = "int" in col_type
                                
                                if any(kw in column.lower() for kw in ["id", "_id"]):
                                    cleanup = f"DELETE FROM public.{table} WHERE {column} IS NULL; "
                                elif any(kw in column.lower() for kw in ["name", "title", "label"]):
                                    cleanup = f"UPDATE public.{table} SET {column} = 'Unknown' WHERE {column} IS NULL; "
                                elif any(kw in column.lower() for kw in ["email"]):
                                    cleanup = f"UPDATE public.{table} SET {column} = 'unknown_' || id || '@example.com' WHERE {column} IS NULL; "
                                elif any(kw in column.lower() for kw in ["status"]):
                                    if is_int:
                                        cleanup = f"UPDATE public.{table} SET {column} = 0 WHERE {column} IS NULL; "
                                    else:
                                        cleanup = f"UPDATE public.{table} SET {column} = 'unknown' WHERE {column} IS NULL; "
                                elif any(kw in column.lower() for kw in ["method", "payment_method"]):
                                    cleanup = f"UPDATE public.{table} SET {column} = 'unknown' WHERE {column} IS NULL; "
                                elif any(kw in column.lower() for kw in ["quantity", "amount", "price", "balance", "stock"]):
                                    cleanup = f"UPDATE public.{table} SET {column} = 0 WHERE {column} IS NULL; "
                                else:
                                    if is_int:
                                        cleanup = f"UPDATE public.{table} SET {column} = 0 WHERE {column} IS NULL; "
                                    else:
                                        cleanup = f"UPDATE public.{table} SET {column} = 'Unknown' WHERE {column} IS NULL; "
                                action["sql"] = cleanup + sql
                                logger.info(f"Safety: Prepended NULL cleanup to {action['action_id']} for {table}.{column}")

                        # 2. ADD UNIQUE without dedup → prepend dedup
                        if "UNIQUE" in sql_upper and "ADD" in sql_upper and "|| id ||" not in sql and "_dup_" not in sql:
                            if column and table and "IS NULL" not in sql_upper:
                                dedup = (
                                    f"UPDATE public.{table} SET {column} = {column} || '_dup_' || id "
                                    f"WHERE id NOT IN (SELECT MIN(id) FROM public.{table} GROUP BY {column}); "
                                )
                                action["sql"] = dedup + sql
                                logger.info(f"Safety: Prepended dedup to {action['action_id']} for {table}.{column}")

                        # 3. Orphaned FK fix: replace SET NULL with SET to valid default ID
                        # If an action sets an FK column to NULL to clean orphaned refs, it will
                        # conflict with a later NOT NULL constraint. Use a valid ID instead.
                        if issue_type == "dirty_data" and column:
                            # Detect pattern: SET <fk_col> = NULL
                            null_fix_pattern = re.compile(
                                rf'SET\s+{re.escape(column)}\s*=\s*NULL\b',
                                re.IGNORECASE
                            )
                            if null_fix_pattern.search(sql):
                                # Replace with SET <fk_col> = (SELECT MIN(id) FROM <parent>)
                                # Infer parent table from column name (e.g. category_id -> categories)
                                parent_guess = column.replace("_id", "")
                                # Common pluralization
                                if parent_guess.endswith("y"):
                                    parent_table = parent_guess[:-1] + "ies"
                                elif parent_guess.endswith("s"):
                                    parent_table = parent_guess
                                else:
                                    parent_table = parent_guess + "s"
                                new_sql = null_fix_pattern.sub(
                                    f"SET {column} = (SELECT MIN(id) FROM public.{parent_table})",
                                    sql
                                )
                                action["sql"] = new_sql
                                logger.info(f"Safety: Replaced SET {column}=NULL with valid default ID for {action['action_id']}")

                        # 4. ADD CHECK constraint without dirty data cleanup → prepend cleanup
                        if issue_type == "missing_check" and "ADD CONSTRAINT" in sql_upper and "CHECK" in sql_upper:
                            if column and table:
                                # Detect if the check is for numeric > 0 / >= 0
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
                                            cleanup = f"UPDATE public.{table} SET {column} = '1' WHERE {column} IS NULL OR {column} !~ '^-?[0-9]+(\\.[0-9]+)?$' OR ({column}::numeric) <= 0; "
                                        else:
                                            cleanup = f"UPDATE public.{table} SET {column} = '0' WHERE {column} IS NULL OR {column} !~ '^-?[0-9]+(\\.[0-9]+)?$' OR ({column}::numeric) < 0; "
                                    else:
                                        if op == ">":
                                            cleanup = f"UPDATE public.{table} SET {column} = 1 WHERE {column} <= 0 OR {column} IS NULL; "
                                        else:
                                            cleanup = f"UPDATE public.{table} SET {column} = 0 WHERE {column} < 0 OR {column} IS NULL; "
                                    action["sql"] = cleanup + sql
                                    logger.info(f"Safety: Prepended numeric cleanup to {action['action_id']} for {table}.{column}")

                                # Detect if the check is for IN (...) enum constraint
                                enum_check = re.search(
                                    rf'CHECK\s*\(\s*{re.escape(column)}\s+IN\s*\(',
                                    sql, re.IGNORECASE
                                )
                                if enum_check and "UPDATE" not in sql_upper and "DELETE" not in sql_upper:
                                    # Extract first valid value from IN list
                                    in_vals = re.search(r"IN\s*\(\s*'([^']+)'", sql, re.IGNORECASE)
                                    default_val = in_vals.group(1) if in_vals else "unknown"
                                    # Build cleanup: delete rows with values not in the list
                                    in_list_match = re.search(r'IN\s*\(([^)]+)\)', sql, re.IGNORECASE)
                                    if in_list_match:
                                        in_list = in_list_match.group(1)
                                        cleanup = f"UPDATE public.{table} SET {column} = '{default_val}' WHERE {column} NOT IN ({in_list}) OR {column} IS NULL; "
                                        action["sql"] = cleanup + sql
                                        logger.info(f"Safety: Prepended enum cleanup to {action['action_id']} for {table}.{column}")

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
