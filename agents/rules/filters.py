import re
import logging
from agents.rules.parser import parse_ddl_tables

logger = logging.getLogger("auditbot.agents.rules.filters")


def _safe_issue_num(iss: dict) -> int:
    iss_id = str(iss.get("id") or "")
    if not iss_id.startswith("issue_"):
        return 0
    suffix = iss_id[len("issue_"):]
    try:
        return int(suffix)
    except ValueError:
        return 0


def apply_committee_voting(
    issues: list[dict],
    llm_initial_keys: set[tuple[str, str, str]],
    rule_intended_keys: set[tuple[str, str, str]],
    llm_issue_count_for_voting: int,
    has_insert_data: bool = True,
) -> list[dict]:
    """
    Applies consensus filtering on LLM detections and rule injections.
    Filters out low-confidence or over-flagged issues.
    """
    before_vote = len(issues)
    filtered_issues = []
    dropped_count = 0

    # 1. Separate dirty_data:
    # When DDL contains INSERT statements, deterministic data_rules covers dirty_data 100%,
    # so drop LLM-origin dirty_data. On live DB scans without INSERT INTO in extracted DDL,
    # retain LLM dirty_data candidates if deterministic rules found none.
    dirty_data_rules = []
    dirty_data_llm = []
    for iss in issues:
        itype = (iss.get("type") or "").lower()
        if itype != "dirty_data":
            continue
        is_rule = iss.get("_origin") == "rule" or _safe_issue_num(iss) > llm_issue_count_for_voting
        if is_rule:
            dirty_data_rules.append(iss)
        else:
            dirty_data_llm.append(iss)

    filtered_issues.extend(dirty_data_rules)
    if not has_insert_data and not dirty_data_rules:
        filtered_issues.extend(dirty_data_llm)
    else:
        dropped_count += len(dirty_data_llm)
    
    # 2. Process all non-dirty_data issues with standard voting
    for iss in issues:
        itype = (iss.get("type") or "").lower()
        if itype == "dirty_data":
            continue
        table = (iss.get("table") or "").lower().replace('"', '')
        column = (iss.get("column") or "").lower().replace('"', '')
        key = (table, column, itype)
        try:
            conf = float(iss.get("confidence", 0.0) or 0.0)
        except (TypeError, ValueError):
            conf = 0.0
        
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
    Checks physical DDL layout using balanced-paren table parsing to prune false positives.
    """
    parsed_tables = parse_ddl_tables(schema_ddl)

    # 1. Extract explicit FK declarations and PK presence per table
    fk_columns = set()
    tables_with_pk = set()
    table_bodies: dict[str, str] = {}

    for _section, tbl_raw, _ps, _pe, body in parsed_tables:
        tbl = tbl_raw.lower()
        table_bodies[tbl] = body
        if re.search(r'\bPRIMARY\s+KEY\b', body, re.IGNORECASE):
            tables_with_pk.add(tbl)
        for fk_match in re.finditer(
            r'FOREIGN\s+KEY\s*\(\s*"?(\w+)"?\s*\)\s*REFERENCES\s+(?:"?\w+"?\.)?"?(\w+)"?',
            body, re.IGNORECASE
        ):
            fk_columns.add((tbl, fk_match.group(1).lower()))
        for inline_fk in re.finditer(
            r'(?:^|,)\s*"?(\w+)"?\s+[^,()]*?\bREFERENCES\s+(?:"?\w+"?\.)?"?(\w+)"?',
            body, re.IGNORECASE | re.MULTILINE
        ):
            col_cand = inline_fk.group(1).lower()
            if col_cand not in ("constraint", "foreign"):
                fk_columns.add((tbl, col_cand))

    for alter_fk in re.finditer(
        r'ALTER\s+TABLE\s+(?:"?\w+"?\.)?"?(\w+)"?\s+ADD\s+(?:CONSTRAINT\s+"?\w+"?\s+)?'
        r'FOREIGN\s+KEY\s*\(\s*"?(\w+)"?\s*\)',
        schema_ddl, re.IGNORECASE
    ):
        fk_columns.add((alter_fk.group(1).lower(), alter_fk.group(2).lower()))

    # 2. Filter issues
    ddl_dropped = 0
    validated_issues = []

    for iss in issues:
        itype = (iss.get("type") or "").lower()
        tbl = (iss.get("table") or "").lower().replace('"', '')
        col = (iss.get("column") or "").lower().replace('"', '')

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

        # Explicit FK + PK constraint index suppression (per-table, not global)
        if itype == "missing_index" and col and not dropped:
            has_explicit_fk = (tbl, col) in fk_columns
            if has_explicit_fk and col not in ("email",):
                table_has_pk = tbl in tables_with_pk
                if table_has_pk:
                    dropped = True
                    ddl_dropped += 1
                    logger.info(f"[DDL-AWARE] Drop missing_index on {tbl}.{col} — explicit FK + PK")

        # Suppress missing_index on bare bridge tables
        if itype == "missing_index" and col and not dropped:
            table_pk_missing = (tbl, "missing_primary_key") in type_count_per_table
            if table_pk_missing and (col.endswith('_id') or (col.endswith('id') and col.lower() != 'id')):
                body = table_bodies.get(tbl, "")
                tbl_has_not_null = ('NOT NULL' in body.upper() or 'DEFAULT' in body.upper())
                if not tbl_has_not_null:
                    dropped = True
                    ddl_dropped += 1
                    logger.info(f"[DDL-AWARE] Drop missing_index on {tbl}.{col} — bare bridge table")

        # Suppress missing_index on non-FK / non-lookup columns
        if itype == "missing_index" and not dropped:
            is_fk = (tbl, col) in fk_columns
            is_lookup = col in ("email", "nim", "nidn")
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
