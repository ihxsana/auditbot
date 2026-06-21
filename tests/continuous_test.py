#!/usr/bin/env python3
"""
DB-Doctor Continuous Testing & Optimization Script
Runs periodically via cron, tests accuracy, and tracks improvements.

Each run:
1. Runs accuracy test against all schemas
2. Compares with previous runs
3. Reports improvements/regressions
4. Saves metrics to history file
"""

import sys
import os
import json
import time
from datetime import datetime

# Setup paths
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)
sys.path.insert(0, os.path.dirname(PROJECT_DIR))
os.chdir(PROJECT_DIR)

# Suppress all logging except critical
import logging
logging.disable(logging.WARNING)

from tests.test_schemas import ALL_TEST_SCHEMAS
from auditbot.agents.analyst import SchemaAnalystAgent


def normalize(issue):
    return (
        issue.get("type", "").lower().strip(),
        issue.get("table", "").lower().strip(),
        (issue.get("column") or "").lower().strip(),
    )

def match(det, exp):
    d, e = normalize(det), normalize(exp)
    if d == e: return True
    if d[0] == e[0] and d[1] == e[1]:
        if not e[2] or not d[2]: return True
        if d[2].replace("_","") == e[2].replace("_",""): return True
    return False


def run():
    analyst = SchemaAnalystAgent()
    total_exp = total_tp = total_fp = total_fn = 0
    per_schema = []
    per_type = {}

    for tc in ALL_TEST_SCHEMAS:
        ddl = tc["ddl"]
        expected = tc["ground_truth"]["expected_issues"]
        name = tc["ground_truth"]["schema_name"]

        start = time.time()
        try:
            result = analyst.analyze(ddl)
            detected = result.get("issues", [])
        except Exception as e:
            detected = []
            print(f"  ERROR [{name}]: {e}")
        dur = time.time() - start

        matched_exp = set()
        fps = []
        for det in detected:
            best = -1
            for ei, exp in enumerate(expected):
                if ei in matched_exp: continue
                if match(det, exp):
                    best = ei
                    break
            if best >= 0:
                matched_exp.add(best)
            else:
                fps.append(det)
        fns = [exp for ei, exp in enumerate(expected) if ei not in matched_exp]

        tp = len(matched_exp)
        fp, fn = len(fps), len(fns)
        prec = tp / max(tp + fp, 1)
        rec = tp / max(tp + fn, 1)
        f1 = 2 * prec * rec / max(prec + rec, 0.001)

        total_exp += len(expected)
        total_tp += tp
        total_fp += fp
        total_fn += fn

        for det in detected:
            t = det.get("type", "?")
            if t not in per_type: per_type[t] = {"tp": 0, "fp": 0, "fn": 0}
            per_type[t]["tp" if det not in fps else "fp"] += 1
        for exp in fns:
            t = exp.get("type", "?")
            if t not in per_type: per_type[t] = {"tp": 0, "fp": 0, "fn": 0}
            per_type[t]["fn"] += 1

        per_schema.append({
            "schema": name, "expected": len(expected), "detected": len(detected),
            "tp": tp, "fp": fp, "fn": fn,
            "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3),
            "duration_s": round(dur, 1)
        })

        print(f"  {name:<15} TP:{tp:>3} FP:{fp:>2} FN:{fn:>2} P:{prec:.0%} R:{rec:.0%} F1:{f1:.0%} ({dur:.0f}s)")

    op = total_tp / max(total_tp + total_fp, 1)
    or_ = total_tp / max(total_tp + total_fn, 1)
    of1 = 2 * op * or_ / max(op + or_, 0.001)

    return {
        "timestamp": datetime.now().isoformat(),
        "run_duration_s": sum(s["duration_s"] for s in per_schema),
        "overall": {
            "expected": total_exp, "tp": total_tp, "fp": total_fp, "fn": total_fn,
            "precision": round(op, 3), "recall": round(or_, 3), "f1": round(of1, 3)
        },
        "per_schema": per_schema,
        "per_type": per_type,
    }


if __name__ == "__main__":
    results = run()

    # Load history
    history_path = os.path.join(PROJECT_DIR, "tests", "accuracy_history.json")
    history = []
    if os.path.exists(history_path):
        try:
            with open(history_path) as f:
                history = json.load(f)
        except Exception:
            pass

    # Compare with previous
    if history:
        prev = history[-1]
        pf1 = prev["overall"]["f1"]
        cf1 = results["overall"]["f1"]
        delta = cf1 - pf1
        direction = "UP" if delta > 0 else ("DOWN" if delta < 0 else "SAME")
        print(f"\n  Run #{len(history)+1}: F1={cf1:.1%} (prev: {pf1:.1%}, {direction} {abs(delta):.1%})")
    else:
        print(f"\n  Run #1 (baseline): F1={results['overall']['f1']:.1%}")

    history.append(results)
    with open(history_path, "w") as f:
        json.dump(history, f, indent=2)

    # Print summary
    o = results["overall"]
    print(f"\n{'='*50}")
    print(f"  AUDITBOT ACCURACY RUN #{len(history)}")
    print(f"  {results['timestamp']}")
    print(f"{'='*50}")
    print(f"  Precision: {o['precision']:.1%}")
    print(f"  Recall:    {o['recall']:.1%}")
    print(f"  F1 Score:  {o['f1']:.1%}")
    print(f"  TP:{o['tp']} FP:{o['fp']} FN:{o['fn']} / {o['expected']} expected")
    print(f"  Duration:  {results['run_duration_s']:.0f}s")
    print(f"{'='*50}")

    # Per type
    print(f"\n  Per-type:")
    for t in sorted(results["per_type"]):
        s = results["per_type"][t]
        p = s["tp"] / max(s["tp"]+s["fp"],1)
        r = s["tp"] / max(s["tp"]+s["fn"],1)
        f = 2*p*r/max(p+r,0.001)
        print(f"    {t:<28} P:{p:.0%} R:{r:.0%} F1:{f:.0%}")

    # If improvement trend over last 3 runs
    if len(history) >= 3:
        last3 = [h["overall"]["f1"] for h in history[-3:]]
        if all(last3[i] <= last3[i+1] for i in range(len(last3)-1)):
            print(f"\n  📈 TREND: F1 improving over last 3 runs: {[f'{x:.1%}' for x in last3]}")
        elif all(last3[i] >= last3[i+1] for i in range(len(last3)-1)):
            print(f"\n  📉 TREND: F1 declining over last 3 runs: {[f'{x:.1%}' for x in last3]}")
