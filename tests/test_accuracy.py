#!/usr/bin/env python3
"""
DB-Doctor Accuracy Test Runner
Tests the deterministic post-processing pipeline against ground truth schemas.
Measures: precision, recall, F1 per issue type and overall.
"""

import sys
import os
import json
import re
import logging
from datetime import datetime
from collections import defaultdict

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_schemas import ALL_TEST_SCHEMAS

# Configure logging
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s"
)

# ═══════════════════════════════════════════════════════════
# DETERMINISTIC POST-PROCESSING (extracted from analyst.py)
# This runs WITHOUT LLM — pure regex + rules
# ═══════════════════════════════════════════════════════════

def run_deterministic_detection(schema_ddl: str) -> list:
    """
    Run ONLY the deterministic post-processing from analyst.py.
    Returns list of detected issues (dict with type, table, column).
    This is the exact same logic as SchemaAnalystAgent._post_process_issues()
    but standalone (no LLM call needed).
    """
    issues = []
    existing_keys = set()
    existing_col_types = set()
    next_id = 1

    def _add_issue(table, column, issue_type, severity, confidence, reason, impact, fix):
        nonlocal next_id
        key = (table, column, issue_type)
        col_type_key = (column, issue_type)
        if issue_type == "naming_violation" and col_type_key in existing_col_types:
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

    # ── 1. DETECT camelCase NAMING VIOLATIONS ──
    table_sections_1 = re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE)
    for section in table_sections_1:
        table_header = re.match(
            r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(',
            section.strip(), re.IGNORECASE
        )
        if not table_header:
            continue
        table_name = table_header.group(1)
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
        for col_match in re.finditer(
            r'[\s,]([a-zA-Z_]\w*)\s+(?:SERIAL|INT|INTEGER|VARCHAR|TEXT|BOOLEAN|FLOAT|TIMESTAMP|DATE|NUMERIC|DECIMAL)',
            col_body, re.IGNORECASE
        ):
            col_name = col_match.group(1)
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
        # Additional common flatcase identifiers
        "authorid": "author_id",
        "postid": "post_id",
        "commentid": "comment_id",
        "tagid": "tag_id",
        "likeid": "like_id",
        "warehouseid": "warehouse_id",
        "supplierid": "supplier_id",
        "inventoryid": "inventory_id",
        "poid": "po_id",
        "companyname": "company_name",
        "contactemail": "contact_email",
        "productname": "product_name",
        "orderdate": "order_date",
        "totalcost": "total_cost",
        "unitcost": "unit_cost",
        "expecteddelivery": "expected_delivery",
        "actualdelivery": "actual_delivery",
        "quantityordered": "quantity_ordered",
        "quantityreceived": "quantity_received",
        "reorderlevel": "reorder_level",
        "lastrestocked": "last_restocked",
        "fromwarehouseid": "from_warehouse_id",
        "towarehouseid": "to_warehouse_id",
        "movementtype": "movement_type",
        "movedat": "moved_at",
        "movedby": "moved_by",
        "createdat": "created_at",
        "updatedat": "updated_at",
        "publishedat": "published_at",
        "viewcount": "view_count",
        "isactive": "is_active",
        "isapproved": "is_approved",
        "parentid": "parent_id",
        # New entries — expanded coverage
        "tenantid": "tenant_id",
        "planname": "plan_name",
        "monthlyprice": "monthly_price",
        "startdate": "start_date",
        "enddate": "end_date",
        "paymentmethod": "payment_method",
        "ipaddress": "ip_address",
        "invoicedate": "invoice_date",
        "duedate": "due_date",
        "expecteddate": "expected_date",
        "displayname": "display_name",
        "profilepic": "profile_pic",
        "isverified": "is_verified",
        "followercount": "follower_count",
        "likecount": "like_count",
        "commentcount": "comment_count",
        "isdeleted": "is_deleted",
        "mediaurl": "media_url",
        "usagecount": "usage_count",
        "tagname": "tag_name",
        "followerid": "follower_id",
        "followingid": "following_id",
        "subscriptionid": "subscription_id",
        "departmentid": "department_id",
        "appointmentid": "appointment_id",
    }

    table_sections = re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE)
    for section in table_sections:
        table_header = re.match(
            r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(',
            section.strip(), re.IGNORECASE
        )
        if not table_header:
            continue
        table_name = table_header.group(1)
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
        for col_match in re.finditer(
            r'[\s,]([a-z_]\w*)\s+(?:SERIAL|INT|INTEGER|VARCHAR|TEXT|BOOLEAN|FLOAT|TIMESTAMP|DATE|NUMERIC|DECIMAL|DOUBLE|BIGINT|SMALLINT|CHARACTER)',
            col_body, re.IGNORECASE
        ):
            col_name = col_match.group(1).lower().strip()
            if col_name in FLATCASE_MAP:
                snake_name = FLATCASE_MAP[col_name]
                _add_issue(
                    table=table_name, column=col_name,
                    issue_type="naming_violation", severity="low", confidence=1.0,
                    reason=f"Column '{col_name}' appears to be flatcase. Should be '{snake_name}'.",
                    impact="Inconsistent naming convention.",
                    fix=f"ALTER TABLE public.{table_name} RENAME COLUMN {col_name} TO {snake_name};"
                )

    # ── 2. DETECT DUPLICATE INDEXES ──
    index_pattern = re.compile(
        r'CREATE\s+INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\s+ON\s+(?:\w+\.)?(\w+)\s*\(([^)]+)\)',
        re.IGNORECASE
    )
    index_map = {}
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
            dup_name = idx_names[-1]
            _add_issue(
                table=idx_table, column=idx_cols,
                issue_type="duplicate_index", severity="medium", confidence=1.0,
                reason=f"Duplicate indexes on {idx_table}({idx_cols}): {', '.join(idx_names)}.",
                impact="Wastes storage, slows writes.",
                fix=f"DROP INDEX IF EXISTS {dup_name};"
            )

    # ── 3. DETECT MISSING INDEX ON EMAIL ──
    table_sections_3 = re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE)
    for section in table_sections_3:
        table_header = re.match(
            r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(',
            section.strip(), re.IGNORECASE
        )
        if not table_header:
            continue
        table_name = table_header.group(1)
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
        if re.search(r'\bemail\b\s+(?:VARCHAR|TEXT|CHARACTER)', col_body, re.IGNORECASE):
            has_email_index = bool(re.search(
                rf'CREATE\s+INDEX\s+.*?\bON\s+(?:\w+\.)?{re.escape(table_name)}\s*\(\s*email\s*\)',
                schema_ddl, re.IGNORECASE
            ))
            if not has_email_index:
                _add_issue(
                    table=table_name, column="email",
                    issue_type="missing_index", severity="high", confidence=0.95,
                    reason=f"Column 'email' in '{table_name}' lacks an index.",
                    impact="Slow performance on login/search queries.",
                    fix=f"CREATE INDEX idx_{table_name}_email ON public.{table_name}(email);"
                )

    # ── 4. DETECT STATUS COLUMNS MISSING NOT NULL ──
    MUST_NOT_NULL_COLUMNS = {"status", "payment_method", "paymentmethod", "payment_status", "paymentstatus", "order_status", "orderstatus", "quantity"}
    table_sections_4 = re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE)
    for section in table_sections_4:
        table_header = re.match(
            r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(',
            section.strip(), re.IGNORECASE
        )
        if not table_header:
            continue
        table_name = table_header.group(1)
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
        for col_name in MUST_NOT_NULL_COLUMNS:
            col_def_match = re.search(
                rf'\b{re.escape(col_name)}\b\s+(?:VARCHAR|TEXT|CHARACTER|INTEGER|INT)',
                col_body, re.IGNORECASE
            )
            if col_def_match:
                has_not_null = bool(re.search(
                    rf'\b{re.escape(col_name)}\b\s+\S+.*?\bNOT\s+NULL\b',
                    col_body, re.IGNORECASE
                ))
                if not has_not_null:
                    _add_issue(
                        table=table_name, column=col_name,
                        issue_type="missing_not_null", severity="medium", confidence=0.9,
                        reason=f"Column '{col_name}' is business-critical, should NOT NULL.",
                        impact=f"Allows records with undefined {col_name}.",
                        fix=f"ALTER TABLE public.{table_name} ALTER COLUMN {col_name} SET NOT NULL;"
                    )

    # ── 5. DETECT MISSING CHECK CONSTRAINTS ──
    MUST_CHECK_POSITIVE = {
        "amount": ("> 0", "must be positive"),
        "price": ("> 0", "must be positive"),
        "unit_price": ("> 0", "must be positive"),
        "total_amount": ("> 0", "must be positive"),
        "quantity": ("> 0", "must be positive"),
        "stock": (">= 0", "cannot be negative"),
        "balance": (">= 0", "cannot be negative"),
        # New entries — expanded coverage (snake_case keys since PG lowercases)
        "likecount": (">= 0", "cannot be negative"),
        "commentcount": (">= 0", "cannot be negative"),
        "followercount": (">= 0", "cannot be negative"),
        "usagecount": (">= 0", "cannot be negative"),
        "monthlyprice": ("> 0", "must be positive"),
        "fee": (">= 0", "cannot be negative"),
        "unitcost": ("> 0", "must be positive"),
        "rating": (">= 0", "cannot be negative"),
    }
    MUST_CHECK_ENUM = {"status", "payment_method"}

    table_sections_5 = re.split(r'(?=CREATE\s+TABLE\s)', schema_ddl, flags=re.IGNORECASE)
    for section in table_sections_5:
        table_header = re.match(
            r'CREATE\s+TABLE\s+(?:\w+\.)?(\w+)\s*\(',
            section.strip(), re.IGNORECASE
        )
        if not table_header:
            continue
        table_name = table_header.group(1)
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

        # 5a. Numeric columns
        for col_name, (op, desc) in MUST_CHECK_POSITIVE.items():
            col_exists = re.search(
                rf'\b{re.escape(col_name)}\b\s+(?:INTEGER|INT|NUMERIC|DECIMAL|FLOAT|DOUBLE|BIGINT|SMALLINT|REAL|VARCHAR|TEXT)',
                col_body, re.IGNORECASE
            )
            if col_exists:
                has_check = bool(re.search(
                    rf'CHECK\s*\(\s*{re.escape(col_name)}\s*(?:>|>=)',
                    col_body, re.IGNORECASE
                ))
                if not has_check:
                    _add_issue(
                        table=table_name, column=col_name,
                        issue_type="missing_check", severity="medium", confidence=0.9,
                        reason=f"Column '{col_name}' {desc} but has no CHECK.",
                        impact=f"Allows invalid {col_name} values.",
                        fix=f"ALTER TABLE public.{table_name} ADD CONSTRAINT chk_{table_name}_{col_name} CHECK ({col_name} {op});"
                    )

        # 5b. Status/enum columns
        for col_name in MUST_CHECK_ENUM:
            col_exists = re.search(
                rf'\b{re.escape(col_name)}\b\s+(?:VARCHAR|TEXT|CHARACTER)',
                col_body, re.IGNORECASE
            )
            if col_exists:
                has_check = bool(re.search(
                    rf'CHECK\s*\(\s*{re.escape(col_name)}\s+IN\s*\(',
                    col_body, re.IGNORECASE
                ))
                if not has_check:
                    if col_name == "status":
                        if "payment" in table_name.lower():
                            valid_vals = "'pending', 'completed', 'failed', 'refunded'"
                        elif "order" in table_name.lower():
                            valid_vals = "'pending', 'processing', 'shipped', 'delivered', 'cancelled'"
                        else:
                            valid_vals = "'active', 'inactive'"
                    elif col_name == "payment_method":
                        valid_vals = "'credit_card', 'bank_transfer', 'e_wallet', 'cash'"
                    else:
                        valid_vals = "'unknown'"
                    _add_issue(
                        table=table_name, column=col_name,
                        issue_type="missing_check", severity="medium", confidence=0.85,
                        reason=f"Column '{col_name}' needs CHECK constraint.",
                        impact=f"Allows invalid '{col_name}' values.",
                        fix=f"ALTER TABLE public.{table_name} ADD CONSTRAINT chk_{table_name}_{col_name} CHECK ({col_name} IN ({valid_vals}));"
                    )

    return issues


# ═══════════════════════════════════════════════════════════
# ACCURACY MEASUREMENT
# ═══════════════════════════════════════════════════════════

def match_issue(detected: dict, expected: dict) -> bool:
    """Check if a detected issue matches an expected issue."""
    if detected.get("type") != expected.get("type"):
        return False
    if detected.get("table", "").lower() != expected.get("table", "").lower():
        return False
    # Column match: if expected has column, detected must match
    exp_col = expected.get("column")
    det_col = detected.get("column")
    if exp_col is not None:
        if det_col is None:
            return False
        if exp_col.lower() != det_col.lower():
            return False
    return True


def calculate_metrics(detected: list, expected: list) -> dict:
    """Calculate precision, recall, F1 for a schema test."""
    matched_expected = set()
    matched_detected = set()
    false_positives = 0

    for i, det in enumerate(detected):
        found_match = False
        for j, exp in enumerate(expected):
            if j in matched_expected:
                continue
            if match_issue(det, exp):
                matched_expected.add(j)
                matched_detected.add(i)
                found_match = True
                break
        if not found_match:
            false_positives += 1

    true_positives = len(matched_expected)
    false_negatives = len(expected) - true_positives

    precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0
    recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

    # Track which expected issues were missed
    missed = []
    for j, exp in enumerate(expected):
        if j not in matched_expected:
            missed.append(exp)

    # Track which detected issues are false positives
    fp_details = []
    for i, det in enumerate(detected):
        if i not in matched_detected:
            fp_details.append(det)

    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "missed": missed,
        "false_positive_details": fp_details,
    }


def run_tests():
    """Run all schema tests and produce accuracy report."""
    print("=" * 70)
    print("  DB-Doctor Accuracy Test Suite")
    print(f"  Run: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print()

    all_metrics = []
    total_tp = 0
    total_fp = 0
    total_fn = 0
    all_missed = defaultdict(list)

    for test_case in ALL_TEST_SCHEMAS:
        ddl = test_case["ddl"]
        gt = test_case["ground_truth"]
        schema_name = gt["schema_name"]
        expected = gt["expected_issues"]
        det_expected = gt.get("deterministic_must_catch", [])
        max_fp = gt.get("max_false_positives", 999)

        # Run deterministic detection
        detected = run_deterministic_detection(ddl)

        # Evaluate against deterministic expectations
        if det_expected:
            metrics = calculate_metrics(detected, det_expected)
        else:
            # For clean schema, just count false positives
            metrics = calculate_metrics(detected, expected)

        all_metrics.append({"schema": schema_name, "metrics": metrics})
        total_tp += metrics["true_positives"]
        total_fp += metrics["false_positives"]
        total_fn += metrics["false_negatives"]

        # Print per-schema results
        status = "PASS" if metrics["recall"] >= 0.7 else "NEEDS WORK"
        if schema_name == "clean":
            status = "PASS" if metrics["false_positives"] <= max_fp else "TOO MANY FP"

        print(f"┌─ Schema: {schema_name.upper()} [{status}]")
        print(f"│  Detected: {len(detected)} issues")
        print(f"│  Expected: {len(det_expected or expected)} deterministic issues")
        print(f"│  TP={metrics['true_positives']}  FP={metrics['false_positives']}  FN={metrics['false_negatives']}")
        print(f"│  Precision={metrics['precision']:.1%}  Recall={metrics['recall']:.1%}  F1={metrics['f1']:.1%}")

        if metrics["missed"]:
            print(f"│")
            print(f"│  MISSED ({len(metrics['missed'])}):")
            for m in metrics["missed"][:10]:  # Show max 10
                print(f"│    - {m['type']:25s} {m['table']}.{m.get('column', '*')}")
                if len(all_missed[m['type']]) < 5:
                    all_missed[m['type']].append(f"{m['table']}.{m.get('column', '*')}")

        if metrics["false_positive_details"]:
            print(f"│")
            print(f"│  FALSE POSITIVES ({len(metrics['false_positive_details'])}):")
            for fp in metrics["false_positive_details"][:5]:
                print(f"│    - {fp.get('type', '?'):25s} {fp.get('table', '?')}.{fp.get('column', '*')}")

        print(f"└{'─' * 60}")
        print()

    # Overall summary
    overall_precision = total_tp / (total_tp + total_fp) if (total_tp + total_fp) > 0 else 0
    overall_recall = total_tp / (total_tp + total_fn) if (total_tp + total_fn) > 0 else 0
    overall_f1 = 2 * overall_precision * overall_recall / (overall_precision + overall_recall) if (overall_precision + overall_recall) > 0 else 0

    print("=" * 70)
    print("  OVERALL RESULTS")
    print("=" * 70)
    print(f"  Total TP={total_tp}  FP={total_fp}  FN={total_fn}")
    print(f"  Precision: {overall_precision:.1%}")
    print(f"  Recall:    {overall_recall:.1%}")
    print(f"  F1 Score:  {overall_f1:.1%}")
    print()

    if all_missed:
        print("  MOST MISSED ISSUE TYPES:")
        for issue_type, examples in sorted(all_missed.items(), key=lambda x: -len(x[1])):
            print(f"    - {issue_type}: {len(examples)}+ misses (e.g. {', '.join(examples[:3])})")
        print()

    # Save results to JSON
    results_path = os.path.join(os.path.dirname(__file__), "test_results.json")
    results_data = {
        "run_at": datetime.now().isoformat(),
        "overall": {
            "true_positives": total_tp,
            "false_positives": total_fp,
            "false_negatives": total_fn,
            "precision": round(overall_precision, 3),
            "recall": round(overall_recall, 3),
            "f1": round(overall_f1, 3),
        },
        "per_schema": all_metrics,
        "missed_types": {k: v for k, v in all_missed.items()},
    }
    with open(results_path, "w") as f:
        json.dump(results_data, f, indent=2, default=str)
    print(f"  Results saved to: {results_path}")

    return results_data


if __name__ == "__main__":
    results = run_tests()
