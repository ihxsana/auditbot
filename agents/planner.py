"""
AuditBot — Optimization Planner Agent
Converts IssueReport into an executable ActionPlan with SQL fixes.
Ensures every issue gets at least one action (full coverage).
"""

import json
import logging
import os
import re
import time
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
    @staticmethod
    def _split_top_level_commas(body: str) -> list[str]:
        """Split a CREATE TABLE body on commas outside parentheses and quotes."""
        parts: list[str] = []
        cur: list[str] = []
        depth = 0
        in_sq = False
        in_dq = False
        for ch in body:
            if ch == "'" and not in_dq:
                in_sq = not in_sq
            elif ch == '"' and not in_sq:
                in_dq = not in_dq
            elif not in_sq and not in_dq:
                if ch == '(':
                    depth += 1
                elif ch == ')' and depth > 0:
                    depth -= 1
                elif ch == ',' and depth == 0:
                    parts.append("".join(cur).strip())
                    cur = []
                    continue
            cur.append(ch)
        if cur:
            tail = "".join(cur).strip()
            if tail:
                parts.append(tail)
        return parts

    def _find_table_body(self, ddl: str, table: str) -> str | None:
        """Locate the top-level parenthesized body for ``table`` in ``ddl``."""
        if not ddl or not table:
            return None
        ddl_clean = re.sub(r'--.*$', '', ddl, flags=re.MULTILINE)
        table_sections = re.split(
            r'(?=CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?)',
            ddl_clean,
            flags=re.IGNORECASE,
        )
        for section in table_sections:
            table_header = re.match(
                r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:"?\w+"?\.)?"?(\w+)"?\s*\(',
                section.strip(),
                re.IGNORECASE,
            )
            if not table_header or table_header.group(1).lower() != table.lower():
                continue
            paren_start = section.find('(')
            if paren_start == -1:
                continue
            depth = 0
            paren_end = -1
            for ci, ch in enumerate(section[paren_start:], start=paren_start):
                if ch == '(':
                    depth += 1
                elif ch == ')':
                    depth -= 1
                    if depth == 0:
                        paren_end = ci
                        break
            if paren_end != -1:
                return section[paren_start + 1:paren_end]
        return None

    def get_column_type(self, ddl: str, table: str, column: str) -> str:
        col_body = self._find_table_body(ddl, table)
        if not col_body or not column:
            return "unknown"
        for line in self._split_top_level_commas(col_body):
            m = re.match(r'^"?(\w+)"?\s+(\w+(?:\s*\([^)]+\))?)', line, re.IGNORECASE)
            if m and m.group(1).lower() == column.lower():
                return m.group(2).lower()
        return "unknown"

    def get_table_pk(self, ddl: str, table: str) -> str | None:
        """Return the primary key column name for ``table`` if defined, else None."""
        col_body = self._find_table_body(ddl, table)
        if not col_body:
            return None
        for line in self._split_top_level_commas(col_body):
            pk_tbl = re.match(
                r'^(?:CONSTRAINT\s+"?\w+"?\s+)?PRIMARY\s+KEY\s*\(\s*"?(\w+)"?',
                line,
                re.IGNORECASE,
            )
            if pk_tbl:
                return pk_tbl.group(1)
            if re.search(r'\bPRIMARY\s+KEY\b', line, re.IGNORECASE):
                col_m = re.match(r'^"?(\w+)"?\s+', line)
                if col_m and col_m.group(1).upper() not in {"PRIMARY", "CONSTRAINT"}:
                    return col_m.group(1)
        return None

    @staticmethod
    def _ensure_quoted(sql_str: str, name: str) -> str:
        """Double-quote mixed-case identifiers outside single-quoted string literals."""
        if not name or not re.search(r'[A-Z]', name):
            return sql_str
        pattern = rf'(?<!")\b{re.escape(name)}\b(?!")'
        parts = re.split(r"('[^']*(?:''[^']*)*')", sql_str)
        for idx in range(0, len(parts), 2):
            parts[idx] = re.sub(pattern, f'"{name}"', parts[idx])
        return "".join(parts)

    @staticmethod
    def _q_ident(ident: str, dialect: str = "postgresql") -> str:
        if not ident:
            return ""
        ident = str(ident).strip()
        if dialect in ("mysql", "mariadb"):
            if ident.startswith("`") and ident.endswith("`"):
                return ident
            return f"`{ident.strip('\"')}`"
        if ident.startswith('"') and ident.endswith('"'):
            return ident
        return f'"{ident}"'

    def _sanitize_placeholder_sql(
        self,
        sql: str,
        table: str,
        column: str,
        schema_prefix: str,
        schema_ddl: str | None = None,
        dialect: str = "postgresql",
    ) -> str:
        """Replace non-executable rule placeholders (<default>, <valid_id>, etc.) with valid SQL."""
        if not sql or "<" not in sql:
            return sql
        q_table = f"{schema_prefix}{self._q_ident(table, dialect)}" if table else ""
        q_col = self._q_ident(column, dialect) if column else ""

        if "<default>" in sql:
            col_type = self.get_column_type(schema_ddl, table, column).lower()
            if any(t in col_type for t in ("timestamp", "date", "time")):
                repl = "CURRENT_TIMESTAMP"
            elif "bool" in col_type:
                repl = "FALSE"
            elif any(t in col_type for t in ("int", "numeric", "decimal", "real", "double", "float", "serial")):
                repl = "0"
            else:
                repl = "'Unknown'"
            sql = sql.replace("<default>", repl)

        if "<valid_id>" in sql and column:
            col_low = column.lower()
            parent_base = col_low[:-3] if col_low.endswith("_id") else (col_low[:-2] if col_low.endswith("id") else col_low)
            if parent_base.endswith("y") and len(parent_base) > 1:
                parent_tbl = parent_base[:-1] + "ies"
            elif parent_base.endswith("s"):
                parent_tbl = parent_base
            else:
                parent_tbl = parent_base + "s"
            ref_pk = self.get_table_pk(schema_ddl, parent_tbl) or "id"
            q_ref_tbl = f"{schema_prefix}{self._q_ident(parent_tbl, dialect)}"
            q_ref_pk = self._q_ident(ref_pk, dialect)
            sql = sql.replace("<valid_id>", f"(SELECT {q_ref_pk} FROM {q_ref_tbl} LIMIT 1)")

        if "<unique>" in sql and table and column:
            if dialect in ("mysql", "mariadb"):
                sql = sql.replace("<unique>", f"CONCAT(COALESCE({q_col}, 'item'), '_dup_', UUID())")
            else:
                sql = sql.replace("<unique>", f"COALESCE({q_col}, 'item') || '_dup_' || ctid::text")

        if "<row_id>" in sql:
            sql = re.sub(r'\s+WHERE\s+"?id"?\s*=\s*<row_id>', f" WHERE ({q_col} IS NULL OR {q_col} = '')", sql, flags=re.IGNORECASE)
            sql = sql.replace("<row_id>", "1")

        # Prefix bare table name in data_rules fixes if missing schema prefix
        if q_table and re.match(rf'^\s*UPDATE\s+{re.escape(table)}\b', sql, re.IGNORECASE):
            sql = re.sub(rf'^(\s*UPDATE\s+){re.escape(table)}\b', rf'\1{q_table}', sql, count=1, flags=re.IGNORECASE)

        return sql

    def _deterministic_rollback(
        self,
        sql: str,
        table: str,
        column: str,
        issue_type: str,
        schema_prefix: str,
        schema_ddl: str | None = None,
        dialect: str = "postgresql",
    ) -> str:
        """Generate concrete rollback SQL when LLM was chunk-skipped or omitted rollback."""
        q_table = f"{schema_prefix}{self._q_ident(table, dialect)}" if table else ""
        q_col = self._q_ident(column, dialect) if column else ""

        if issue_type == "missing_index":
            idx_m = re.search(
                r'CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:(?:"?\w+"?|`?\w+`?)\.)?["`]?(\w+)["`]?',
                sql,
                re.IGNORECASE,
            )
            if idx_m:
                idx_name = self._q_ident(idx_m.group(1), dialect)
                if dialect in ("mysql", "mariadb") and q_table:
                    return f"DROP INDEX {idx_name} ON {q_table};"
                return f"DROP INDEX IF EXISTS {schema_prefix}{idx_name};"

        if issue_type in ("missing_foreign_key", "missing_unique", "missing_check", "missing_primary_key"):
            c_m = re.search(r'ADD\s+CONSTRAINT\s+["`]?(\w+)["`]?', sql, re.IGNORECASE)
            if c_m and q_table:
                cname = self._q_ident(c_m.group(1), dialect)
                if dialect in ("mysql", "mariadb") and issue_type == "missing_foreign_key":
                    return f"ALTER TABLE {q_table} DROP FOREIGN KEY {cname};"
                return f"ALTER TABLE {q_table} DROP CONSTRAINT IF EXISTS {cname};"
            if issue_type == "missing_primary_key" and re.search(r'ADD\s+COLUMN\s+["`]?id["`]?', sql, re.IGNORECASE) and q_table:
                return f"ALTER TABLE {q_table} DROP COLUMN IF EXISTS {self._q_ident('id', dialect)};"

        if issue_type == "missing_not_null" and q_table and q_col:
            return f"ALTER TABLE {q_table} ALTER COLUMN {q_col} DROP NOT NULL;"

        if issue_type == "missing_default" and q_table and q_col:
            return f"ALTER TABLE {q_table} ALTER COLUMN {q_col} DROP DEFAULT;"

        if issue_type == "naming_violation" and q_table:
            ren_m = re.search(
                r'RENAME\s+COLUMN\s+["`]?(\w+)["`]?\s+TO\s+["`]?(\w+)["`]?',
                sql,
                re.IGNORECASE,
            )
            if ren_m:
                old_c = self._q_ident(ren_m.group(1), dialect)
                new_c = self._q_ident(ren_m.group(2), dialect)
                return f"ALTER TABLE {q_table} RENAME COLUMN {new_c} TO {old_c};"

        if issue_type == "data_type_mismatch" and q_table and q_col:
            orig_type = self.get_column_type(schema_ddl, table, column)
            if orig_type != "unknown":
                return f"ALTER TABLE {q_table} ALTER COLUMN {q_col} TYPE {orig_type.upper()};"

        return "-- Manual rollback required (data modification)"

    @staticmethod
    def _fallback_action(idx: int, iss: dict) -> dict:
        return {
            "action_id": f"action_{idx:03d}",
            "resolves": iss.get("id"),
            "sql": iss.get("suggested_fix", "-- No SQL"),
            "why_this_matters": iss.get("reason", "Resolves database schema issue."),
            "risk": "low" if iss.get("severity") != "high" else "medium",
            "rollback": "",
        }

    def plan(
        self,
        issue_report: dict,
        schema_ddl: str = None,
        max_retries: int = 3,
        schema_name: str = None,
        dialect: str = "postgresql",
        provider_override: str = None,
        model_override: str = None,
    ) -> dict:
        """
        Convert IssueReport → ActionPlan.
        Processes issues in chunks when > batch_size so LLM generates real SQL
        and rollbacks without hitting upstream truncation, falling back safely
        per chunk if an LLM call fails.
        """
        issues = issue_report.get("issues", [])
        if not issues:
            return {"actions": []}

        # Extract all issue IDs for coverage validation
        all_issue_ids = {issue.get("id", "") for issue in issues if issue.get("id", "")}
        issue_lookup = {iss.get("id"): iss for iss in issues}

        batch_size = max(1, int(os.getenv("PLANNER_BATCH_SIZE", "8")))
        use_llm = os.getenv("PLANNER_USE_LLM", "true").lower() != "false"
        chunks = [issues[i:i + batch_size] for i in range(0, len(issues), batch_size)]

        combined_actions: list[dict] = []
        action_seq = 1

        for chunk_idx, chunk in enumerate(chunks, start=1):
            chunk_parsed = None
            if use_llm:
                compact_issues = [
                    {
                        "id": iss.get("id"),
                        "type": iss.get("type"),
                        "table": iss.get("table"),
                        "column": iss.get("column"),
                        "severity": iss.get("severity"),
                        "suggested_fix": iss.get("suggested_fix"),
                    }
                    for iss in chunk
                ]
                issues_json = json.dumps({"issues": compact_issues}, indent=2, ensure_ascii=False)
                for attempt in range(max_retries):
                    try:
                        logger.info(
                            f"Planner chunk {chunk_idx}/{len(chunks)} attempt {attempt + 1}/{max_retries} "
                            f"({len(chunk)} issues)"
                        )
                        raw = call_llm(
                            system_prompt=PLANNER_SYSTEM_PROMPT,
                            user_content=f"Issues to fix:\n\n{issues_json}",
                            max_tokens=4096,
                            provider_override=provider_override,
                            model_override=model_override,
                        )
                        parsed = safe_parse_json(raw)
                        if parsed and validate_action_plan(parsed):
                            chunk_parsed = parsed
                            break
                        logger.warning(
                            f"Planner chunk {chunk_idx} attempt {attempt + 1}: validation failed"
                        )
                    except Exception as e:
                        logger.error(
                            f"Planner chunk {chunk_idx} attempt {attempt + 1} error: "
                            f"{type(e).__name__}: {e}"
                        )
                    if attempt < max_retries - 1:
                        time.sleep(min(2 ** attempt, 10))

            if chunk_parsed is None:
                logger.info(
                    f"Planner chunk {chunk_idx}/{len(chunks)}: using deterministic fallback "
                    f"for {len(chunk)} issue(s)"
                )
                for iss in chunk:
                    combined_actions.append(self._fallback_action(action_seq, iss))
                    action_seq += 1
            else:
                for action in chunk_parsed["actions"]:
                    combined_actions.append(action)
                    action_seq += 1

        result = {"actions": combined_actions}

        for i, action in enumerate(result["actions"]):
            if "action_id" not in action:
                action["action_id"] = f"action_{i+1:03d}"
            if "why_this_matters" not in action or not action["why_this_matters"]:
                action["why_this_matters"] = "Improves database integrity and performance."
            if "risk" not in action or not action["risk"]:
                action["risk"] = "low"
            if "rollback" not in action:
                action["rollback"] = ""

        # ── COVERAGE VALIDATION ──
        covered_ids = {a.get("resolves", "") for a in result["actions"]}
        missing_ids = all_issue_ids - covered_ids
        if missing_ids:
            logger.info(
                f"Generating fallback actions for {len(missing_ids)} uncovered issues: {missing_ids}"
            )
            next_idx = len(result["actions"]) + 1
            for mid in missing_ids:
                issue_data = issue_lookup.get(mid, {})
                fb = self._fallback_action(next_idx, issue_data)
                result["actions"].append(fb)
                next_idx += 1

        # ── DETERMINISTIC EXECUTION ORDER ──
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

        for i, action in enumerate(result["actions"]):
            action["action_id"] = f"action_{i+1:03d}"

        # ── SQL SAFETY ENFORCEMENT ──
        dialect_low = (dialect or "postgresql").lower()
        active_schema = (schema_name or os.getenv("DATABASE_SCHEMA", "public") or "public").strip()
        if dialect_low == "sqlite":
            schema_prefix = ""
        elif dialect_low in ("mysql", "mariadb"):
            schema_prefix = f"`{active_schema}`." if (active_schema and active_schema != "public") else ""
        else:
            schema_prefix = f'"{active_schema}".' if (active_schema and active_schema != "public") else 'public.'

        for action in result["actions"]:
            sql = action.get("sql", "") or ""

            if dialect_low == "sqlite":
                sql = re.sub(r'\bpublic\.', '', sql, flags=re.IGNORECASE)
            elif dialect_low in ("mysql", "mariadb"):
                sql = re.sub(r'\bpublic\.', schema_prefix, sql, flags=re.IGNORECASE)
            elif active_schema and active_schema != "public":
                sql = sql.replace("public.", f'"{active_schema}".')

            resolved_id = action.get("resolves", "")
            issue_data = issue_lookup.get(resolved_id, {})
            table = issue_data.get("table", "") or ""
            column = issue_data.get("column", "") or ""
            issue_type = issue_data.get("type", "") or ""

            sql = self._sanitize_placeholder_sql(sql, table, column, schema_prefix, schema_ddl, dialect_low)
            sql_upper = sql.upper()

            q_table = f'{schema_prefix}{self._q_ident(table, dialect_low)}'
            q_col = self._q_ident(column, dialect_low)

            def _mentions(text: str, name: str) -> bool:
                if not name:
                    return False
                return re.search(
                    rf'(?<![\w])["`]?{re.escape(name)}["`]?(?![\w])',
                    text, re.IGNORECASE
                ) is not None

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
                if column and table and sql_touches_target and "!~" not in sql and "NOT REGEXP" not in sql_upper:
                    if dialect_low in ("mysql", "mariadb"):
                        cleanup_num = (
                            f"UPDATE {q_table} SET {q_col} = '0' "
                            f"WHERE {q_col} IS NULL OR {q_col} NOT REGEXP '^-?[0-9]+(\\\\.[0-9]+)?$'; "
                        )
                    elif dialect_low == "sqlite":
                        cleanup_num = ""
                    else:
                        cleanup_num = (
                            f"UPDATE {q_table} SET {q_col} = '0' "
                            f"WHERE {q_col} IS NULL OR {q_col} !~ '^-?[0-9]+(\\.[0-9]+)?$'; "
                        )
                    if cleanup_num:
                        sql = cleanup_num + sql
                        sql_upper = sql.upper()
                        logger.info(f"Safety: Prepended numeric string cleanup to {action['action_id']} for {table}.{column}")

            # 0b. MISSING FOREIGN KEY without orphaned cleanup → prepend orphan cleanup
            if issue_type == "missing_foreign_key" and "ADD CONSTRAINT" in sql_upper and "FOREIGN KEY" in sql_upper:
                if column and table and sql_touches_target \
                        and not re.search(r'\bNOT\s+IN\b', sql_upper) \
                        and not re.search(r'\bDELETE\s+FROM\b', sql_upper):
                    ref_m = re.search(
                        r'REFERENCES\s+(?:(?:"?\w+"?|`?\w+`?)\.)?["`]?(\w+)["`]?\s*\(\s*["`]?(\w+)["`]?\s*\)',
                        sql, re.IGNORECASE
                    )
                    if ref_m:
                        ref_tbl = ref_m.group(1)
                        ref_col = ref_m.group(2) or self.get_table_pk(schema_ddl, ref_tbl) or "id"
                        q_ref_tbl = f'{schema_prefix}{self._q_ident(ref_tbl, dialect_low)}'
                        q_ref_col = self._q_ident(ref_col, dialect_low)
                        orphan_cleanup = (
                            f"UPDATE {q_table} SET {q_col} = (SELECT {q_ref_col} FROM {q_ref_tbl} LIMIT 1) "
                            f"WHERE {q_col} IS NOT NULL AND {q_col} NOT IN (SELECT {q_ref_col} FROM {q_ref_tbl}); "
                        )
                        sql = orphan_cleanup + sql
                        sql_upper = sql.upper()
                        logger.info(f"Safety: Prepended orphaned FK cleanup to {action['action_id']} for {table}.{column}")

            # 0c. Idempotent index creation (PostgreSQL / SQLite support IF NOT EXISTS).
            if dialect_low not in ("mysql", "mariadb") \
                    and re.match(r'^\s*CREATE\s+(?:UNIQUE\s+)?INDEX\b', sql, re.IGNORECASE) \
                    and 'IF NOT EXISTS' not in sql.upper():
                sql = re.sub(
                    r'(\bCREATE\s+(?:UNIQUE\s+)?INDEX)\s+',
                    r'\1 IF NOT EXISTS ',
                    sql, count=1, flags=re.IGNORECASE
                )
                sql_upper = sql.upper()
                logger.info(f"Safety: Made index creation idempotent on {action['action_id']}")

            # 1. SET NOT NULL without cleanup → prepend UPDATE/DELETE
            if "SET NOT NULL" in sql_upper and "IS NULL" not in sql_upper:
                if column and table and sql_touches_target:
                    col_type = self.get_column_type(schema_ddl, table, column).lower()
                    is_int = "int" in col_type
                    is_numeric = is_int or any(
                        t in col_type for t in ("numeric", "decimal", "real", "double", "serial")
                    )
                    is_temporal = any(
                        t in col_type for t in ("timestamp", "date", "time")
                    )
                    is_boolean = "bool" in col_type
                    pk_col = self.get_table_pk(schema_ddl, table)

                    col_low = column.lower()
                    is_fk_column = col_low == "id" or col_low.endswith("_id")
                    if is_fk_column:
                        cleanup = f"DELETE FROM {q_table} WHERE {q_col} IS NULL; "
                    elif any(kw in col_low for kw in ["name", "title", "label"]):
                        cleanup = f"UPDATE {q_table} SET {q_col} = 'Unknown' WHERE {q_col} IS NULL; "
                    elif "email" in col_low:
                        if dialect_low in ("mysql", "mariadb"):
                            id_expr = self._q_ident(pk_col, dialect_low) if pk_col else "UUID()"
                            cleanup = f"UPDATE {q_table} SET {q_col} = CONCAT('unknown_', {id_expr}, '@example.com') WHERE {q_col} IS NULL; "
                        elif dialect_low == "sqlite":
                            id_expr = self._q_ident(pk_col, dialect_low) if pk_col else "rowid"
                            cleanup = f"UPDATE {q_table} SET {q_col} = 'unknown_' || CAST({id_expr} AS TEXT) || '@example.com' WHERE {q_col} IS NULL; "
                        else:
                            id_expr = f"CAST({self._q_ident(pk_col, dialect_low)} AS TEXT)" if pk_col else "ctid::text"
                            cleanup = f"UPDATE {q_table} SET {q_col} = 'unknown_' || {id_expr} || '@example.com' WHERE {q_col} IS NULL; "
                    elif "status" in col_low:
                        if is_int:
                            cleanup = f"UPDATE {q_table} SET {q_col} = 0 WHERE {q_col} IS NULL; "
                        else:
                            cleanup = f"UPDATE {q_table} SET {q_col} = 'unknown' WHERE {q_col} IS NULL; "
                    elif any(kw in col_low for kw in ["method", "payment_method"]):
                        cleanup = f"UPDATE {q_table} SET {q_col} = 'unknown' WHERE {q_col} IS NULL; "
                    elif any(kw in col_low for kw in ["quantity", "amount", "price", "balance", "stock"]):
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
            if "ADD CONSTRAINT" in sql_upper and "CHECK" in sql_upper and "WHERE" not in sql_upper:
                check_target = re.search(
                    r'ALTER\s+TABLE\s+(?:(?:["`]?\w+["`]?)\.)?["`]?(\w+)["`]?[^;]*?'
                    r'CHECK\s*\(\s*["`]?(\w+)["`]?\s*>=\s*0\s*\)',
                    sql, re.IGNORECASE
                )
                if check_target:
                    chk_table, chk_col = check_target.group(1), check_target.group(2)
                    q_chk_table = f'{schema_prefix}{self._q_ident(chk_table, dialect_low)}'
                    q_chk_col = self._q_ident(chk_col, dialect_low)
                    cleanup = (
                        f"UPDATE {q_chk_table} SET {q_chk_col} = 0 "
                        f"WHERE {q_chk_col} < 0 OR {q_chk_col} IS NULL; "
                    )
                    sql = cleanup + sql
                    sql_upper = sql.upper()
                    logger.info(
                        f"Safety: Prepended non-negative cleanup to {action['action_id']} for {chk_table}.{chk_col}"
                    )

            # 1c. NULLIF(...)::numeric turns unparseable values into NULL. On a
            # NOT NULL column that fails, so wrap it with COALESCE(..., 0).
            if "NULLIF" in sql_upper and "::NUMERIC" in sql_upper \
                    and "COALESCE" not in sql_upper and sql_touches_target:
                if column and table:
                    not_null_decl = re.search(
                        rf'(?i)(?<![\w])"?{re.escape(column)}"?\s+[^,\n]*\bNOT\s+NULL\b',
                        schema_ddl or ""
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
                            logger.info(
                                f"Safety: Wrapped NULLIF with COALESCE on {action['action_id']} for {table}.{column}"
                            )

            # 2. ADD UNIQUE without dedup → prepend dedup (supports non-id PKs & UUIDs)
            if "UNIQUE" in sql_upper and "ADD" in sql_upper and "|| id ||" not in sql \
                    and "_dup_" not in sql and "ROW_NUMBER" not in sql_upper:
                if column and table and sql_touches_target and "IS NULL" not in sql_upper:
                    if dialect_low == "postgresql":
                        dedup = (
                            f"WITH _dups AS ("
                            f"SELECT ctid, ROW_NUMBER() OVER (PARTITION BY {q_col} ORDER BY ctid) AS _rn "
                            f"FROM {q_table} WHERE {q_col} IS NOT NULL"
                            f") UPDATE {q_table} AS _t SET {q_col} = _t.{q_col} || '_dup_' || _dups._rn "
                            f"FROM _dups WHERE _t.ctid = _dups.ctid AND _dups._rn > 1; "
                        )
                    else:
                        pk_col = self.get_table_pk(schema_ddl, table) or "id"
                        q_pk = self._q_ident(pk_col, dialect_low)
                        if dialect_low in ("mysql", "mariadb"):
                            dedup = (
                                f"UPDATE {q_table} SET {q_col} = CONCAT({q_col}, '_dup_', {q_pk}) "
                                f"WHERE {q_pk} NOT IN (SELECT _min_pk FROM (SELECT MIN({q_pk}) AS _min_pk FROM {q_table} GROUP BY {q_col}) AS _keep); "
                            )
                        else:
                            dedup = (
                                f"UPDATE {q_table} SET {q_col} = {q_col} || '_dup_' || {q_pk} "
                                f"WHERE {q_pk} NOT IN (SELECT MIN({q_pk}) FROM {q_table} GROUP BY {q_col}); "
                            )
                    sql = dedup + sql
                    sql_upper = sql.upper()
                    logger.info(f"Safety: Prepended dedup to {action['action_id']} for {table}.{column}")

            # 3. Orphaned FK fix: replace SET NULL with SET to valid existing PK
            col_low = column.lower()
            is_fk_col_3 = col_low.endswith("_id") or (col_low.endswith("id") and col_low != "id")
            if issue_type == "dirty_data" and column and is_fk_col_3:
                null_fix_pattern = re.compile(
                    rf'SET\s+["`]?{re.escape(column)}["`]?\s*=\s*NULL\b',
                    re.IGNORECASE
                )
                if null_fix_pattern.search(sql):
                    parent_guess = col_low[:-3] if col_low.endswith("_id") else col_low[:-2]
                    if parent_guess.endswith("y") and len(parent_guess) > 1:
                        parent_table = parent_guess[:-1] + "ies"
                    elif parent_guess.endswith("s"):
                        parent_table = parent_guess
                    else:
                        parent_table = parent_guess + "s"
                    ref_pk = self.get_table_pk(schema_ddl, parent_table) or "id"
                    q_ref_pk = self._q_ident(ref_pk, dialect_low)
                    new_sql = null_fix_pattern.sub(
                        f"SET {q_col} = (SELECT {q_ref_pk} FROM {schema_prefix}{self._q_ident(parent_table, dialect_low)} LIMIT 1)",
                        sql
                    )
                    sql = new_sql
                    sql_upper = sql.upper()
                    logger.info(f"Safety: Replaced SET {column}=NULL with valid default ID for {action['action_id']}")

            # 4. ADD CHECK constraint without dirty data cleanup → prepend cleanup
            if issue_type == "missing_check" and "ADD CONSTRAINT" in sql_upper and "CHECK" in sql_upper:
                if column and table and sql_touches_target:
                    numeric_check = re.search(
                        rf'CHECK\s*\(\s*["`]?{re.escape(column)}["`]?\s*(>|>=)\s*0\s*\)',
                        sql, re.IGNORECASE
                    )
                    if numeric_check and "UPDATE" not in sql_upper and "DELETE" not in sql_upper:
                        op = numeric_check.group(1)
                        col_type = self.get_column_type(schema_ddl, table, column).lower()
                        is_varchar = any(kw in col_type for kw in ["varchar", "varying", "char", "text"])

                        if is_varchar and dialect_low == "postgresql":
                            if op == ">":
                                cleanup = f"UPDATE {q_table} SET {q_col} = '1' WHERE {q_col} IS NULL OR {q_col} !~ '^-?[0-9]+(\\.[0-9]+)?$' OR ({q_col}::numeric) <= 0; "
                            else:
                                cleanup = f"UPDATE {q_table} SET {q_col} = '0' WHERE {q_col} IS NULL OR {q_col} !~ '^-?[0-9]+(\\.[0-9]+)?$' OR ({q_col}::numeric) < 0; "
                        elif is_varchar and dialect_low in ("mysql", "mariadb"):
                            if op == ">":
                                cleanup = f"UPDATE {q_table} SET {q_col} = '1' WHERE {q_col} IS NULL OR {q_col} NOT REGEXP '^-?[0-9]+(\\\\.[0-9]+)?$' OR CAST({q_col} AS DECIMAL(15,2)) <= 0; "
                            else:
                                cleanup = f"UPDATE {q_table} SET {q_col} = '0' WHERE {q_col} IS NULL OR {q_col} NOT REGEXP '^-?[0-9]+(\\\\.[0-9]+)?$' OR CAST({q_col} AS DECIMAL(15,2)) < 0; "
                        else:
                            if op == ">":
                                cleanup = f"UPDATE {q_table} SET {q_col} = 1 WHERE {q_col} <= 0 OR {q_col} IS NULL; "
                            else:
                                cleanup = f"UPDATE {q_table} SET {q_col} = 0 WHERE {q_col} < 0 OR {q_col} IS NULL; "
                        sql = cleanup + sql
                        sql_upper = sql.upper()
                        logger.info(f"Safety: Prepended numeric cleanup to {action['action_id']} for {table}.{column}")

                    enum_check = re.search(
                        rf'CHECK\s*\(\s*["`]?{re.escape(column)}["`]?\s+IN\s*\(',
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

            # Ensure any unquoted mixed-case identifiers in the SQL are safely double-quoted (outside string literals)
            if dialect_low not in ("mysql", "mariadb"):
                cur_sql = action.get("sql", "")
                if table:
                    cur_sql = self._ensure_quoted(cur_sql, table)
                if column:
                    cur_sql = self._ensure_quoted(cur_sql, column)
                action["sql"] = cur_sql

            # Ensure every action has concrete rollback SQL (never leave placeholder)
            cur_rb = (action.get("rollback") or "").strip()
            if not cur_rb or cur_rb in ("-- Review before rollback", "-- No rollback specified"):
                action["rollback"] = self._deterministic_rollback(
                    action.get("sql", ""),
                    table,
                    column,
                    issue_type,
                    schema_prefix,
                    schema_ddl,
                    dialect_low,
                )

        logger.info(f"Planner succeeded: {len(result['actions'])} actions generated (coverage: {len(all_issue_ids)}/{len(all_issue_ids)})")
        return result
