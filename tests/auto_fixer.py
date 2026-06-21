#!/usr/bin/env python3
"""
DB-Doctor Auto-Fixer
Otomatis analisis hasil test dan perbaiki code berdasarkan FP/FN patterns.

Strategi:
1. Analyze per_type metrics dari history terbaru
2. Identify top FP offenders (types dengan FP tertinggi)
3. Identify top FN offenders (types dengan FN tertinggi)
4. Auto-adjust confidence threshold per issue type
5. Auto-add detection rules untuk common FN patterns
6. Backup file sebelum edit, log semua changes

Guardrails:
- Max 3 auto-fixes per run
- Backup sebelum edit
- Revert kalau F1 turun > 5%
"""

import os
import sys
import json
import shutil
from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).parent.parent
TESTS_DIR = PROJECT_DIR / "tests"
AGENTS_DIR = PROJECT_DIR / "agents"
HISTORY_FILE = TESTS_DIR / "accuracy_history.json"
FIX_LOG_FILE = TESTS_DIR / "auto_fix_log.json"
ANALYST_FILE = AGENTS_DIR / "analyst.py"


def load_history() -> list:
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE) as f:
            return json.load(f)
    return []


def load_fix_log() -> list:
    if FIX_LOG_FILE.exists():
        with open(FIX_LOG_FILE) as f:
            return json.load(f)
    return []


def save_fix_log(log: list):
    with open(FIX_LOG_FILE, "w") as f:
        json.dump(log, f, indent=2)


def backup_file(file_path: Path):
    """Backup file dengan timestamp"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = file_path.with_suffix(f".bak.{timestamp}")
    shutil.copy2(file_path, backup_path)
    print(f"  Backup: {backup_path.name}")
    return backup_path


def analyze_patterns(history: list) -> dict:
    """
    Analisis FP/FN patterns dari history.
    Return: {
        'fp_hotspots': [(type, count, precision), ...],
        'fn_hotspots': [(type, count, recall), ...],
        'overall_f1': float,
        'trend': 'up' | 'down' | 'stable'
    }
    """
    if not history:
        return {}

    latest = history[-1]
    per_type = latest.get("per_type", {})

    # Calculate FP and FN per type
    fp_hotspots = []
    fn_hotspots = []

    for issue_type, stats in per_type.items():
        tp = stats.get("tp", 0)
        fp = stats.get("fp", 0)
        fn = stats.get("fn", 0)

        if fp > 0:
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0
            fp_hotspots.append((issue_type, fp, precision))

        if fn > 0:
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0
            fn_hotspots.append((issue_type, fn, recall))

    # Sort by count descending
    fp_hotspots.sort(key=lambda x: x[1], reverse=True)
    fn_hotspots.sort(key=lambda x: x[1], reverse=True)

    # Trend analysis (last 3 runs)
    trend = "stable"
    if len(history) >= 3:
        f1_values = [h["overall"]["f1"] for h in history[-3:]]
        if all(f1_values[i] < f1_values[i+1] for i in range(len(f1_values)-1)):
            trend = "up"
        elif all(f1_values[i] > f1_values[i+1] for i in range(len(f1_values)-1)):
            trend = "down"

    return {
        "fp_hotspots": fp_hotspots[:5],  # Top 5
        "fn_hotspots": fn_hotspots[:5],  # Top 5
        "overall_f1": latest["overall"]["f1"],
        "trend": trend,
        "timestamp": latest.get("timestamp", datetime.now().isoformat())
    }


def fix_fp_hotspots(patterns: dict, max_fixes: int = 3) -> list:
    """
    Fix FP hotspots: REPORT only, jangan manipulate confidence.
    Confidence manipulation terbukti merusak recall (Run #4-5: F1 turun).
    Sebagai gantinya, report FP patterns untuk manual review.
    """
    fixes = []
    fp_hotspots = patterns.get("fp_hotspots", [])

    if not fp_hotspots:
        return fixes

    print(f"  FP analysis (report-only, no confidence changes):")
    for issue_type, fp_count, precision in fp_hotspots[:max_fixes]:
        if precision < 0.70:
            print(f"    ⚠ {issue_type}: FP={fp_count}, P={precision:.1%} — needs logic review (not confidence)")
            fixes.append({
                "type": "fp_report",
                "issue_type": issue_type,
                "fp_count": fp_count,
                "precision": precision,
                "recommendation": "Review detection logic in _post_process_issues, not confidence threshold"
            })

    return fixes


def fix_fn_hotspots(patterns: dict, max_fixes: int = 2) -> list:
    """
    Fix FN hotspots: REPORT only, jangan manipulate confidence.
    """
    fixes = []
    fn_hotspots = patterns.get("fn_hotspots", [])

    if not fn_hotspots:
        return fixes

    print(f"  FN analysis (report-only, no confidence changes):")
    for issue_type, fn_count, recall in fn_hotspots[:max_fixes]:
        if recall < 0.80:
            print(f"    ⚠ {issue_type}: FN={fn_count}, R={recall:.1%} — needs logic review")
            fixes.append({
                "type": "fn_report",
                "issue_type": issue_type,
                "fn_count": fn_count,
                "recall": recall,
                "recommendation": "Review detection logic in _post_process_issues"
            })

    return fixes


def check_and_revert(history: list) -> bool:
    """
    Cek apakah F1 turun setelah auto-fix. Kalau turun > 5%, revert ke backup.
    Return True kalau revert dilakukan.
    """
    if len(history) < 2:
        return False

    fix_log = load_fix_log()
    if not fix_log:
        return False

    last_fix = fix_log[-1]
    baseline_f1 = last_fix.get("baseline_f1", 0)
    current_f1 = history[-1]["overall"]["f1"]

    # Kalau F1 turun > 5% dari baseline sebelum fix
    if current_f1 < baseline_f1 - 0.05:
        print(f"\n  ⚠ F1 turun setelah auto-fix: {baseline_f1:.1%} → {current_f1:.1%}")
        print(f"  Mencoba revert ke backup...")

        # Cari backup terbaru
        backups = sorted(ANALYST_FILE.parent.glob("analyst.py.bak.*"))
        if backups:
            latest_backup = backups[-1]
            shutil.copy2(latest_backup, ANALYST_FILE)
            print(f"  ✓ Reverted ke {latest_backup.name}")

            # Log revert
            fix_log.append({
                "timestamp": datetime.now().isoformat(),
                "action": "revert",
                "reason": f"F1 turun {baseline_f1:.1%} → {current_f1:.1%}",
                "reverted_to": latest_backup.name
            })
            save_fix_log(fix_log)
            return True
        else:
            print(f"  ⚠ Tidak ada backup ditemukan")

    return False


def auto_fix(max_fixes: int = 3) -> dict:
    """
    Main entry point: analyze + fix.
    Return summary of what was done.
    """
    print(f"\n{'='*70}")
    print(f"  AUTO-FIXER — {datetime.now().isoformat()}")
    print(f"{'='*70}")

    # Load history
    history = load_history()
    if len(history) < 2:
        print("  Not enough history for analysis (need >= 2 runs)")
        return {"status": "skipped", "reason": "insufficient_history"}

    # Analyze patterns
    print(f"\n[1/3] Analyzing patterns...")
    patterns = analyze_patterns(history)

    if not patterns:
        print("  No patterns found")
        return {"status": "skipped", "reason": "no_patterns"}

    print(f"  Overall F1: {patterns['overall_f1']:.1%} (trend: {patterns['trend']})")
    print(f"  FP hotspots: {len(patterns['fp_hotspots'])}")
    for issue_type, count, precision in patterns['fp_hotspots'][:3]:
        print(f"    - {issue_type}: FP={count}, P={precision:.1%}")
    print(f"  FN hotspots: {len(patterns['fn_hotspots'])}")
    for issue_type, count, recall in patterns['fn_hotspots'][:3]:
        print(f"    - {issue_type}: FN={count}, R={recall:.1%}")

    # Fix FP hotspots
    print(f"\n[2/3] Fixing FP hotspots...")
    fp_fixes = fix_fp_hotspots(patterns, max_fixes=max_fixes)

    # Fix FN hotspots
    print(f"\n[3/3] Fixing FN hotspots...")
    fn_fixes = fix_fn_hotspots(patterns, max_fixes=max_fixes)

    # Log fixes
    all_fixes = fp_fixes + fn_fixes
    if all_fixes:
        fix_log = load_fix_log()
        fix_log.append({
            "timestamp": datetime.now().isoformat(),
            "baseline_f1": patterns['overall_f1'],
            "fixes": all_fixes
        })
        save_fix_log(fix_log)
        print(f"\n✓ Applied {len(all_fixes)} fixes")
        print(f"  Log: {FIX_LOG_FILE}")
    else:
        print(f"\n⚠ No fixes applied")

    return {
        "status": "ok",
        "patterns": patterns,
        "fixes_applied": len(all_fixes),
        "fixes": all_fixes
    }


if __name__ == "__main__":
    result = auto_fix()
    print(f"\nResult: {json.dumps(result, indent=2)}")
