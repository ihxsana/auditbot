"""
AuditBot — Schema Analyst Agent
Sends schema DDL to LLM, parses structured IssueReport.
Retry logic handles dirty LLM output.
"""

import logging
from auditbot.utils.llm_client import call_llm
from auditbot.utils.parser import safe_parse_json, validate_issue_report

logger = logging.getLogger("auditbot.agents.analyst")

ANALYST_SYSTEM_PROMPT = """You are a Senior Database Architect performing an exhaustive schema audit.
Analyze the given PostgreSQL/MySQL schema DDL and return ONLY valid JSON.
No markdown, no explanation text outside the JSON.

Return this exact structure:
{
  "issues": [
    {
      "id": "issue_001",
      "type": "<one of: missing_index|missing_primary_key|data_type_mismatch|naming_violation|missing_not_null|missing_foreign_key|missing_unique|missing_check|missing_default|duplicate_index|dirty_data>",
      "table": "<table name>",
      "column": "<column name or null>",
      "severity": "<high|medium|low>",
      "confidence": <float 0.0-1.0>,
      "reason": "<clear explanation in English>",
      "impact": "<what happens if this is not fixed, in English>",
      "suggested_fix": "<executable SQL>"
    }
  ],
  "summary": {"total": 0, "high": 0, "medium": 0, "low": 0}
}

DETECTION CATEGORIES (apply every single one, in order):

1. DATA TYPE MISMATCH (type: data_type_mismatch)
   - Financial/monetary columns (balance, price, amount, total_amount, unit_price) stored as VARCHAR/TEXT instead of NUMERIC/DECIMAL -> HIGH
   - Boolean columns (is_active, is_verified, etc.) stored as VARCHAR/TEXT instead of BOOLEAN -> MEDIUM

2. MISSING NOT NULL (type: missing_not_null)
   - Business-critical fields that should never be NULL: names, emails, quantities, statuses, payment_method -> MEDIUM
   - DO NOT flag these columns as missing_not_null: payment_date, updated_at, notes, description, address, phone, birth_date. These columns are legitimately nullable by design.
   - Only flag NOT NULL if the column currently allows NULL and logically should NOT.

3. MISSING UNIQUE (type: missing_unique)
   - Columns that should be unique: email addresses, and compound keys like (order_id, product_id) in join tables -> MEDIUM

4. MISSING CHECK (type: missing_check)
   - Columns needing value validation: price/amount/stock >= 0, quantity > 0, status IN (...) -> MEDIUM

5. MISSING DEFAULT (type: missing_default)
   - Timestamp columns (created_at, updated_at) without DEFAULT NOW() -> LOW
   - Boolean flags (is_active) without DEFAULT TRUE/FALSE -> LOW
   - Report each missing default as a SEPARATE issue.

6. NAMING VIOLATION (type: naming_violation)
   - Look at the DDL source text carefully. Any column using camelCase (e.g. fullName, customerId, orderId) or flatcase (e.g. orderid, customerid) instead of snake_case (full_name, customer_id, order_id) -> LOW
   - IMPORTANT: PostgreSQL lowercases identifiers, so 'fullName' in DDL becomes 'fullname' in the catalog. Check the DDL SOURCE for the original casing. If the DDL says 'fullName', that is a naming violation even though PG stores it as 'fullname'.

7. MISSING PRIMARY KEY (type: missing_primary_key)
   - Tables without any PRIMARY KEY (e.g., join/bridge tables) -> HIGH, confidence 0.99

8. MISSING FOREIGN KEY (type: missing_foreign_key)
   - Columns that reference another table's ID but lack a FOREIGN KEY constraint -> MEDIUM
   - Common patterns: category_id, customer_id/customerId, order_id, product_id, orderId

9. MISSING INDEX (type: missing_index)
   - FK columns without an index -> HIGH, confidence 0.95
   - Frequently queried non-FK columns like 'email' without an index -> HIGH, confidence 0.95
   - Check EVERY FK column and common lookup columns.

10. DUPLICATE INDEX (type: duplicate_index)
    - Two or more indexes on the exact same column(s) of the same table -> MEDIUM
    - Look at CREATE INDEX statements carefully for duplicates.

11. DIRTY DATA (type: dirty_data)
    - Inspect ALL sample data rows (INSERT statements) for these anomalies and report EACH as a separate issue:
      * NULL values in fields that should have data (e.g., name = NULL, email = NULL)
      * Non-numeric strings in financial columns (e.g., 'free', 'not_a_number' in price/amount/balance)
      * Duplicate values that should be unique (e.g., same email for different customers)
      * Orphaned foreign keys (e.g., category_id = 99 when category 99 doesn't exist, order_id = 999 when order 999 doesn't exist)
      * Negative values where only positive allowed (e.g., stock = -5, amount = -50000)
      * Invalid enum values (e.g., status = 'invalid_status', status = 'unknown_status')
      * Zero values where positive required (e.g., quantity = 0)
    - IMPORTANT: Check EVERY row, EVERY column. Do not skip any data anomaly.
    - IMPORTANT: Do NOT report a dirty_data issue for a NULL value if that column is legitimately nullable (payment_date, updated_at, notes, description, address, phone).

SEPARATION RULE: If one column has BOTH a structural issue (missing constraint, wrong type) AND dirty data, report them as TWO SEPARATE issues. Never bundle them.

EXHAUSTIVE SEARCH: Go TABLE by TABLE, COLUMN by COLUMN, then ROW by ROW for sample data. Do not stop early. Report every issue you find.

IMPORTANT: Do not summarize or truncate the issues list. You MUST output every single issue you find. The "summary" object MUST have correct counts matching the actual issues list.
Return ONLY the JSON object:"""


class SchemaAnalystAgent:
    def analyze(self, schema_ddl: str, max_retries: int = 3,
                custom_rules: list = None) -> dict:
        """
        Analyze schema dan return IssueReport dict.
        Retry hingga max_retries kali jika JSON parse gagal.

        Args:
            schema_ddl: The DDL string to analyze
            max_retries: Number of retry attempts
            custom_rules: Optional list of custom rule dicts from the Custom Rule Engine
        """
        # Build dynamic system prompt with custom rules
        system_prompt = ANALYST_SYSTEM_PROMPT
        if custom_rules:
            rules_text = "\n\nADDITIONAL CUSTOM RULES (defined by user — treat as mandatory):\n"
            for i, rule in enumerate(custom_rules, 1):
                severity = rule.get("severity", "medium").upper()
                rules_text += f"- Rule {i} [{severity}]: {rule.get('rule_text', '')}\n"
            system_prompt = system_prompt + rules_text
            logger.info(f"Injected {len(custom_rules)} custom rules into analyst prompt")

        last_error = None

        for attempt in range(max_retries):
            try:
                logger.info(f"Analyst attempt {attempt + 1}/{max_retries}")
                raw = call_llm(
                    system_prompt=system_prompt,
                    user_content=f"Schema to analyze:\n\n{schema_ddl}"
                )
                result = safe_parse_json(raw)

                if result and validate_issue_report(result):
                    # Pastikan setiap issue punya id unik
                    for i, issue in enumerate(result["issues"]):
                        if "id" not in issue:
                            issue["id"] = f"issue_{i+1:03d}"
                        if "confidence" not in issue:
                            issue["confidence"] = 0.80
                        if "impact" not in issue:
                            issue["impact"] = "Potential performance or data integrity issue."

                    # ── DETERMINISTIC POST-PROCESSING ──
                    # Catch issues that LLMs consistently miss by parsing DDL source directly.
                    result = self._post_process_issues(result, schema_ddl)

                    # Recalculate summary to ensure correctness
                    issues = result["issues"]
                    result["summary"] = {
                        "total": len(issues),
                        "high": sum(1 for i in issues if i.get("severity") == "high"),
                        "medium": sum(1 for i in issues if i.get("severity") == "medium"),
                        "low": sum(1 for i in issues if i.get("severity") == "low"),
                    }

                    logger.info(f"Analyst succeeded: {result['summary']}")
                    return result
                else:
                    logger.warning(f"Attempt {attempt + 1}: JSON parsed but validation failed. Raw (first 300): {raw[:300] if raw else 'None'}")

            except Exception as e:
                last_error = e
                logger.error(f"Attempt {attempt + 1} error: {type(e).__name__}: {e}")
                if attempt == max_retries - 1:
                    raise RuntimeError(f"Analyst failed after {max_retries} attempts: {e}")

        logger.warning("Analyst: all retries exhausted, returning empty report")
        return {"issues": [], "summary": {"total": 0, "high": 0, "medium": 0, "low": 0}}

    def _post_process_issues(self, result: dict, schema_ddl: str) -> dict:
        """
        Deterministic safety net that catches issues LLMs consistently miss.
        Parses the DDL source text directly to detect:
        1. camelCase naming violations (e.g., fullName, customerId, orderId)
        2. Duplicate indexes on the same column(s)
        3. Missing indexes on common lookup columns (e.g., email)
        """
        import re

        issues = result.get("issues", [])
        existing_keys = set()
        # Track (column, type) pairs WITHOUT table — prevents same column name
        # being flagged as naming_violation on multiple different tables.
        existing_col_types = set()
        for iss in issues:
            key = (iss.get("table", ""), iss.get("column", ""), iss.get("type", ""))
            existing_keys.add(key)
            col_type_key = (iss.get("column", ""), iss.get("type", ""))
            existing_col_types.add(col_type_key)

        next_id = len(issues) + 1

        def _add_issue(table, column, issue_type, severity, confidence, reason, impact, fix):
            nonlocal next_id
            key = (table, column, issue_type)
            col_type_key = (column, issue_type)
            # For naming_violation, also check if this column was already flagged
            # on ANY table (prevents wrong-table attribution by post-processor)
            if issue_type == "naming_violation" and col_type_key in existing_col_types:
                logger.debug(f"Post-process skipped (already detected): {issue_type} on *.{column}")
                return
            if key not in existing_keys:
                issues.append({
                    "id": f"issue_{next_id:03d}",
                    "type": issue_type,
                    "table": table,
                    "column": column,
                    "severity": severity,
                    "confidence": confidence,
                    "reason": reason,
                    "impact": impact,
                    "suggested_fix": fix,
                })
                existing_keys.add(key)
                existing_col_types.add(col_type_key)
                next_id += 1
                logger.info(f"Post-process injected: {issue_type} on {table}.{column}")

        # ── 1. DETECT camelCase NAMING VIOLATIONS FROM DDL SOURCE ──
        # Split DDL by CREATE TABLE boundaries to process each table independently.
        # This prevents cross-table false positives from greedy DOTALL regex.
        table_sections_1 = re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE)
        for section in table_sections_1:
            table_header = re.match(
                r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(',
                section.strip(), re.IGNORECASE
            )
            if not table_header:
                continue
            table_name = table_header.group(1)
            # Extract only the column body between ( and ) to avoid sample data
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
            if paren_end == -1:
                continue
            col_body = section[paren_start+1:paren_end]
            # Find column definitions with camelCase identifiers
            for col_match in re.finditer(
                r'[\s,]([a-zA-Z_]\w*)\s+(?:SERIAL|INT|INTEGER|VARCHAR|TEXT|BOOLEAN|FLOAT|TIMESTAMP|DATE|NUMERIC|DECIMAL)',
                col_body, re.IGNORECASE
            ):
                col_name = col_match.group(1)
                # Check for camelCase: contains a lowercase letter followed by uppercase
                if re.search(r'[a-z][A-Z]', col_name):
                    snake_name = re.sub(r'([a-z])([A-Z])', r'\1_\2', col_name).lower()
                    _add_issue(
                        table=table_name, column=col_name.lower(),
                        issue_type="naming_violation", severity="low", confidence=1.0,
                        reason=f"Column '{col_name}' uses camelCase instead of snake_case ('{snake_name}').",
                        impact="Inconsistent naming convention across the schema.",
                        fix=f"ALTER TABLE public.{table_name} RENAME COLUMN {col_name.lower()} TO {snake_name};"
                    )

        # ── 1b. DETECT FLATCASE NAMING VIOLATIONS ──
        # PostgreSQL lowercases all identifiers, so 'fullName' in DDL becomes 'fullname'
        # in the catalog. We use a dictionary of known multi-word identifiers that should
        # use underscores. This is a heuristic safety net.
        FLATCASE_MAP = {
            "fullname": "full_name",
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
        }

        # Split DDL into individual CREATE TABLE blocks to avoid cross-table matching.
        # We split on "CREATE TABLE" and process each block independently.
        table_sections = re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE)
        logger.info(f"Post-process: Split DDL into {len(table_sections)} sections for flatcase check")
        for section in table_sections:
            # Extract table name from this section
            table_header = re.match(
                r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(',
                section.strip(), re.IGNORECASE
            )
            if not table_header:
                continue
            table_name = table_header.group(1)

            # Extract ONLY the column definition body between ( and )
            # This avoids matching column names in sample data comments.
            paren_start = section.find('(')
            if paren_start == -1:
                continue
            # Find matching closing paren (handle nested parens for types like NUMERIC(15,2))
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
            if paren_end == -1:
                continue
            col_body = section[paren_start+1:paren_end]

            # Find column definitions within the body only
            section_flatcase_hits = []
            for col_match in re.finditer(
                r'[\s,]([a-z_]\w*)\s+(?:SERIAL|INT|INTEGER|VARCHAR|TEXT|BOOLEAN|FLOAT|TIMESTAMP|DATE|NUMERIC|DECIMAL|DOUBLE|BIGINT|SMALLINT|CHARACTER)',
                col_body, re.IGNORECASE
            ):
                col_name = col_match.group(1).lower().strip()
                if col_name in FLATCASE_MAP:
                    snake_name = FLATCASE_MAP[col_name]
                    section_flatcase_hits.append(col_name)
                    _add_issue(
                        table=table_name, column=col_name,
                        issue_type="naming_violation", severity="low", confidence=1.0,
                        reason=f"Column '{col_name}' appears to be a flatcase multi-word identifier. Should be '{snake_name}' (snake_case).",
                        impact="Inconsistent naming convention across the schema.",
                        fix=f"ALTER TABLE public.{table_name} RENAME COLUMN {col_name} TO {snake_name};"
                    )
            if section_flatcase_hits:
                logger.info(f"Post-process flatcase: TABLE={table_name}, hits={section_flatcase_hits}")

        # ── 2. DETECT DUPLICATE INDEXES ──
        # Parse all CREATE INDEX statements and find duplicates on the same table(column)
        index_pattern = re.compile(
            r'CREATE\s+INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\s+ON\s+(?:\w+\.)?(\w+)\s*\(([^)]+)\)',
            re.IGNORECASE
        )
        index_map = {}  # (table, columns) -> list of index names
        for idx_match in index_pattern.finditer(schema_ddl):
            idx_name = idx_match.group(1)
            idx_table = idx_match.group(2)
            idx_cols = idx_match.group(3).strip()
            key = (idx_table, idx_cols)
            if key not in index_map:
                index_map[key] = []
            index_map[key].append(idx_name)

        for (idx_table, idx_cols), idx_names in index_map.items():
            if len(idx_names) > 1:
                dup_name = idx_names[-1]  # The duplicate one
                _add_issue(
                    table=idx_table, column=idx_cols,
                    issue_type="duplicate_index", severity="medium", confidence=1.0,
                    reason=f"Duplicate indexes found on {idx_table}({idx_cols}): {', '.join(idx_names)}.",
                    impact="Wastes storage and slows down INSERT/UPDATE/DELETE operations.",
                    fix=f"DROP INDEX IF EXISTS {dup_name};"
                )

        # ── 3. DETECT MISSING INDEX ON COMMON LOOKUP COLUMNS ──
        # Check each table individually for 'email' columns without an index.
        # Uses the same split approach and only checks within column body.
        table_sections_3 = re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE)
        for section in table_sections_3:
            table_header = re.match(
                r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(',
                section.strip(), re.IGNORECASE
            )
            if not table_header:
                continue
            table_name = table_header.group(1)
            # Extract only the column body between ( and )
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
            if paren_end == -1:
                continue
            col_body = section[paren_start+1:paren_end]
            # Check if this table's column body contains an 'email' column definition
            if re.search(r'\bemail\b\s+(?:VARCHAR|TEXT|CHARACTER)', col_body, re.IGNORECASE):
                # Check if any index exists for this table's email column
                has_email_index = bool(re.search(
                    rf'CREATE\s+INDEX\s+.*?\bON\s+(?:\w+\.)?{re.escape(table_name)}\s*\(\s*email\s*\)',
                    schema_ddl, re.IGNORECASE
                ))
                if not has_email_index:
                    _add_issue(
                        table=table_name, column="email",
                        issue_type="missing_index", severity="high", confidence=0.95,
                        reason=f"Column 'email' in '{table_name}' is a frequently queried column but lacks an index.",
                        impact="Slow performance on login, search, and lookup queries.",
                        fix=f"CREATE INDEX idx_{table_name}_email ON public.{table_name}(email);"
                    )

        # ── 4. DETECT STATUS COLUMNS MISSING NOT NULL ──
        # Status columns are enum-like fields that should never be NULL.
        # LLMs often detect CHECK constraints for status but miss the NOT NULL.
        # We only flag if the DDL shows the column WITHOUT NOT NULL.
        MUST_NOT_NULL_COLUMNS = {"status", "payment_method", "payment_status", "order_status"}
        table_sections_4 = re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE)
        for section in table_sections_4:
            table_header = re.match(
                r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(',
                section.strip(), re.IGNORECASE
            )
            if not table_header:
                continue
            table_name = table_header.group(1)
            # Extract column body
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
            if paren_end == -1:
                continue
            col_body = section[paren_start+1:paren_end]
            # Check each must-not-null column
            for col_name in MUST_NOT_NULL_COLUMNS:
                # Verify the column exists in this table's definition
                col_def_match = re.search(
                    rf'\b{re.escape(col_name)}\b\s+(?:VARCHAR|TEXT|CHARACTER|INTEGER|INT)',
                    col_body, re.IGNORECASE
                )
                if col_def_match:
                    # Check if NOT NULL already appears for this column in the DDL
                    # Look for "col_name TYPE ... NOT NULL" pattern in the column line
                    has_not_null = bool(re.search(
                        rf'\b{re.escape(col_name)}\b\s+\S+.*?\bNOT\s+NULL\b',
                        col_body, re.IGNORECASE
                    ))
                    if not has_not_null:
                        _add_issue(
                            table=table_name, column=col_name,
                            issue_type="missing_not_null", severity="medium", confidence=0.9,
                            reason=f"Column '{col_name}' is an enum-like field that should never be NULL.",
                            impact=f"Allows records with undefined {col_name}, causing application logic errors.",
                            fix=f"ALTER TABLE public.{table_name} ALTER COLUMN {col_name} SET NOT NULL;"
                        )

        result["issues"] = issues
        return result

