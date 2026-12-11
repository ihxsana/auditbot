"""
AuditBot — Schema Analyst Agent
Sends schema DDL to LLM, parses structured IssueReport.
Uses structured modular Rule Engine to post-process, validate, and inject issues.
"""

import logging
import os
import sys
import re
import time
from pathlib import Path

# Ensure auditbot package directory is in sys.path so 'agents.rules' resolves properly
_auditbot_root = Path(__file__).resolve().parent.parent
_project_root = _auditbot_root.parent
for _p in [str(_auditbot_root), str(_project_root)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from auditbot.utils.llm_client import call_llm
from auditbot.utils.model_catalog import DEFAULT_MODEL, resolve_model
from auditbot.utils.parser import safe_parse_json, validate_issue_report
from agents.rules.constants import GLOBAL_FLATCASE_MAP
from agents.rules.parser import parse_ddl_tables

# Import modular rules
from agents.rules import (
    check_naming_violations,
    check_duplicate_indexes,
    check_missing_indexes_on_lookup,
    check_missing_not_null,
    check_missing_check_constraints,
    check_missing_unique_email,
    check_missing_not_null_additional,
    check_missing_primary_keys,
    check_missing_foreign_keys,
    check_missing_indexes_on_fk,
    check_data_type_mismatches,
    check_missing_unique_constraints,
    check_missing_default_timestamps,
    check_dirty_data,
    apply_committee_voting,
    apply_ddl_aware_validation
)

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
   - DO NOT flag these columns as missing_not_null: payment_date, updated_at, notes, description, address, phone, birth_date.
   - Only flag NOT NULL if the column currently allows NULL and logically should NOT.

3. MISSING UNIQUE (type: missing_unique)
   - Columns that should be unique: email addresses, and compound keys like (order_id, product_id) in join tables -> MEDIUM

4. MISSING CHECK (type: missing_check)
   - Columns needing value validation: price/amount/stock >= 0, quantity > 0, status IN (...) -> MEDIUM
   - quantity columns should be flagged as missing_check (> 0), NOT as missing_not_null.
   - Even if a financial column is VARCHAR (wrong data type), it still needs a CHECK (> 0) constraint.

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


def _safe_float(val, default: float = 0.0) -> float:
    try:
        return float(val) if val is not None else default
    except (TypeError, ValueError):
        return default


class SchemaAnalystAgent:
    def analyze(self, schema_ddl: str, max_retries: int = 5,
                custom_rules: list = None,
                provider_override: str = None,
                model_override: str = None,
                schema_name: str = None,
                dialect: str = "postgresql") -> dict:
        """
        Runs the schema analysis. Resolves using a hybrid approach:
        1. Calls LLM to get initial issue candidate set.
        2. Post-processes candidate set with the deterministic rule engine.
        3. Standardizes result counts and returns the final JSON.
        """
        # Set up active model
        requested_model = model_override or os.getenv("9Router_MODEL", os.getenv("ACTIVE_LLM_MODEL", os.getenv("LLM_MODEL", DEFAULT_MODEL)))
        model = resolve_model(requested_model) if (provider_override or os.getenv("LLM_PROVIDER", "9router")) == "9router" else requested_model
        logger.info(f"Analyzing schema using model: {model}")

        # Check if DDL is empty or invalid
        if not schema_ddl.strip():
            return {"issues": [], "summary": {"total": 0, "high": 0, "medium": 0, "low": 0}}

        system_prompt = ANALYST_SYSTEM_PROMPT
        if custom_rules:
            rule_lines = []
            for idx, r in enumerate(custom_rules, 1):
                if isinstance(r, dict):
                    sev = str(r.get("severity") or "medium").upper()
                    rname = str(r.get("name") or f"Rule {idx}").strip()
                    rtext = str(r.get("rule_text") or "").strip()
                    rule_lines.append(f"- Rule {idx} [{sev}] ({rname}): {rtext}")
                else:
                    rule_lines.append(f"- {r}")
            rules_str = "\n".join(rule_lines)
            system_prompt += f"\n\nADDITIONAL RULES CUSTOMIZED BY USER:\n{rules_str}"

        # Determine architecture target
        use_committee = os.getenv("HYBRID_VOTE_MODE", "committee") == "committee"

        # Long schemas produce truncated LLM output that upstream gateways tend to cut.
        # Split the LLM call per table group; the deterministic rule engine still runs
        # on the FULL DDL below, so cross-table detection is preserved.
        batching_mode = os.getenv("LLM_BATCHING", "auto").lower()
        max_tables = max(1, int(os.getenv("LLM_BATCH_MAX_TABLES", "5")))
        table_count = len(parse_ddl_tables(schema_ddl))

        if batching_mode != "off" and table_count > max_tables:
            logger.info(
                f"Batching enabled: {table_count} tabel > {max_tables} per batch "
                f"(mode={batching_mode})"
            )
            raw_result = self._batched_analysis(
                system_prompt, schema_ddl, max_retries, max_tables,
                provider_override=provider_override, model_override=model_override,
            )
        elif use_committee:
            logger.info("Using multi-voter committee consensus architecture.")
            raw_result = self._committee_analysis(
                system_prompt, schema_ddl, max_retries,
                provider_override=provider_override, model_override=model_override,
            )
        else:
            logger.info("Using single voter LLM architecture.")
            raw_result = self._single_analysis(
                system_prompt, schema_ddl, max_retries,
                provider_override=provider_override, model_override=model_override,
            )

        # Run deterministic rule engine post-processing
        logger.info("Running deterministic rule engine post-processing pass...")
        final_result = self._post_process_issues(
            raw_result, schema_ddl, schema_name=schema_name, dialect=dialect
        )

        # Dynamic recalculation of summary counts
        issues = final_result.get("issues", [])
        summary = {"total": len(issues), "high": 0, "medium": 0, "low": 0}
        for iss in issues:
            sev = str(iss.get("severity") or "medium").lower()
            if sev not in summary:
                sev = "medium"
            summary[sev] += 1
        final_result["summary"] = summary

        logger.info(f"Analysis completed. Found {summary['total']} verified issues.")
        return final_result

    def _single_analysis(self, system_prompt: str, schema_ddl: str, max_retries: int,
                         provider_override: str = None, model_override: str = None) -> dict:
        """Executes a single voter LLM prompt cycle with structural error recovery and rule fallback."""
        # Strip long INSERT sample statements (including multi-line blocks) to keep prompt compact
        clean_ddl_lines = []
        insert_count = 0
        skip_insert_continuation = False
        for line in schema_ddl.splitlines():
            stripped_upper = line.strip().upper()
            if skip_insert_continuation:
                if ";" in line:
                    skip_insert_continuation = False
                continue
            if stripped_upper.startswith("INSERT INTO"):
                insert_count += 1
                if insert_count <= 5:
                    clean_ddl_lines.append(line)
                elif ";" not in line:
                    skip_insert_continuation = True
            else:
                clean_ddl_lines.append(line)
        condensed_ddl = "\n".join(clean_ddl_lines)

        user_prompt = f"Here is the schema DDL to analyze:\n\n{condensed_ddl}"
        logger.info(f"Calling single voter LLM (condensed DDL size: {len(condensed_ddl)} chars)...")

        for attempt in range(1, max_retries + 1):
            try:
                response = call_llm(
                    system_prompt=system_prompt,
                    user_content=user_prompt,
                    max_tokens=4096,
                    provider_override=provider_override,
                    model_override=model_override,
                )
                parsed = safe_parse_json(response)
                if parsed and validate_issue_report(parsed):
                    return parsed
                logger.warning(f"Attempt {attempt}/{max_retries}: Invalid output structure from LLM, retrying...")
            except Exception as e:
                logger.error(f"Attempt {attempt}/{max_retries} failed: {e}")
                if attempt == max_retries:
                    logger.warning("Single voter LLM exhausted retries; falling back to deterministic rules.")
                    return {"issues": [], "summary": {"total": 0, "high": 0, "medium": 0, "low": 0}, "_llm_fallback": True}
            # Gateway 9Router kadang mengembalikan stream kosong/terpotong berturut-turut.
            # Beri jeda agar upstream pulih sebelum percobaan berikutnya.
            if attempt < max_retries:
                backoff = min(2 ** attempt, 20)
                logger.info(f"Backoff {backoff}s sebelum percobaan {attempt + 1}/{max_retries}...")
                time.sleep(backoff)
        return {"issues": [], "summary": {"total": 0, "high": 0, "medium": 0, "low": 0}, "_llm_fallback": True}

    def _extract_indexes(self, schema_ddl: str) -> dict:
        """Peta nama_tabel -> statement CREATE INDEX miliknya.

        Extractor menaruh seluruh CREATE INDEX di ekor DDL, sehingga tanpa ini
        semua index jatuh ke batch terakhir. Batch lain lalu mengira index belum
        ada dan melaporkan missing_index palsu.
        """
        index_map: dict = {}
        for statement in schema_ddl.split(';'):
            if not re.search(r'CREATE\s+(?:UNIQUE\s+)?INDEX', statement, re.IGNORECASE):
                continue
            target = re.search(r'\bON\s+(?:ONLY\s+)?(?:[\w]+\.)?"?(\w+)"?\s*\(', statement, re.IGNORECASE)
            if not target:
                continue
            index_map.setdefault(target.group(1).lower(), []).append(statement.strip())
        return index_map

    def _strip_inserts(self, text: str) -> str:
        """Buang statement INSERT dari potongan DDL.

        ``parse_ddl_tables`` memotong per CREATE TABLE, sehingga tabel terakhir
        ikut menyerap seluruh INSERT di akhir berkas. Tanpa ini, batch terakhir
        bisa 35.000+ karakter dan tetap melewati batas upstream.
        """
        match = re.search(r'(?i)\bINSERT\s+INTO\b', text)
        if match:
            return text[:match.start()].rstrip()
        return text.rstrip()

    def _schema_overview(self, sections: list) -> str:
        """Ringkasan lintas tabel agar batch tetap bisa menilai relasi antar tabel."""
        lines = ["SCHEMA OVERVIEW — every table in this schema:"]
        for section in sections:
            lines.append(f"- {section[1]}")

        fks = []
        for section in sections:
            table = section[1]
            body = section[0]
            seen = set()
            # Bentuk 1: CONSTRAINT ... FOREIGN KEY(kolom) REFERENCES tabel(kolom)
            for m in re.finditer(
                r'FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+(?:[\w]+\.)?"?(\w+)"?\s*\(([^)]*)\)',
                body, re.IGNORECASE
            ):
                pair = (m.group(1).strip(), m.group(2), m.group(3).strip())
                if pair not in seen:
                    seen.add(pair)
                    fks.append(f"- {table}({pair[0]}) -> {pair[1]}({pair[2]})")
            # Bentuk 2: inline  kolom TIPE ... REFERENCES tabel(kolom)
            for m in re.finditer(
                r'(\w+)[^,()]*?\bREFERENCES\s+(?:[\w]+\.)?"?(\w+)"?\s*\(([^)]*)\)',
                body, re.IGNORECASE
            ):
                pair = (m.group(1).strip(), m.group(2), m.group(3).strip())
                if pair in seen:
                    continue
                seen.add(pair)
                fks.append(f"- {table}({pair[0]}) -> {pair[1]}({pair[2]})")

        if fks:
            lines.append("")
            lines.append("EXISTING FOREIGN KEYS (do not report these as missing):")
            lines.extend(fks)
        lines.append("")
        lines.append(
            "Only analyse the tables provided in this batch. When judging cross-table "
            "relations, rely on the overview and existing foreign keys above."
        )
        return "\n".join(lines)

    def _batched_analysis(self, system_prompt: str, schema_ddl: str,
                          max_retries: int, max_tables: int,
                          provider_override: str = None, model_override: str = None) -> dict:
        """Analisis per kelompok tabel agar output LLM tidak melebihi batas upstream.

        Deteksi lintas tabel tetap utuh karena rule engine deterministik dijalankan
        pada DDL lengkap setelah tahap ini.
        """
        sections = parse_ddl_tables(schema_ddl)
        if not sections:
            logger.warning("Batching: DDL tidak mengandung CREATE TABLE, jatuh ke single analysis.")
            return self._single_analysis(system_prompt, schema_ddl, max_retries)

        overview = self._schema_overview(sections)
        index_map = self._extract_indexes(schema_ddl)
        if index_map:
            logger.info(f"Batching: {sum(len(v) for v in index_map.values())} index "
                        f"disebar ke batch tabel pemiliknya")
        batches = [sections[i:i + max_tables] for i in range(0, len(sections), max_tables)]
        logger.info(f"Batching: {len(sections)} tabel -> {len(batches)} batch (maks {max_tables} tabel/batch)")

        merged: dict[tuple, dict] = {}
        failed_batches = []

        for index, group in enumerate(batches, start=1):
            names = [section[1] for section in group]
            batch_ddl = "\n\n".join(self._strip_inserts(section[0].strip()) for section in group)

            own_indexes = []
            for section in group:
                own_indexes.extend(index_map.get(section[1].lower(), []))

            user_prompt = (
                f"{overview}\n\n"
                f"=== TABLES IN THIS BATCH ({len(names)}): {', '.join(names)} ===\n\n"
                f"{batch_ddl}"
            )
            if own_indexes:
                user_prompt += (
                    "\n\n=== INDEXES ALREADY DEFINED ON THESE TABLES "
                    "(do NOT report these as missing) ===\n"
                    + "\n".join(own_indexes)
                )

            parsed = None
            for attempt in range(1, max_retries + 1):
                try:
                    logger.info(f"Batch {index}/{len(batches)} attempt {attempt}/{max_retries} "
                                f"({len(batch_ddl)} chars): {', '.join(names)}")
                    response = call_llm(
                        system_prompt=system_prompt,
                        user_content=user_prompt,
                        max_tokens=4096,
                        provider_override=provider_override,
                        model_override=model_override,
                    )
                    candidate = safe_parse_json(response)
                    if candidate and validate_issue_report(candidate):
                        parsed = candidate
                        break
                    logger.warning(f"Batch {index} attempt {attempt}: struktur output tidak valid")
                except Exception as e:
                    logger.error(f"Batch {index} attempt {attempt} gagal: {e}")
                if attempt < max_retries:
                    backoff = min(2 ** attempt, 20)
                    logger.info(f"Batch {index} backoff {backoff}s...")
                    time.sleep(backoff)

            if parsed is None:
                failed_batches.append(names)
                logger.error(f"Batch {index}/{len(batches)} GAGAL total: {', '.join(names)}")
                continue

            count = 0
            for issue in parsed.get("issues", []):
                signature = (
                    str(issue.get("table") or "").lower().replace('"', '').strip(),
                    str(issue.get("column") or "").lower().replace('"', '').strip(),
                    str(issue.get("type") or "").lower().strip(),
                )
                count += 1
                existing = merged.get(signature)
                if existing is None or _safe_float(issue.get("confidence")) > _safe_float(existing.get("confidence")):
                    merged[signature] = issue
            logger.info(f"Batch {index}/{len(batches)} selesai: {count} isu "
                        f"(unik kumulatif: {len(merged)})")

        if failed_batches:
            logger.error(f"Batching selesai dengan {len(failed_batches)} batch gagal: "
                         f"{[', '.join(b) for b in failed_batches]}")
        else:
            logger.info(f"Batching selesai: {len(batches)} batch OK, {len(merged)} isu unik")

        issues = list(merged.values())
        return {
            "issues": issues,
            "summary": {"total": len(issues), "high": 0, "medium": 0, "low": 0},
            "_batched": True,
            "_batch_count": len(batches),
            "_failed_batches": failed_batches,
        }

    def _committee_analysis(self, system_prompt: str, schema_ddl: str,
                            max_retries: int,
                            provider_override: str = None, model_override: str = None) -> dict:
        """Executes parallel committee voting with the selected 9Router model."""
        import concurrent.futures
        user_prompt = f"Here is the schema DDL to analyze:\n\n{schema_ddl}"
        
        def _run_voter(voter_id: int) -> dict:
            for attempt in range(1, max_retries + 1):
                try:
                    logger.info(f"Voter {voter_id} - Attempt {attempt}: Calling LLM...")
                    response = call_llm(
                        system_prompt=system_prompt,
                        user_content=user_prompt,
                        provider_override=provider_override,
                        model_override=model_override,
                    )
                    parsed = safe_parse_json(response)
                    if parsed and validate_issue_report(parsed):
                        return parsed
                except Exception as e:
                    logger.warning(f"Voter {voter_id} failed: {e}")
                if attempt < max_retries:
                    delay = min(2 ** attempt, 20) + voter_id  # stagger agar tidak serempak
                    time.sleep(delay)
            return {"issues": []}

        logger.info("Spawning 3 parallel voters for consensus building...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(_run_voter, i) for i in range(1, 4)]
            results = [f.result() for f in futures]

        # Consolidated issue collection
        all_issue_map = {}
        for res in results:
            for iss in res.get("issues", []):
                sig = (
                    str(iss.get("table") or "").lower().replace('"', ''),
                    str(iss.get("column") or "").lower().replace('"', ''),
                    str(iss.get("type") or "").lower()
                )
                if sig not in all_issue_map:
                    all_issue_map[sig] = iss
                else:
                    existing_conf = _safe_float(all_issue_map[sig].get("confidence"))
                    new_conf = _safe_float(iss.get("confidence"))
                    if new_conf > existing_conf:
                        all_issue_map[sig] = iss

        committee_issues = list(all_issue_map.values())
        return {
            "issues": committee_issues,
            "summary": {"total": len(committee_issues), "high": 0, "medium": 0, "low": 0}
        }

    def _parse_ddl_tables(self, schema_ddl: str) -> list:
        """Compatibility wrapper pointing to modular parser."""
        return parse_ddl_tables(schema_ddl)

    def _post_process_issues(
        self,
        result: dict,
        schema_ddl: str,
        schema_name: str = None,
        dialect: str = "postgresql",
    ) -> dict:
        """
        Deterministic safety net that catches issues LLMs consistently miss.
        Calls the modular sub-package rules to perform checks.
        """
        issues = result.get("issues", [])

        # Normalise identifiers. Batched LLM calls restart numbering at issue_001, so
        # merging several batch results produces duplicate ids (observed: 34 rows,
        # 14 unique ids). Everything downstream trusts ids to be unique — the planner
        # maps actions through ``resolves``, the repository stores them, and the report
        # displays them — so renumber before anything else touches them.
        for position, issue in enumerate(issues, start=1):
            issue["id"] = f"issue_{position:03d}"

        existing_keys = set()
        existing_col_types = set()

        # Some findings describe a table-level object rather than a column. A primary
        # key is the clearest case: the model may report it against column "id" while
        # the rule engine reports it with no column, producing two identical actions
        # that both try to add a PK (the second fails with "multiple primary keys").
        TABLE_LEVEL_ISSUE_TYPES = {"missing_primary_key"}

        def _dedupe_key(table, column, issue_type):
            issue_type_norm = (issue_type or "").lower()
            column_norm = "" if issue_type_norm in TABLE_LEVEL_ISSUE_TYPES else (column or "").lower()
            return ((table or "").lower(), column_norm, issue_type_norm)

        # Track initial LLM candidate keys
        llm_initial_keys = set()
        rule_intended_keys = set()

        for iss in issues:
            key = _dedupe_key(iss.get("table") or "", iss.get("column"), iss.get("type") or "")
            existing_keys.add(key)
            llm_initial_keys.add(key)
            col_type_key = ((iss.get("column") or "").lower(), (iss.get("type") or "").lower())
            existing_col_types.add(col_type_key)

        used_ids = {str(iss.get("id")) for iss in issues if iss.get("id")}
        next_id = len(issues) + 1
        llm_issue_count_for_voting = len(issues)

        def _add_issue(table, column, issue_type, severity, confidence, reason, impact, fix):
            nonlocal next_id
            key = _dedupe_key(table, column, issue_type)
            rule_intended_keys.add(key)
            
            if issue_type == "dirty_data" or key not in existing_keys:
                cand_id = f"issue_{next_id:03d}"
                while cand_id in used_ids:
                    next_id += 1
                    cand_id = f"issue_{next_id:03d}"
                used_ids.add(cand_id)
                issues.append({
                    "id": cand_id,
                    "type": issue_type,
                    "table": table,
                    "column": column,
                    "severity": severity,
                    "confidence": confidence,
                    "reason": reason,
                    "impact": impact,
                    "suggested_fix": fix,
                    "_origin": "rule",
                })
                existing_keys.add(key)
                next_id += 1
                logger.info(f"Post-process injected: {issue_type} on {table}.{column}")
            else:
                logger.info(f"Post-process DEDUP blocked: {issue_type} on {table}.{column} (key already exists)")

        # Run modular schema and data checks
        check_naming_violations(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_duplicate_indexes(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_indexes_on_lookup(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_not_null(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_check_constraints(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_unique_email(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_not_null_additional(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_primary_keys(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_foreign_keys(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_indexes_on_fk(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_data_type_mismatches(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_unique_constraints(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        check_missing_default_timestamps(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)
        
        # Run dirty data check
        check_dirty_data(schema_ddl, _add_issue, schema_name=schema_name, dialect=dialect)

        # Run consensus voting consensus filter
        has_insert_data = "INSERT INTO" in schema_ddl.upper()
        filtered_issues = apply_committee_voting(
            issues=issues,
            llm_initial_keys=llm_initial_keys,
            rule_intended_keys=rule_intended_keys,
            llm_issue_count_for_voting=llm_issue_count_for_voting,
            has_insert_data=has_insert_data,
        )

        # Build type count per table for DDL aware validation
        type_count_per_table = {}
        for iss in filtered_issues:
            key = ((iss.get("table") or "").lower(), (iss.get("type") or "").lower())
            type_count_per_table[key] = type_count_per_table.get(key, 0) + 1

        # Run DDL aware validation
        final_validated_issues = apply_ddl_aware_validation(
            issues=filtered_issues,
            schema_ddl=schema_ddl,
            type_count_per_table=type_count_per_table
        )

        # Apply confidence gate
        min_conf = float(os.getenv("MIN_CONFIDENCE", "0.0"))
        if min_conf > 0:
            before = len(final_validated_issues)
            final_validated_issues = [
                iss for iss in final_validated_issues
                if _safe_float(iss.get("confidence")) >= min_conf
            ]
            after = len(final_validated_issues)
            if before != after:
                logger.info(f"Confidence filter (>= {min_conf}): dropped {before - after} of {before} issues")

        result["issues"] = final_validated_issues
        return result
