#!/usr/bin/env python3
"""
DB-Doctor 24-Hour Continuous Test Script
Runs every hour via cron. Tests:
1. Deterministic post-processing (no API cost)
2. Full LLM pipeline against SQLite test databases
Tracks accuracy metrics over time.
"""

import sys
import os
import json
import sqlite3
import time
import logging
from datetime import datetime
from pathlib import Path

# Setup paths
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT.parent))  # Parent of auditbot so 'import auditbot' works
sys.path.insert(0, str(PROJECT_ROOT))  # For 'import tests.*'
os.chdir(PROJECT_ROOT)

# Suppress noisy logs
logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s: %(message)s")
logger = logging.getLogger("test_24h")

# Test results file
RESULTS_FILE = PROJECT_ROOT / "tests" / "test_24h_results.json"
METRICS_FILE = PROJECT_ROOT / "tests" / "test_24h_metrics.json"

# Import test schemas
from tests.test_schemas import ALL_TEST_SCHEMAS
from tests.test_accuracy import run_deterministic_detection, calculate_metrics


def load_metrics() -> dict:
    """Load accumulated metrics from previous runs."""
    if METRICS_FILE.exists():
        with open(METRICS_FILE) as f:
            return json.load(f)
    return {"runs": [], "started_at": datetime.now().isoformat()}


def save_metrics(metrics: dict):
    """Save accumulated metrics."""
    with open(METRICS_FILE, "w") as f:
        json.dump(metrics, f, indent=2, default=str)


def run_deterministic_tests() -> dict:
    """Run deterministic post-processing tests on all schemas."""
    results = []
    total_tp = total_fp = total_fn = 0

    for test_case in ALL_TEST_SCHEMAS:
        ddl = test_case["ddl"]
        gt = test_case["ground_truth"]
        schema_name = gt["schema_name"]
        det_expected = gt.get("deterministic_must_catch", [])
        expected = det_expected if det_expected else gt["expected_issues"]

        detected = run_deterministic_detection(ddl)
        metrics = calculate_metrics(detected, expected)

        total_tp += metrics["true_positives"]
        total_fp += metrics["false_positives"]
        total_fn += metrics["false_negatives"]

        results.append({
            "schema": schema_name,
            "detected_count": len(detected),
            "expected_count": len(expected),
            "tp": metrics["true_positives"],
            "fp": metrics["false_positives"],
            "fn": metrics["false_negatives"],
            "precision": metrics["precision"],
            "recall": metrics["recall"],
            "f1": metrics["f1"],
            "missed": [f"{m['type']}:{m['table']}.{m.get('column','*')}" for m in metrics["missed"][:5]],
        })

    overall_p = total_tp / (total_tp + total_fp) if (total_tp + total_fp) > 0 else 0
    overall_r = total_tp / (total_tp + total_fn) if (total_tp + total_fn) > 0 else 0
    overall_f1 = 2 * overall_p * overall_r / (overall_p + overall_r) if (overall_p + overall_r) > 0 else 0

    return {
        "test_type": "deterministic",
        "overall": {
            "tp": total_tp, "fp": total_fp, "fn": total_fn,
            "precision": round(overall_p, 3),
            "recall": round(overall_r, 3),
            "f1": round(overall_f1, 3),
        },
        "per_schema": results,
    }


def run_llm_tests() -> dict:
    """Run LLM analyst directly against test DDL strings (no DB needed)."""
    try:
        from auditbot.agents.analyst import SchemaAnalystAgent
    except ImportError as e:
        return {"test_type": "llm", "error": f"Import failed: {e}", "schemas": []}

    analyst = SchemaAnalystAgent()
    results = []

    for test_case in ALL_TEST_SCHEMAS:
        ddl = test_case["ddl"]
        gt = test_case["ground_truth"]
        schema_name = gt["schema_name"]

        # Run LLM analyst directly on DDL (no database needed)
        start_time = time.time()
        try:
            issue_report = analyst.analyze(ddl, max_retries=2)
            duration = round(time.time() - start_time, 1)
            llm_issues = issue_report.get("issues", [])
            summary = issue_report.get("summary", {})

            # Compare against ground truth (full expected, not just deterministic)
            full_expected = gt["expected_issues"]
            metrics = calculate_metrics(llm_issues, full_expected)

            results.append({
                "schema": schema_name,
                "status": "ok",
                "duration_s": duration,
                "detected_count": len(llm_issues),
                "expected_count": len(full_expected),
                "tp": metrics["true_positives"],
                "fp": metrics["false_positives"],
                "fn": metrics["false_negatives"],
                "precision": metrics["precision"],
                "recall": metrics["recall"],
                "f1": metrics["f1"],
                "summary": summary,
                "missed": [f"{m['type']}:{m['table']}.{m.get('column','*')}" for m in metrics["missed"][:10]],
            })
            print(f"    {schema_name}: P={metrics['precision']:.1%} R={metrics['recall']:.1%} F1={metrics['f1']:.1%} ({duration}s)")

        except Exception as e:
            duration = round(time.time() - start_time, 1)
            results.append({
                "schema": schema_name,
                "status": "error",
                "error": str(e)[:200],
                "duration_s": duration,
            })
            print(f"    {schema_name}: ERROR: {str(e)[:100]}")

    # Calculate overall LLM metrics
    ok_results = [r for r in results if r.get("status") == "ok"]
    if ok_results:
        total_tp = sum(r["tp"] for r in ok_results)
        total_fp = sum(r["fp"] for r in ok_results)
        total_fn = sum(r["fn"] for r in ok_results)
        overall_p = total_tp / (total_tp + total_fp) if (total_tp + total_fp) > 0 else 0
        overall_r = total_tp / (total_tp + total_fn) if (total_tp + total_fn) > 0 else 0
        overall_f1 = 2 * overall_p * overall_r / (overall_p + overall_r) if (overall_p + overall_r) > 0 else 0
        overall = {
            "tp": total_tp, "fp": total_fp, "fn": total_fn,
            "precision": round(overall_p, 3),
            "recall": round(overall_r, 3),
            "f1": round(overall_f1, 3),
        }
    else:
        overall = {"error": "No successful LLM tests"}

    return {
        "test_type": "llm",
        "overall": overall,
        "schemas": results,
        "total_duration_s": sum(r.get("duration_s", 0) for r in results),
    }


def main():
    """Main test runner — called by cron every hour."""
    now = datetime.now()
    run_number = 1

    metrics = load_metrics()
    if metrics["runs"]:
        run_number = len(metrics["runs"]) + 1

    print(f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] Run #{run_number}")

    # Always run deterministic tests (free, instant)
    det_result = run_deterministic_tests()
    print(f"  Deterministic: P={det_result['overall']['precision']:.1%} R={det_result['overall']['recall']:.1%} F1={det_result['overall']['f1']:.1%}")

    # Run LLM tests (uses API quota — only run every 3rd hour to conserve)
    llm_result = None
    if run_number % 3 == 1:  # Run LLM on hours 1, 4, 7, 10, ...
        print(f"  Running LLM tests (API call)...")
        llm_result = run_llm_tests()
        if "error" not in llm_result.get("overall", {}):
            o = llm_result["overall"]
            print(f"  LLM Pipeline: P={o['precision']:.1%} R={o['recall']:.1%} F1={o['f1']:.1%}")
            print(f"  LLM Duration: {llm_result['total_duration_s']:.0f}s total")
        else:
            print(f"  LLM Error: {llm_result['overall'].get('error', 'unknown')}")
    else:
        print(f"  LLM tests skipped (run every 3rd hour to conserve API)")

    # Record this run
    run_record = {
        "run": run_number,
        "timestamp": now.isoformat(),
        "deterministic": det_result["overall"],
    }
    if llm_result:
        run_record["llm"] = llm_result.get("overall", {})
        run_record["llm_duration_s"] = llm_result.get("total_duration_s", 0)

    metrics["runs"].append(run_record)
    metrics["last_run"] = now.isoformat()
    metrics["total_runs"] = run_number

    # Check if 24 hours have passed
    started = datetime.fromisoformat(metrics["started_at"])
    hours_elapsed = (now - started).total_seconds() / 3600
    metrics["hours_elapsed"] = round(hours_elapsed, 1)

    if hours_elapsed >= 24:
        metrics["completed"] = True
        print(f"\n  24-HOUR TEST COMPLETE ({run_number} runs over {hours_elapsed:.1f}h)")
    else:
        print(f"  Hours elapsed: {hours_elapsed:.1f}/24")

    save_metrics(metrics)

    # Print summary
    if metrics["runs"]:
        det_f1s = [r["deterministic"]["f1"] for r in metrics["runs"]]
        print(f"  Avg Deterministic F1: {sum(det_f1s)/len(det_f1s):.1%} (over {len(det_f1s)} runs)")

        llm_runs = [r for r in metrics["runs"] if "llm" in r and "f1" in r.get("llm", {})]
        if llm_runs:
            llm_f1s = [r["llm"]["f1"] for r in llm_runs]
            print(f"  Avg LLM F1: {sum(llm_f1s)/len(llm_f1s):.1%} (over {len(llm_f1s)} runs)")

    return metrics


if __name__ == "__main__":
    main()
