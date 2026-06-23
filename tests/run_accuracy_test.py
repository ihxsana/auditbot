#!/usr/bin/env python3
"""
DB-Doctor Accuracy Test Runner v2
Runs SchemaAnalystAgent against test schemas and measures detection accuracy.

Usage:
    python3 tests/run_accuracy_test.py [--no-llm] [--schema SCHEMA_NAME] [--verbose]
"""

import sys
import os
import json
import time
import argparse
import logging
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_schemas import ALL_TEST_SCHEMAS
from auditbot.agents.analyst import SchemaAnalystAgent

logging.basicConfig(level=logging.WARNING, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")


def normalize(issue: dict) -> tuple:
    """Normalize for comparison."""
    return (
        issue.get("type", "").lower().strip(),
        issue.get("table", "").lower().strip(),
        (issue.get("column") or "").lower().strip(),
    )


def match(detected: dict, expected: dict) -> bool:
    d = normalize(detected)
    e = normalize(expected)
    if d == e:
        return True
    # Type + table match, column flexible
    if d[0] == e[0] and d[1] == e[1]:
        if not e[2] or not d[2]:
            return True
        if d[2].replace("_", "") == e[2].replace("_", ""):
            return True
    # Special: dirty_data on email column accepts both duplicate and empty string as TP
    if d[0] == "dirty_data" and e[0] == "dirty_data" and d[1] == e[1]:
        if (d[2] == "email" and e[2] == "email") or (not d[2] and not e[2]):
            return True
    return False


def run_tests(test_schemas: list, use_llm: bool = True, verbose: bool = False) -> dict:
    analyst = SchemaAnalystAgent()
    all_results = []
    total_exp = total_det = total_tp = total_fp = total_fn = 0
    type_stats = {}

    for tc in test_schemas:
        ddl = tc["ddl"]
        expected = tc["ground_truth"]["expected_issues"]
        schema_name = tc["ground_truth"]["schema_name"]

        print(f"\n{'='*60}")
        print(f"Testing: {schema_name.upper()}  (expected: {len(expected)})")
        print(f"{'='*60}")

        start = time.time()
        try:
            if use_llm:
                result = analyst.analyze(ddl)
            else:
                result = {"issues": [], "summary": {"total": 0, "high": 0, "medium": 0, "low": 0}}
                result = analyst._post_process_issues(result, ddl)
            detected = result.get("issues", [])
        except Exception as e:
            print(f"  ERROR: {e}")
            detected = []

        dur = time.time() - start

        # Match
        matched_exp = set()
        fps, fns = [], []
        for di, det in enumerate(detected):
            best = -1
            for ei, exp in enumerate(expected):
                if ei in matched_exp:
                    continue
                if match(det, exp):
                    best = ei
                    break
            if best >= 0:
                matched_exp.add(best)
            else:
                fps.append(det)
        for ei, exp in enumerate(expected):
            if ei not in matched_exp:
                fns.append(exp)

        tp = len(matched_exp)
        fp = len(fps)
        fn = len(fns)
        prec = tp / max(tp + fp, 1)
        rec = tp / max(tp + fn, 1)
        f1 = 2 * prec * rec / max(prec + rec, 0.001)

        total_exp += len(expected)
        total_det += len(detected)
        total_tp += tp
        total_fp += fp
        total_fn += fn

        for det in detected:
            t = det.get("type", "?")
            if t not in type_stats:
                type_stats[t] = {"tp": 0, "fp": 0, "fn": 0}
            if det in fps:
                type_stats[t]["fp"] += 1
            else:
                type_stats[t]["tp"] += 1
        for exp in fns:
            t = exp.get("type", "?")
            if t not in type_stats:
                type_stats[t] = {"tp": 0, "fp": 0, "fn": 0}
            type_stats[t]["fn"] += 1

        print(f"  Detected: {len(detected)} | TP:{tp} FP:{fp} FN:{fn} | P:{prec:.0%} R:{rec:.0%} F1:{f1:.0%} | {dur:.0f}s")

        if verbose:
            if fps:
                print(f"  FP ({fp}):")
                for x in fps[:8]:
                    print(f"    + {x.get('type'):<25} {x.get('table')}.{x.get('column')}")
            if fns:
                print(f"  FN ({fn}):")
                for x in fns[:8]:
                    print(f"    - {x.get('type'):<25} {x.get('table')}.{x.get('column')}")

        all_results.append({
            "schema": schema_name, "expected": len(expected), "detected": len(detected),
            "tp": tp, "fp": fp, "fn": fn,
            "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3),
            "duration_s": round(dur, 1)
        })

    # Overall
    op = total_tp / max(total_tp + total_fp, 1)
    or_ = total_tp / max(total_tp + total_fn, 1)
    of1 = 2 * op * or_ / max(op + or_, 0.001)

    print(f"\n{'='*60}")
    print(f"OVERALL: P:{op:.1%} R:{or_:.1%} F1:{of1:.1%}  ({total_tp}TP {total_fp}FP {total_fn}FN / {total_exp} expected)")
    print(f"{'='*60}")
    print(f"  {'Type':<30} {'TP':>4} {'FP':>4} {'FN':>4} {'P':>5} {'R':>5} {'F1':>5}")
    for t in sorted(type_stats):
        s = type_stats[t]
        p = s["tp"] / max(s["tp"] + s["fp"], 1)
        r = s["tp"] / max(s["tp"] + s["fn"], 1)
        f = 2 * p * r / max(p + r, 0.001)
        print(f"  {t:<30} {s['tp']:>4} {s['fp']:>4} {s['fn']:>4} {p:>4.0%} {r:>4.0%} {f:>4.0%}")

    results = {
        "timestamp": datetime.now().isoformat(),
        "model": os.getenv("OPENROUTER_MODEL", "unknown"),
        "overall": {"expected": total_exp, "detected": total_det, "tp": total_tp, "fp": total_fp, "fn": total_fn,
                    "precision": round(op, 3), "recall": round(or_, 3), "f1": round(of1, 3)},
        "per_schema": all_results,
        "per_type": type_stats,
    }

    # Save
    path = "tests/accuracy_results.json"
    history = []
    if os.path.exists(path):
        try:
            with open(path) as f:
                history = json.load(f)
        except Exception:
            pass
    history.append(results)
    with open(path, "w") as f:
        json.dump(history, f, indent=2)
    print(f"\n  Saved to {path} (run #{len(history)})")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument("--schema", type=str)
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    schemas = ALL_TEST_SCHEMAS
    if args.schema:
        schemas = [s for s in schemas if s["ground_truth"]["schema_name"] == args.schema]
        if not schemas:
            print(f"Schema '{args.schema}' not found"); sys.exit(1)

    run_tests(schemas, use_llm=not args.no_llm, verbose=args.verbose)
