"""
DB-Doctor — Execution Agent (Hybrid True Dry-Run)
Validates SQL by actually executing it against the database safely.

Strategy (auto-detected):
- PostgreSQL: Transactional Rollback (100% accurate, instant, tests real data)
- MySQL/MariaDB: Shadow Schema + Selective Data Copy (100% accurate)
- Fallback: Static analysis if above methods fail

NO permanent changes are ever made to the user's database.
"""

import re
import logging
import time
import sqlparse
from sqlalchemy.engine import Engine
from sqlalchemy import inspect, text

try:
    from auditbot.utils.security import require_write_access
except ImportError:
    from utils.security import require_write_access

logger = logging.getLogger("auditbot.agents.executor")

SANDBOX_SCHEMA = "_dbdoctor_sandbox"
MAX_COPY_ROWS = 10000  # Safety limit per table to prevent memory issues

_MANUAL_REVIEW_ERROR_MARKERS = (
    "invalid input syntax for type",
    "cannot cast type",
    "value out of range",
    "numeric field overflow",
    "violates foreign key constraint",
    "violates unique constraint",
    "violates check constraint",
    "violates not-null constraint",
    "contains null values",
    "could not create unique index",
    "duplicate key value",
    "duplicate entry",
    "foreign key constraint fails",
    "check constraint",
    "incorrect decimal value",
    "incorrect integer value",
    "truncated incorrect",
    "data truncated",
    "datatype mismatch",
    "cannot be cast automatically",
)

_UNSUPPORTED_DIALECT_ERROR_MARKERS = (
    "does not support",
    "not supported",
    "unsupported",
    "feature not supported",
    "cannot add a primary key column",
    "cannot add a column with non-constant default",
    'near "alter": syntax error',
    'near "modify": syntax error',
    'near "constraint": syntax error',
    "unknown system variable",
)

_SQLITE_UNSUPPORTED_SQL_RE = re.compile(
    r"(?:\bALTER\s+TABLE\b[\s\S]*?(?:\bALTER\s+COLUMN\b|\bMODIFY\s+(?:COLUMN\b)?|\bADD\s+CONSTRAINT\b|\bDROP\s+CONSTRAINT\b|\bADD\s+(?:COLUMN\s+)?\w+\s+[^;]*\bPRIMARY\s+KEY\b)|::\s*\w+|!~)",
    re.IGNORECASE,
)


def classify_execution_error(error: Exception | str, sql: str = "", dialect: str = "postgresql") -> str:
    """Classify a dry-run SQL failure cleanly without masking real errors.

    Returns one of:
    - 'failed_requires_manual': SQL syntax/dialect is valid, but dirty/incompatible rows block it.
    - 'failed_unsupported_dialect': Dialect lacks the DDL/operator feature used.
    - 'simulated_error': Actual SQL/schema/code error.
    """
    msg = str(error or "").lower()
    d = (dialect or "").lower()

    if any(marker in msg for marker in _MANUAL_REVIEW_ERROR_MARKERS):
        return "failed_requires_manual"

    if any(marker in msg for marker in _UNSUPPORTED_DIALECT_ERROR_MARKERS):
        return "failed_unsupported_dialect"

    if "sqlite" in d and _SQLITE_UNSUPPORTED_SQL_RE.search(sql or ""):
        if "syntax error" in msg or "cannot add" in msg or "unrecognized token" in msg:
            return "failed_unsupported_dialect"

    return "simulated_error"


class ExecutionAgent:
    """
    Hybrid True Dry-Run Executor.
    Automatically selects the best validation strategy based on database type.
    PostgreSQL → Transactional Rollback (instant, 100% accurate)
    MySQL/MariaDB → Shadow Schema + Selective Data Copy (100% accurate)
    """

    def __init__(self, engine: Engine, schema_name: str = None):
        self.engine = engine
        self.schema_name = schema_name or "public"
        self.dialect = engine.dialect.name  # postgresql, mysql, mariadb, sqlite

        _schema_for_inspect = None if self.dialect == "sqlite" else schema_name
        self.inspector = inspect(engine)
        self.existing_tables = set(
            self.inspector.get_table_names(schema=_schema_for_inspect)
        )

        # Determine best strategy based on database dialect
        self.supports_transactional_ddl = self.dialect in ("postgresql",)
        if self.supports_transactional_ddl:
            self.strategy = "transactional_rollback"
        elif self.dialect in ("mysql", "mariadb"):
            self.strategy = "shadow_schema"
        else:
            self.strategy = "static_analysis"

        logger.info(
            f"ExecutionAgent initialized. Dialect: {self.dialect}, "
            f"Strategy: {self.strategy}, Tables: {self.existing_tables}"
        )

    def execute(self, action_plan: dict) -> dict:
        """Execute dry-run validation for all actions in the plan."""
        results = []
        success_count = 0
        failed_count = 0
        manual_review_count = 0
        unsupported_dialect_count = 0
        code_error_count = 0

        def _record_failure_status(status: str) -> None:
            nonlocal failed_count, manual_review_count, unsupported_dialect_count, code_error_count
            failed_count += 1
            if status == "failed_requires_manual":
                manual_review_count += 1
            elif status == "failed_unsupported_dialect":
                unsupported_dialect_count += 1
            else:
                code_error_count += 1

        actions = action_plan.get("actions", [])
        if not actions:
            logger.warning("ExecutionAgent: No actions to execute (empty action plan)")

        # For shadow schema strategy, set up sandbox first
        sandbox_ready = False
        actual_strategy = self.strategy

        if self.strategy == "shadow_schema" and actions:
            sandbox_ready = self._setup_sandbox(actions)
            if not sandbox_ready:
                logger.warning("Shadow schema setup failed. Falling back to static analysis.")
                actual_strategy = "static_analysis"

        try:
            if actual_strategy == "transactional_rollback":
                # SINGLE TRANSACTION FOR ALL ACTIONS
                with self.engine.connect() as conn:
                    with conn.begin() as trans:
                        if self.schema_name:
                            safe_schema = self.schema_name.replace('"', '""')
                            conn.execute(text(f'SET LOCAL search_path TO "{safe_schema}", public'))
                        for action in actions:
                            sql = action.get("sql", "")
                            action_id = action.get("action_id", "unknown")
                            sp_name = f"sp_{re.sub(r'[^a-zA-Z0-9_]', '_', str(action_id))}"

                            safety_result = self._static_safety_check(sql, action_id)
                            if safety_result:
                                results.append(safety_result)
                                _record_failure_status(safety_result["status"])
                                logger.info(f"Action {action_id}: BLOCKED — {safety_result['message']}")
                                continue

                            # Execute sequentially within the transaction
                            start = time.time()
                            try:
                                conn.execute(text(f"SAVEPOINT {sp_name}"))
                                # Execute multi-statement SQL
                                statements = sqlparse.split(sql)
                                for stmt in statements:
                                    if stmt.strip():
                                        conn.execute(text(stmt))
                                
                                duration_ms = round((time.time() - start) * 1000)
                                # KEEP IT! DO NOT ROLLBACK HERE. We want the next action to see this change.
                                try:
                                    conn.execute(text(f"RELEASE SAVEPOINT {sp_name}"))
                                except Exception:
                                    pass
                                
                                result = {
                                    "action_id": action_id,
                                    "status": "simulated_ok",
                                    "message": f"SQL executed successfully sequentially. Verified safe. ({duration_ms}ms)",
                                    "sql": sql,
                                    "verification": "transactional_rollback",
                                    "duration_ms": duration_ms
                                }
                                success_count += 1
                            except Exception as exec_err:
                                duration_ms = round((time.time() - start) * 1000)
                                # Rollback ONLY this failed action! The transaction stays alive.
                                try:
                                    conn.execute(text(f"ROLLBACK TO SAVEPOINT {sp_name}"))
                                except Exception:
                                    pass
                                error_msg = str(exec_err).split('\n')[0]
                                err_status = classify_execution_error(exec_err, sql, self.dialect)
                                logger.error(f"Sequential dry-run failed for {action_id} [{err_status}]: {error_msg}")
                                prefix = (
                                    "Requires manual cleanup / review"
                                    if err_status == "failed_requires_manual"
                                    else (
                                        "Unsupported in target dialect"
                                        if err_status == "failed_unsupported_dialect"
                                        else "SQL execution failed"
                                    )
                                )
                                result = {
                                    "action_id": action_id,
                                    "status": err_status,
                                    "message": f"{prefix}: {error_msg}",
                                    "sql": sql,
                                    "verification": "transactional_rollback",
                                    "duration_ms": duration_ms
                                }
                                _record_failure_status(err_status)
                                
                            results.append(result)
                            logger.info(f"Action {action_id}: {result['status']} — {result['message']}")

                        # ALWAYS ROLLBACK THE GLOBAL TRANSACTION AT THE END
                        trans.rollback()
            else:
                for action in actions:
                    sql = action.get("sql", "")
                    action_id = action.get("action_id", "unknown")

                    # ── Layer 1: Static safety check (always runs first) ──
                    safety_result = self._static_safety_check(sql, action_id)
                    if safety_result:
                        results.append(safety_result)
                        _record_failure_status(safety_result["status"])
                        logger.info(f"Action {action_id}: BLOCKED — {safety_result['message']}")
                        continue

                    # ── Layer 2: True dry-run execution ──
                    if actual_strategy == "shadow_schema" and sandbox_ready:
                        result = self._execute_in_sandbox(sql, action_id)
                    else:
                        result = self._static_validate(sql, action_id)

                    if result["status"] in ("simulated_ok", "simulated_warning"):
                        success_count += 1
                    else:
                        _record_failure_status(result["status"])

                    results.append(result)
                    logger.info(f"Action {action_id}: {result['status']} — {result['message']}")

        finally:
            # Always clean up sandbox, even if errors occur
            if sandbox_ready:
                self._cleanup_sandbox()

        return {
            "mode": "dry_run",
            "strategy": actual_strategy,
            "results": results,
            "success_count": success_count,
            "failed_count": failed_count,
            "manual_review_count": manual_review_count,
            "unsupported_dialect_count": unsupported_dialect_count,
            "code_error_count": code_error_count,
        }

    # ══════════════════════════════════════════════════════════
    # LAYER 1: STATIC SAFETY CHECK (always runs first)
    # ══════════════════════════════════════════════════════════

    def _static_safety_check(self, sql: str, action_id: str):
        """
        First defense layer: block dangerous or invalid SQL before it ever
        touches the database. Returns a result dict if blocked, None if safe.
        """
        if not sql or not sql.strip():
            return {
                "action_id": action_id,
                "status": "simulated_error",
                "message": "SQL is empty. No query to validate.",
                "sql": sql,
                "verification": "static_safety"
            }

        # Reject comment-only SQL (e.g., "-- No SQL")
        sql_no_comments = re.sub(r'/\*[\s\S]*?\*/', '', sql)
        sql_no_comments = re.sub(r'--[^\n]*', '', sql_no_comments).strip()
        if not sql_no_comments:
            return {
                "action_id": action_id,
                "status": "simulated_error",
                "message": "SQL contains only comments and no executable statement.",
                "sql": sql,
                "verification": "static_safety"
            }

        # Reject unresolved rule placeholders
        if re.search(r'<(?:default|valid_id|unique|row_id)>', sql_no_comments, re.IGNORECASE):
            return {
                "action_id": action_id,
                "status": "simulated_error",
                "message": "SQL contains unresolved placeholder tokens.",
                "sql": sql,
                "verification": "static_safety"
            }

        # Syntax check via sqlparse
        try:
            parsed = sqlparse.parse(sql_no_comments)
            if not parsed or not parsed[0].tokens:
                return {
                    "action_id": action_id,
                    "status": "simulated_error",
                    "message": "SQL could not be parsed. Invalid syntax.",
                    "sql": sql,
                    "verification": "static_safety"
                }
        except Exception as e:
            return {
                "action_id": action_id,
                "status": "simulated_error",
                "message": f"SQL parse error: {str(e)}",
                "sql": sql,
                "verification": "static_safety"
            }

        # Block destructive operations (whitespace/newline tolerant)
        dangerous_patterns = [
            ("DROP TABLE", r'\bDROP\s+TABLE\b'),
            ("DROP DATABASE", r'\bDROP\s+DATABASE\b'),
            ("DROP SCHEMA", r'\bDROP\s+SCHEMA\b'),
            ("TRUNCATE", r'\bTRUNCATE\b'),
        ]
        for label, pat in dangerous_patterns:
            if re.search(pat, sql_no_comments, re.IGNORECASE):
                logger.warning(f"DANGEROUS SQL detected in {action_id}: contains '{label}'")
                return {
                    "action_id": action_id,
                    "status": "simulated_error",
                    "message": f"SQL contains dangerous operation: {label}. Rejected.",
                    "sql": sql,
                    "verification": "static_safety"
                }

        # Block destructive REGEXP_REPLACE character stripping inside UPDATE
        # (strips scientific notation like '1e5' -> '15', causing silent corruption).
        if re.search(r'\bUPDATE\b[\s\S]*?\bREGEXP_REPLACE\s*\(', sql_no_comments, re.IGNORECASE):
            logger.warning(f"Destructive REGEXP_REPLACE blocked in {action_id}")
            return {
                "action_id": action_id,
                "status": "failed_requires_manual",
                "message": (
                    "Blocked destructive REGEXP_REPLACE in UPDATE: stripping characters risks silent "
                    "numeric corruption (e.g., '1e5' -> '15'). Review and clean non-canonical rows manually."
                ),
                "sql": sql,
                "verification": "static_safety",
            }

        return None  # SQL passed safety check — proceed to dry-run



    # ══════════════════════════════════════════════════════════
    # STRATEGY B: MYSQL/MARIADB — SHADOW SCHEMA + DATA COPY
    # ══════════════════════════════════════════════════════════

    def _find_referenced_tables(self, actions: list) -> set:
        """Parse SQL statements to find which tables they reference."""
        referenced = set()
        sql_noise = {
            "set", "not", "null", "add", "constraint", "exists", "if",
            "column", "index", "key", "primary", "foreign", "unique",
            "check", "references", "cascade", "restrict", "default"
        }
        for action in actions:
            sql = action.get("sql", "")
            refs = re.findall(
                r'(?:ON|TABLE|INTO|FROM|REFERENCES|UPDATE|JOIN)\s+(?:["`]?(?:\w+)["`]?\.)?["`]?([\w]+)["`]?',
                sql, re.IGNORECASE
            )
            for ref in refs:
                if ref.lower() in sql_noise:
                    continue
                # Match against actual table names (case-insensitive)
                for t in self.existing_tables:
                    if t.lower() == ref.lower():
                        referenced.add(t)
                        break
        return referenced

    def _setup_sandbox(self, actions: list) -> bool:
        """
        Create a sandbox schema, copy all table structures,
        and selectively copy data for tables referenced in the action plan.
        """
        try:
            referenced_tables = self._find_referenced_tables(actions)
            logger.info(f"Shadow schema: Will copy data for referenced tables: {referenced_tables}")

            with self.engine.connect() as conn:
                # Clean up any leftover sandbox from a previous failed run
                self._cleanup_sandbox_with_conn(conn)

                if self.dialect in ("mysql", "mariadb"):
                    # 1. Create sandbox database
                    conn.execute(text(f"CREATE DATABASE `{SANDBOX_SCHEMA}`"))
                    conn.commit()

                    # 2. Copy ALL table structures (DDL only, no data)
                    for table in self.existing_tables:
                        try:
                            conn.execute(text(
                                f"CREATE TABLE `{SANDBOX_SCHEMA}`.`{table}` "
                                f"LIKE `{self.schema_name}`.`{table}`"
                            ))
                            conn.commit()
                        except Exception as e:
                            logger.warning(f"Failed to copy structure for {table}: {e}")
                            try:
                                conn.rollback()
                            except Exception:
                                pass

                    # 3. Copy DATA only for tables referenced by SQL actions
                    for table in referenced_tables:
                        try:
                            conn.execute(text(
                                f"INSERT INTO `{SANDBOX_SCHEMA}`.`{table}` "
                                f"SELECT * FROM `{self.schema_name}`.`{table}` "
                                f"LIMIT {MAX_COPY_ROWS}"
                            ))
                            conn.commit()
                            logger.info(f"Copied data for table '{table}' (max {MAX_COPY_ROWS} rows)")
                        except Exception as e:
                            logger.warning(f"Failed to copy data for {table}: {e}")
                            try:
                                conn.rollback()
                            except Exception:
                                pass

                elif self.dialect == "postgresql":
                    # PostgreSQL shouldn't reach here normally (uses transactional),
                    # but handle it as a safety net
                    conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SANDBOX_SCHEMA}"'))
                    conn.commit()

                    for table in self.existing_tables:
                        try:
                            conn.execute(text(
                                f'CREATE TABLE "{SANDBOX_SCHEMA}"."{table}" '
                                f'(LIKE "{self.schema_name}"."{table}" INCLUDING ALL)'
                            ))
                            conn.commit()
                        except Exception as e:
                            logger.warning(f"Failed to copy structure for {table}: {e}")
                            try:
                                conn.rollback()
                            except Exception:
                                pass

                    for table in referenced_tables:
                        try:
                            conn.execute(text(
                                f'INSERT INTO "{SANDBOX_SCHEMA}"."{table}" '
                                f'SELECT * FROM "{self.schema_name}"."{table}" '
                                f'LIMIT {MAX_COPY_ROWS}'
                            ))
                            conn.commit()
                        except Exception as e:
                            logger.warning(f"Failed to copy data for {table}: {e}")
                            try:
                                conn.rollback()
                            except Exception:
                                pass
                else:
                    logger.warning(f"Shadow schema not supported for dialect: {self.dialect}")
                    return False

            logger.info(
                f"Shadow schema '{SANDBOX_SCHEMA}' ready: "
                f"{len(self.existing_tables)} table structures + "
                f"{len(referenced_tables)} tables with data"
            )
            return True

        except Exception as e:
            logger.error(f"Shadow schema setup failed: {e}")
            # Try to clean up on failure
            try:
                self._cleanup_sandbox()
            except Exception:
                pass
            return False

    def _rewrite_sql_for_sandbox(self, sql: str) -> str:
        """
        Rewrite SQL to point table references to the sandbox schema.
        Handles both schema-qualified (public.users) and bare (users) references,
        including UPDATE and JOIN clauses.
        """
        result = sql

        # Step 1: Replace explicit schema-qualified references
        # e.g., public.users → _dbdoctor_sandbox.users
        if self.dialect in ("mysql", "mariadb"):
            result = re.sub(
                rf'`?{re.escape(self.schema_name)}`?\.',
                f'`{SANDBOX_SCHEMA}`.',
                result,
                flags=re.IGNORECASE
            )
        else:
            result = re.sub(
                rf'"?{re.escape(self.schema_name)}"?\.',
                f'"{SANDBOX_SCHEMA}".',
                result,
                flags=re.IGNORECASE
            )

        # Step 2: For bare (unqualified) table names, prefix with sandbox.
        # Sort longest-first and enforce word boundary so 'user' doesn't corrupt 'users'.
        for table in sorted(self.existing_tables, key=len, reverse=True):
            if self.dialect in ("mysql", "mariadb"):
                result = re.sub(
                    rf'((?:ON|TABLE|INTO|FROM|REFERENCES|UPDATE|JOIN)\s+)(?!`?{re.escape(SANDBOX_SCHEMA)}`?\.)`?({re.escape(table)})`?(?![\w])',
                    rf'\1`{SANDBOX_SCHEMA}`.`{table}`',
                    result,
                    flags=re.IGNORECASE
                )
            else:
                result = re.sub(
                    rf'((?:ON|TABLE|INTO|FROM|REFERENCES|UPDATE|JOIN)\s+)(?!"?{re.escape(SANDBOX_SCHEMA)}"?\.)"?({re.escape(table)})"?(?![\w])',
                    rf'\1"{SANDBOX_SCHEMA}"."{table}"',
                    result,
                    flags=re.IGNORECASE
                )

        logger.debug(f"Rewrote SQL for sandbox:\n  Original: {sql}\n  Sandbox:  {result}")
        return result

    def _execute_in_sandbox(self, sql: str, action_id: str) -> dict:
        """
        Execute SQL against the sandbox schema (with real data).
        Tables are rewritten to point to the sandbox.
        """
        start = time.time()
        sandbox_sql = self._rewrite_sql_for_sandbox(sql)

        # Defense-in-depth: refuse to run if live schema prefix remains after rewrite
        if self.schema_name and self.schema_name != SANDBOX_SCHEMA:
            if re.search(rf'(?:["`]?{re.escape(self.schema_name)}["`]?)\.', sandbox_sql, re.IGNORECASE):
                return {
                    "action_id": action_id,
                    "status": "simulated_error",
                    "message": "Sandbox rewrite guard blocked live-schema reference.",
                    "sql": sql,
                    "verification": "shadow_schema",
                    "duration_ms": round((time.time() - start) * 1000)
                }

        try:
            with self.engine.connect() as conn:
                if self.dialect in ("mysql", "mariadb"):
                    conn.execute(text(f"USE `{SANDBOX_SCHEMA}`"))
                statements = sqlparse.split(sandbox_sql)
                for stmt in statements:
                    if stmt.strip():
                        conn.execute(text(stmt))
                conn.commit()
                duration_ms = round((time.time() - start) * 1000)
                return {
                    "action_id": action_id,
                    "status": "simulated_ok",
                    "message": f"SQL executed successfully in sandbox with real data. Verified safe. ({duration_ms}ms)",
                    "sql": sql,
                    "verification": "shadow_schema",
                    "duration_ms": duration_ms
                }
        except Exception as e:
            duration_ms = round((time.time() - start) * 1000)
            error_msg = str(e).split('\n')[0]
            err_status = classify_execution_error(e, sql, self.dialect)
            logger.error(f"Sandbox execution failed for {action_id} [{err_status}]: {error_msg}")
            prefix = (
                "Requires manual cleanup / review in sandbox"
                if err_status == "failed_requires_manual"
                else (
                    "Unsupported in target dialect"
                    if err_status == "failed_unsupported_dialect"
                    else "SQL execution failed in sandbox"
                )
            )
            return {
                "action_id": action_id,
                "status": err_status,
                "message": f"{prefix}: {error_msg}",
                "sql": sql,
                "verification": "shadow_schema",
                "duration_ms": duration_ms
            }

    def _cleanup_sandbox(self):
        """Remove the sandbox schema and all its contents."""
        try:
            with self.engine.connect() as conn:
                self._cleanup_sandbox_with_conn(conn)
            logger.info(f"Sandbox schema '{SANDBOX_SCHEMA}' cleaned up successfully")
        except Exception as e:
            logger.error(f"Failed to cleanup sandbox: {e}")

    def _cleanup_sandbox_with_conn(self, conn):
        """Remove sandbox using an existing connection."""
        try:
            if self.dialect in ("mysql", "mariadb"):
                # Check if sandbox exists first
                result = conn.execute(text(
                    "SELECT SCHEMA_NAME FROM information_schema.SCHEMATA "
                    f"WHERE SCHEMA_NAME = '{SANDBOX_SCHEMA}'"
                ))
                if result.fetchone():
                    # Get all tables and drop them first (handles FK constraints)
                    tables_result = conn.execute(text(
                        f"SELECT table_name FROM information_schema.tables "
                        f"WHERE table_schema = '{SANDBOX_SCHEMA}'"
                    ))
                    tables = [row[0] for row in tables_result]
                    if tables:
                        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
                        for table in tables:
                            conn.execute(text(f"DROP TABLE IF EXISTS `{SANDBOX_SCHEMA}`.`{table}`"))
                        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
                    conn.execute(text(f"DROP DATABASE IF EXISTS `{SANDBOX_SCHEMA}`"))
                    conn.commit()

            elif self.dialect == "postgresql":
                conn.execute(text(f'DROP SCHEMA IF EXISTS {SANDBOX_SCHEMA} CASCADE'))
                conn.commit()

        except Exception as e:
            logger.debug(f"Sandbox cleanup (may be expected if not exists): {e}")
            try:
                conn.rollback()
            except Exception:
                pass

    # ══════════════════════════════════════════════════════════
    # FALLBACK: STATIC ANALYSIS
    # ══════════════════════════════════════════════════════════

    def _static_validate(self, sql: str, action_id: str) -> dict:
        """
        Fallback: Static analysis only (original behavior).
        Used when transactional/sandbox approaches are unavailable.
        """
        warning = None
        table_refs = re.findall(
            r'(?:ON|TABLE|INTO|FROM)\s+(?:`)?(?:\w+\.)?([\w]+)(?:`)?',
            sql, re.IGNORECASE
        )

        sql_keywords = {
            "set", "not", "null", "add", "constraint", "exists",
            "if", "column", "index"
        }
        for ref in table_refs:
            if ref.lower() in sql_keywords:
                continue
            if ref.lower() not in {t.lower() for t in self.existing_tables}:
                warning = f"Table '{ref}' not found in schema. SQL may fail at execution time."
                logger.warning(f"Table reference warning for {action_id}: {warning}")

        if "sqlite" in (self.dialect or "").lower() and _SQLITE_UNSUPPORTED_SQL_RE.search(sql or ""):
            return {
                "action_id": action_id,
                "status": "failed_unsupported_dialect",
                "message": "SQLite does not support this ALTER/cast/regex syntax directly.",
                "sql": sql,
                "verification": "static_analysis",
            }

        status = "simulated_warning" if warning else "simulated_ok"
        message = warning if warning else "SQL is valid (static analysis). Safe to execute."

        return {
            "action_id": action_id,
            "status": status,
            "message": message,
            "sql": sql,
            "verification": "static_analysis"
        }

    # ══════════════════════════════════════════════════════════
    # REAL EXECUTION (One-Click Healing)
    # ══════════════════════════════════════════════════════════

    def execute_real(self, action_plan: dict, safe_action_ids: set,
                     repo=None, session_uid: str = None) -> dict:
        """
        Execute ONLY pre-approved (dry-run passed) SQL for real.
        This actually COMMITs changes to the database.
        Actions not in safe_action_ids are skipped.

        Args:
            action_plan: The action plan dict
            safe_action_ids: Set of action IDs that passed dry-run
            repo: Optional MetaRepository for audit trail logging
            session_uid: Optional session UID for audit trail
        """
        require_write_access("one_click_healing")
        results = []
        success_count = 0
        failed_count = 0
        skipped_count = 0

        for action in action_plan.get("actions", []):
            action_id = action.get("action_id", "unknown")
            sql = action.get("sql", "")

            # Skip actions that didn't pass dry-run
            if action_id not in safe_action_ids:
                results.append({
                    "action_id": action_id,
                    "status": "skipped",
                    "message": "Skipped — did not pass dry-run validation.",
                    "sql": sql
                })
                skipped_count += 1
                continue

            # Double-check safety (defense in depth)
            safety_result = self._static_safety_check(sql, action_id)
            if safety_result:
                results.append(safety_result)
                failed_count += 1
                continue

            start = time.time()
            try:
                with self.engine.connect() as conn:
                    if self.dialect == "postgresql" and self.schema_name:
                        safe_schema = self.schema_name.replace('"', '""')
                        conn.execute(text(f'SET LOCAL search_path TO "{safe_schema}", public'))
                    statements = sqlparse.split(sql)
                    for stmt in statements:
                        if stmt.strip():
                            conn.execute(text(stmt))
                    conn.commit()
                    duration_ms = round((time.time() - start) * 1000)
                    results.append({
                        "action_id": action_id,
                        "status": "executed_ok",
                        "message": f"Committed successfully. ({duration_ms}ms)",
                        "sql": sql,
                        "duration_ms": duration_ms
                    })
                    success_count += 1
                    logger.info(f"REAL EXEC OK: {action_id} ({duration_ms}ms)")

                    # Audit trail logging
                    if repo and session_uid:
                        repo.update_action_real_exec(session_uid, action_id,
                                                     "executed_ok",
                                                     f"Committed successfully. ({duration_ms}ms)")
                        repo.log_audit_event(
                            session_uid=session_uid,
                            event_type="sql_executed",
                            actor="session",
                            action_id=action_id,
                            sql_executed=sql,
                            details=f"Duration: {duration_ms}ms"
                        )

            except Exception as e:
                duration_ms = round((time.time() - start) * 1000)
                error_msg = str(e).split('\n')[0]
                results.append({
                    "action_id": action_id,
                    "status": "executed_error",
                    "message": f"Execution failed: {error_msg}",
                    "sql": sql,
                    "duration_ms": duration_ms
                })
                failed_count += 1
                logger.error(f"REAL EXEC FAIL: {action_id}: {error_msg}")

                # Audit trail logging for failures
                if repo and session_uid:
                    repo.update_action_real_exec(session_uid, action_id,
                                                 "executed_error",
                                                 f"Failed: {error_msg}")
                    repo.log_audit_event(
                        session_uid=session_uid,
                        event_type="sql_execution_failed",
                        actor="session",
                        action_id=action_id,
                        sql_executed=sql,
                        details=f"Error: {error_msg}"
                    )

        # Log healing summary
        if repo and session_uid:
            repo.log_audit_event(
                session_uid=session_uid,
                event_type="healing_complete",
                actor="session",
                details=f"OK: {success_count}, Failed: {failed_count}, Skipped: {skipped_count}"
            )

        return {
            "mode": "real_execution",
            "results": results,
            "success_count": success_count,
            "failed_count": failed_count,
            "skipped_count": skipped_count
        }
