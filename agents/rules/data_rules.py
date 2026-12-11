import re
import logging
from agents.rules.parser import get_table_pk, parse_ddl_tables, split_top_level_commas
from agents.rules.sql_dialect import (
    build_update_where_pk_sql,
    dedup_unique_text,
    pk_lookup_expr,
    qualify,
    quote_ident,
)

logger = logging.getLogger("auditbot.agents.rules.data")


def check_dirty_data(
    schema_ddl: str,
    add_issue_fn,
    schema_name: str | None = None,
    dialect: str = "postgresql",
) -> list:
    # -------- Step 1: Build table schema info ----------
    table_not_null = {}
    table_fk_cols = {}
    table_pks = {}
    table_allowed_statuses = {}

    table_sections = parse_ddl_tables(schema_ddl)
    for section, table_name, paren_start, paren_end, col_body in table_sections:
        t_lower = table_name.lower()
        table_not_null[t_lower] = set()
        table_allowed_statuses[t_lower] = set()
        pk_detected = get_table_pk(schema_ddl, table_name)
        table_pks[t_lower] = pk_detected.lower() if pk_detected else "id"

        for entry in split_top_level_commas(col_body):
            chk_m = re.search(
                r'\bCHECK\s*\([\s\S]*?\bstatus\b[\s\S]*?\bIN\s*\(([^)]+)\)',
                entry, re.IGNORECASE
            )
            if chk_m:
                for lit in re.findall(r"'([^']+)'", chk_m.group(1)):
                    table_allowed_statuses[t_lower].add(lit.strip().lower())

        for line in col_body.split(','):
            line = line.strip()
            if not line or 'PRIMARY' in line.upper() or 'FOREIGN' in line.upper():
                continue
            parts = line.split()
            if len(parts) >= 2:
                cn = parts[0].strip('"').strip('`').lower()
                if cn == 'id' or cn == table_pks[t_lower]:
                    continue
                if 'NOT NULL' in line.upper():
                    table_not_null[t_lower].add(cn)
                if cn.endswith('_id') or (cn.endswith('id') and cn != 'id'):
                    table_fk_cols.setdefault(t_lower, set()).add(cn)

    # -------- Step 2: Parse INSERT statements ----------
    lines = schema_ddl.split('\n')
    inserts_found = []

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        m = re.match(r'INSERT\s+INTO\s+(?:"?\w+"?\.)?"?(\w+)"?\s*\(', line, re.IGNORECASE)
        if not m:
            i += 1
            continue
        tbl = m.group(1).lower()
        
        paren_start = line.find('(')
        depth = 0
        paren_end = -1
        for ci, ch in enumerate(line[paren_start:], start=paren_start):
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    paren_end = ci
                    break
        if paren_end == -1:
            i += 1
            continue
        cols_str = line[paren_start+1:paren_end]
        cols = [c.strip().strip('"').lower() for c in cols_str.split(',')]

        # Support both single-line INSERT ... VALUES (...); and multi-line VALUES blocks
        rest_of_line = line[paren_end + 1:].strip()
        vals_block_lines = []
        if rest_of_line:
            if ';' in rest_of_line:
                vals_block_lines.append(rest_of_line.split(';', 1)[0])
                i += 1
            else:
                vals_block_lines.append(rest_of_line)
                i += 1
                while i < len(lines) and ';' not in lines[i]:
                    vals_block_lines.append(lines[i])
                    i += 1
                if i < len(lines):
                    vals_block_lines.append(lines[i].split(';', 1)[0])
                i += 1
        else:
            i += 1
            while i < len(lines) and ';' not in lines[i]:
                vals_block_lines.append(lines[i])
                i += 1
            if i < len(lines):
                vals_block_lines.append(lines[i].split(';', 1)[0])
            i += 1

        full_vals_block = ' '.join(l.strip() for l in vals_block_lines if l.strip())
        full_vals_block = re.sub(r'^VALUES\s*', '', full_vals_block, flags=re.IGNORECASE).strip()
        if full_vals_block.startswith('(') and full_vals_block.endswith(')'):
            full_vals_block = full_vals_block[1:-1]

        rows = re.split(r'\)\s*,\s*\(', full_vals_block)
        parsed_rows = []
        for row_text in rows:
            row_text = row_text.strip().lstrip('(').rstrip(')').strip()
            if not row_text:
                continue
            vals = []
            cur = ''
            in_q = False
            for ch in row_text:
                if ch == "'":
                    in_q = not in_q
                    cur += ch
                elif ch == ',' and not in_q:
                    vals.append(cur.strip())
                    cur = ''
                else:
                    cur += ch
            if cur.strip():
                vals.append(cur.strip())
            parsed_rows.append(vals)

        if parsed_rows:
            inserts_found.append((tbl, cols, parsed_rows))

    # -------- Step 3: Build table_ids map ----------
    table_ids = {}
    for tbl, cols, rows in inserts_found:
        pk_col_name = table_pks.get(tbl, "id")
        id_col = -1
        for ci, c in enumerate(cols):
            if c == pk_col_name or (pk_col_name == "id" and c == "id"):
                id_col = ci
                break
        if id_col >= 0:
            table_ids[tbl] = set()
            for vals in rows:
                if id_col < len(vals):
                    table_ids[tbl].add(vals[id_col].strip("'").strip())
        else:
            table_ids[tbl] = set()

    # -------- Step 4: Run all dirty_data checks ----------
    FINANCIAL_COLS = {"salary", "amount", "balance", "price", "budget", "fee",
                      "total_amount", "monthlyprice", "totalamount"}

    for tbl, cols, rows in inserts_found:
        pk_col_name = table_pks.get(tbl, "id")
        id_idx = -1
        for ci, c in enumerate(cols):
            if c == pk_col_name:
                id_idx = ci
                break

        for ri, vals in enumerate(rows, 1):
            row_id_raw = vals[id_idx].strip() if id_idx >= 0 and id_idx < len(vals) else str(ri)
            row_id = row_id_raw.strip("'")
            pk_literal = row_id_raw if (row_id_raw.startswith("'") or row_id.isdigit()) else f"'{row_id}'"

            for ci, cname in enumerate(cols):
                if ci >= len(vals):
                    continue
                raw = vals[ci]
                val = raw.strip("'").strip()

                # (a) NULL in NOT NULL column
                if val.upper() == 'NULL' and cname in table_not_null.get(tbl, set()):
                    add_issue_fn(
                        table=tbl, column=cname,
                        issue_type="dirty_data", severity="high", confidence=1.0,
                        reason=f"Row {pk_col_name}={row_id} has NULL in NOT NULL column '{cname}'.",
                        impact="Schema constraint violation.",
                        fix=build_update_where_pk_sql(tbl, cname, "'Unknown'", pk_col_name, pk_literal, schema_name, dialect)
                    )

                # (b) Orphaned FK reference
                if cname in table_fk_cols.get(tbl, set()) and val.upper() != 'NULL':
                    if cname.endswith('_id'):
                        ref_base = cname[:-3]
                    elif cname.endswith('id') and cname != 'id':
                        ref_base = cname[:-2]
                    else:
                        ref_base = cname
                    for cand in [ref_base, ref_base + 's', ref_base + 'es',
                                  ref_base[:-1] + 'ies' if ref_base.endswith('y') else ref_base]:
                        if cand in table_ids and val not in table_ids[cand]:
                            cand_pk = table_pks.get(cand, "id")
                            add_issue_fn(
                                table=tbl, column=cname,
                                issue_type="dirty_data", severity="high", confidence=1.0,
                                reason=f"Row {pk_col_name}={row_id} references non-existent {cname}={val} (not in '{cand}').",
                                impact="Orphaned FK reference.",
                                fix=build_update_where_pk_sql(
                                    tbl,
                                    cname,
                                    pk_lookup_expr(cand, cand_pk, schema_name, dialect),
                                    pk_col_name,
                                    pk_literal,
                                    schema_name,
                                    dialect,
                                )
                            )
                            break

                # (c) Financial columns: non-numeric or negative
                if cname in FINANCIAL_COLS and val.upper() != 'NULL' and val:
                    try:
                        num = float(val)
                        if num < 0:
                            add_issue_fn(
                                table=tbl, column=cname,
                                issue_type="dirty_data", severity="high", confidence=1.0,
                                reason=f"Row {pk_col_name}={row_id} has negative value '{val}' in '{cname}'.",
                                impact="Invalid negative financial value.",
                                fix=build_update_where_pk_sql(tbl, cname, "'0'", pk_col_name, pk_literal, schema_name, dialect)
                            )
                    except ValueError:
                        add_issue_fn(
                            table=tbl, column=cname,
                            issue_type="dirty_data", severity="high", confidence=1.0,
                            reason=f"Row {pk_col_name}={row_id} has non-numeric value '{val}' in financial column '{cname}'.",
                            impact="Crashes during financial calculations.",
                            fix=build_update_where_pk_sql(tbl, cname, "'0'", pk_col_name, pk_literal, schema_name, dialect)
                        )

                # (d) Negative stock/quantity etc.
                if cname in ('stock', 'quantity', 'inventory', 'capacity', 'view_count', 'attempts', 'battery_percent', 'battery', 'gpa', 'credits', 'gradevalue') and val.upper() != 'NULL':
                    try:
                        n = float(val)
                        if n < 0:
                            add_issue_fn(
                                table=tbl, column=cname,
                                issue_type="dirty_data", severity="high", confidence=1.0,
                                reason=f"Row {pk_col_name}={row_id} has negative value '{val}' in '{cname}'.",
                                impact="Negative count is logically invalid.",
                                fix=build_update_where_pk_sql(tbl, cname, "0", pk_col_name, pk_literal, schema_name, dialect)
                            )
                        elif n == 0 and cname in ('quantity',):
                            add_issue_fn(
                                table=tbl, column=cname,
                                issue_type="dirty_data", severity="high", confidence=1.0,
                                reason=f"Row {pk_col_name}={row_id} has zero value in '{cname}'.",
                                impact="Zero quantity is invalid for order items.",
                                fix=build_update_where_pk_sql(tbl, cname, "1", pk_col_name, pk_literal, schema_name, dialect)
                            )
                    except ValueError:
                        pass

                # (e) NULL in critical columns
                if val.upper() == 'NULL' and cname in ('email', 'name', 'title', 'status', 'payment_method', 'fullname', 'nim', 'nip', 'dept_code', 'course_code'):
                    if cname not in table_not_null.get(tbl, set()):
                        add_issue_fn(
                            table=tbl, column=cname,
                            issue_type="dirty_data", severity="high", confidence=0.95,
                            reason=f"Row {pk_col_name}={row_id} has NULL in business-critical column '{cname}'.",
                            impact="Missing critical data causes application failures.",
                            fix=build_update_where_pk_sql(tbl, cname, "'Unknown'", pk_col_name, pk_literal, schema_name, dialect)
                        )

                # (f) Status validation
                if cname == 'status' and val.upper() != 'NULL':
                    valid_statuses = {
                        'active', 'inactive', 'pending', 'processing', 'shipped',
                        'delivered', 'cancelled', 'completed', 'failed', 'refunded',
                        'todo', 'in_progress', 'done', 'planning', 'on_hold',
                        'draft', 'published', 'suspended',
                        'open', 'closed', 'full', 'enrolled', 'dropped',
                        'withdrawn', 'graduated', 'expelled', 'on_leave',
                        'probation', 'alumni', 'archived',
                    } | table_allowed_statuses.get(tbl, set())
                    if val.lower() not in valid_statuses and not val.startswith('_'):
                        add_issue_fn(
                            table=tbl, column=cname,
                            issue_type="dirty_data", severity="high", confidence=0.95,
                            reason=f"Row {pk_col_name}={row_id} has invalid status value '{val}'.",
                            impact="Breaks business logic and workflow routing.",
                            fix=build_update_where_pk_sql(tbl, cname, "'pending'", pk_col_name, pk_literal, schema_name, dialect)
                        )

    # -------- Step 5: Duplicate emails check ----------
    reported_set = set()
    for tbl, cols, rows in inserts_found:
        pk_col_name = table_pks.get(tbl, "id")
        email_idx = -1
        id_idx = -1
        for ci, c in enumerate(cols):
            if c == 'email':
                email_idx = ci
            if c == pk_col_name:
                id_idx = ci
        if email_idx < 0:
            continue
        email_map = {}
        for vals in rows:
            if email_idx < len(vals):
                ev = vals[email_idx].strip("'").lower()
                iv = vals[id_idx].strip("'") if id_idx >= 0 and id_idx < len(vals) else ''
                if ev and ev != 'null':
                    email_map.setdefault(ev, []).append(iv)
        for em, ids in sorted(email_map.items()):
            if len(ids) >= 2:
                dup_key = (tbl, "dirty_data", "email", em)
                if dup_key not in reported_set:
                    reported_set.add(dup_key)
                    fix_sql = dedup_unique_text(
                        tbl,
                        "email",
                        schema=schema_name,
                        dialect=dialect,
                        pk_col=pk_col_name if id_idx >= 0 else None,
                    )
                    add_issue_fn(
                        table=tbl, column="email",
                        issue_type="dirty_data", severity="high", confidence=1.0,
                        reason=f"Duplicate email '{em}' for ids: {', '.join(ids)}.",
                        impact="Duplicate emails violate uniqueness.",
                        fix=fix_sql
                    )

    # -------- Step 6: Empty strings check ----------
    for tbl, cols, rows in inserts_found:
        pk_col_name = table_pks.get(tbl, "id")
        id_idx = -1
        for ci, c in enumerate(cols):
            if c == pk_col_name:
                id_idx = ci
                break
        q_tbl = qualify(tbl, schema_name, dialect)
        for ri, vals in enumerate(rows, 1):
            row_id_raw = vals[id_idx].strip() if id_idx >= 0 and id_idx < len(vals) else str(ri)
            row_id = row_id_raw.strip("'")
            pk_literal = row_id_raw if (row_id_raw.startswith("'") or row_id.isdigit()) else f"'{row_id}'"
            for ci, cname in enumerate(cols):
                if ci < len(vals):
                    rv = vals[ci]
                    if rv.startswith("'") and rv.endswith("'") and len(rv) == 2:
                        if cname not in ('id', pk_col_name, 'phone', 'address', 'notes', 'description'):
                            if id_idx >= 0:
                                fix_empty = build_update_where_pk_sql(
                                    tbl, cname, "'Unknown'", pk_col_name, pk_literal, schema_name, dialect
                                )
                            else:
                                q_col = quote_ident(cname, dialect)
                                fix_empty = f"UPDATE {q_tbl} SET {q_col} = 'Unknown' WHERE {q_col} = '';"
                            add_issue_fn(
                                table=tbl, column=cname,
                                issue_type="dirty_data", severity="medium", confidence=0.9,
                                reason=f"Row has empty string in column '{cname}'.",
                                impact="Empty string may indicate missing data.",
                                fix=fix_empty
                            )
    logger.info(f"[DIRTY-DATA] Completed dirty_data scan for {len(inserts_found)} tables")
    return inserts_found

