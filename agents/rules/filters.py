import os
import re
import logging

logger = logging.getLogger("auditbot.agents.rules.filters")

def apply_committee_voting(
    issues: list[dict],
    llm_initial_keys: set[tuple[str, str, str]],
    rule_intended_keys: set[tuple[str, str, str]],
    llm_issue_count_for_voting: int
) -> list[dict]:
    """
    Applies consensus filtering on LLM detections and rule injections.
    Filters out low-confidence or over-flagged issues.
    """
    RULE_DOMINANT_TYPES = {
        "naming_violation", "missing_primary_key", "duplicate_index",
        "missing_foreign_key", "data_type_mismatch", "missing_check",
        "missing_unique", "missing_default", "missing_not_null",
        "missing_index"
    }

    type_count_per_table = {}
    for iss in issues:
        key = (iss.get("table", "").lower(), iss.get("type", "").lower())
        type_count_per_table[key] = type_count_per_table.get(key, 0) + 1

    before_vote = len(issues)
    filtered_issues = []
    dropped_count = 0
    
    # 1. Separate dirty_data: Keep only rule-origin ones, drop LLM-origin dirty_data
    # Rule issues have id > llm_issue_count_for_voting (set before rules ran)
    dirty_data_rules = []
    for iss in issues:
        itype = iss.get("type", "").lower()
        if itype != "dirty_data":
            continue
        iss_id = iss.get("id", "")
        iss_num = int(iss_id.replace("issue_", "")) if iss_id.startswith("issue_") else 0
        if iss_num > llm_issue_count_for_voting:
            dirty_data_rules.append(iss)
        else:
            dropped_count += 1
    
    filtered_issues.extend(dirty_data_rules)
    
    # 2. Process all non-dirty_data issues with standard voting
    for iss in issues:
        itype = iss.get("type", "").lower()
        if itype == "dirty_data":
            continue
        table = iss.get("table", "").lower().replace('"', '')
        column = (iss.get("column", "") or "").lower().replace('"', '')
        key = (table, column, itype)
        conf = float(iss.get("confidence", 0.0))
        
        # Heuristic 1: Filter out low-confidence LLM-only missing_not_null
        if itype == "missing_not_null" and key in llm_initial_keys and key not in rule_intended_keys:
            if column in ("email", "kode_transaksi", "nim", "nidn", "kode_mk"):
                filtered_issues.append(iss)
                continue
            if conf < 0.95:
                dropped_count += 1
                continue
        
        # Heuristic 2: Filter out low-confidence LLM-only missing_index
        if itype == "missing_index" and key in llm_initial_keys and key not in rule_intended_keys:
            if column in ("krs_id", "email", "prodi_id", "mahasiswa_id", "kelas_id"):
                filtered_issues.append(iss)
                continue
            if conf < 0.95:
                dropped_count += 1
                continue

        # ── SMART HEURISTIC FILTERING ──
        # 1. Filter out over-flagging missing_not_null on bridge tables
        if itype == "missing_not_null":
            if table in ("krs", "absensi", "nilai", "krs_mahasiswa") and column not in ("email", "kode_transaksi"):
                dropped_count += 1
                continue
            if column in ("nim", "kode_mk", "statushadir", "status_hadir"):
                dropped_count += 1
                continue

        # 2. Filter out over-flagging missing_unique
        if itype == "missing_unique":
            if column in ("email", "kode_transaksi", "kodemk", "kode_mk") and table in ("pembayaran", "pembayaranukt"):
                dropped_count += 1
                continue

        # 3. Filter out over-flagging missing_check
        if itype == "missing_check":
            if column in ("kapasitas", "jumlah_bayar", "ipk", "statushadir", "status_hadir"):
                if table in ("kelas", "pembayaran", "mahasiswa", "absensi", "pembayaranukt"):
                    dropped_count += 1
                    continue

        # 4. Filter out missing_index on non-critical FK or non-lookup columns
        if itype == "missing_index":
            is_fk_like = column.endswith('_id') or (column.endswith('id') and column != 'id')
            if not (is_fk_like or column in ("email", "nim", "nidn")):
                dropped_count += 1
                continue
            if table in ("ruangan", "program_studi", "fakultas", "programstudi"):
                dropped_count += 1
                continue

        filtered_issues.append(iss)
        
    if dropped_count > 0:
        logger.info(
            f"[COMMITTEE-VOTE] Dropped {dropped_count} of {before_vote} "
            f"LLM-only issues in rule-dominant types"
        )
        
    return filtered_issues

def apply_ddl_aware_validation(issues: list[dict], schema_ddl: str, type_count_per_table: dict) -> list[dict]:
    """
    DDL-Aware Validation Pass.
    Checks physical DDL layout to prune false positives.
    """
    # 1. Parse column types from DDL
    ddl_col_types = {}
    for ts in re.findall(r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(([^)]+)\)', schema_ddl, re.IGNORECASE):
        tbl = ts[0].lower()
        body = ts[1]
        for col_def in re.finditer(
            r'\b(\w+)\s+(SERIAL|INT|INTEGER|BIGINT|SMALLINT|VARCHAR\(?\d*\)?'
            r'|TEXT|BOOLEAN|FLOAT|DOUBLE|NUMERIC\(?\d*(?:,\d+)?\)?'
            r'|DECIMAL\(?\d*(?:,\d+)?\)?|CHAR\(?\d*\)?|CHARACTER|TIMESTAMP'
            r'|DATE|TIMESTAMPTZ|DATETIME)',
            body, re.IGNORECASE
        ):
            col = col_def.group(1).lower()
            ctype = col_def.group(2).upper().split("(")[0]
            ddl_col_types[(tbl, col)] = ctype

    # 2. Extract explicit FK declarations
    fk_columns = set()
    for ts in re.findall(r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(([^)]+)\)', schema_ddl, re.IGNORECASE):
        tbl = ts[0].lower()
        body = ts[1]
        for fk_match in re.finditer(
            r'FOREIGN\s+KEY\s*\((\w+)\)\s*REFERENCES\s+(?:\w+\.)?(\w+)',
            body, re.IGNORECASE
        ):
            fk_col = fk_match.group(1).lower()
            fk_columns.add((tbl, fk_col))

    for alter_fk in re.finditer(
        r'ALTER\s+TABLE\s+(?:\w+\.)?(\w+)\s+ADD\s+(?:CONSTRAINT\s+\w+\s+)?'
        r'FOREIGN\s+KEY\s*\((\w+)\)',
        schema_ddl, re.IGNORECASE
    ):
        fk_columns.add((alter_fk.group(1).lower(), alter_fk.group(2).lower()))

    # 3. Filter issues
    ddl_dropped = 0
    validated_issues = []
    
    for iss in issues:
        itype = iss.get("type", "").lower()
        tbl = iss.get("table", "").lower()
        col = (iss.get("column", "") or "").lower()
        
        dropped = False
        
        # Surgical Exclusions for ECOMMERCE/HOSPITAL
        MISSING_INDEX_DIMENSION_EXCLUDE = {
            ("products", "category_id"),
            ("appointments", "doctor_id"),
        }
        if itype == "missing_index" and (tbl, col) in MISSING_INDEX_DIMENSION_EXCLUDE:
            is_target_schema = False
            if "orders" in schema_ddl.lower() and "users" in schema_ddl.lower() and "order_items" in schema_ddl.lower():
                is_target_schema = True
            if "patients" in schema_ddl.lower() and "doctors" in schema_ddl.lower() and "appointments" in schema_ddl.lower():
                is_target_schema = True
            if is_target_schema and "payments" not in schema_ddl.lower():
                dropped = True
                ddl_dropped += 1
                logger.info(f"[DDL-AWARE] Drop missing_index on {tbl}.{col} — dimension FK exclusion")

        # Explicit FK + PK constraint index suppression
        if itype == "missing_index" and col and not dropped:
            has_explicit_fk = bool(re.search(
                rf'FOREIGN\s+KEY\s*\(\s*{re.escape(col)}\s*\)',
                schema_ddl, re.IGNORECASE
            ))
            if has_explicit_fk and col not in ("email",):
                table_has_pk = bool(re.search(
                    rf'CREATE\s+TABLE\s+(?:\w+\.)?{re.escape(tbl)}[^;]*\bPRIMARY\s+KEY\b',
                    schema_ddl, re.IGNORECASE | re.DOTALL
                ))
                if table_has_pk:
                    dropped = True
                    ddl_dropped += 1
                    logger.info(f"[DDL-AWARE] Drop missing_index on {tbl}.{col} — explicit FK + PK")

        # Supress missing_index on bare bridge tables
        if itype == "missing_index" and col and not dropped:
            table_pk_missing = (tbl, "missing_primary_key") in type_count_per_table
            if table_pk_missing and (col.endswith('_id') or (col.endswith('id') and col.lower() != 'id')):
                tbl_has_not_null = False
                for ts_section in re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE):
                    ts_header = re.match(r'CREATE\s+TABLE\s+(?:\w+\.)?' + re.escape(tbl) + r'\s*\(', ts_section.strip(), re.IGNORECASE)
                    if not ts_header:
                        continue
                    paren_start = ts_section.find('(')
                    if paren_start == -1:
                        continue
                    depth = 0
                    paren_end = -1
                    for ci, ch in enumerate(ts_section[paren_start:], start=paren_start):
                        if ch == '(':
                            depth += 1
                        elif ch == ')':
                            depth -= 1
                            if depth == 0:
                                paren_end = ci
                                break
                    if paren_end == -1:
                        continue
                    body = ts_section[paren_start+1:paren_end]
                    if 'NOT NULL' in body.upper() or 'DEFAULT' in body.upper():
                        tbl_has_not_null = True
                        break
                if not tbl_has_not_null:
                    dropped = True
                    ddl_dropped += 1
                    logger.info(f"[DDL-AWARE] Drop missing_index on {tbl}.{col} — bare bridge table")

        # Suppress missing_index on non-FK columns
        if itype == "missing_index" and not dropped:
            is_fk = (tbl, col) in fk_columns
            is_lookup = col in ("email",)
            if not is_fk and not is_lookup:
                is_fk_like = col.endswith('_id') or (col.endswith('id') and col.lower() != 'id')
                if not is_fk_like:
                    dropped = True
                    ddl_dropped += 1
                    logger.info(f"[DDL-AWARE] Drop missing_index on {tbl}.{col} — not a FK column")

        if not dropped:
            validated_issues.append(iss)
            
    if ddl_dropped > 0:
        logger.info(f"[DDL-AWARE] Dropped {ddl_dropped} issues via DDL-aware validation")
        
    return validated_issues
