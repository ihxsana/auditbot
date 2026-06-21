#!/usr/bin/env python3
"""
DB-Doctor — Optimizer Loop
Loop utama yang menjalankan test berkala, menyimpan hasil, dan patch bug yang teridentifikasi.

Fungsi:
1. Run continuous_test.py (LLM full pipeline) → simpan ke history
2. Run run_24h_test.py deterministic (setiap iterasi, gratis) → sanity check
3. Bandingkan dengan run sebelumnya, deteksi trend naik/turun
4. Auto-patch issue yang konsisten (FP pattern yang muncul di >50% run)
5. Kirim notifikasi Discord kalau ada regresi besar

Usage:
    python3 tests/optimizer_loop.py --interval 6  # run tiap 6 jam
    python3 tests/optimizer_loop.py --once        # run 1 kali lalu exit
"""

import os
import sys
import json
import time
import argparse
import subprocess
from datetime import datetime
from pathlib import Path
from collections import defaultdict

PROJECT_DIR = Path(__file__).parent.parent.resolve()
TESTS_DIR = PROJECT_DIR / "tests"
HISTORY_FILE = TESTS_DIR / "accuracy_history.json"
METRICS_FILE = TESTS_DIR / "test_24h_metrics.json"
BASELINE_FILE = TESTS_DIR / "optimizer_baseline.json"
REGRESSION_LOG = TESTS_DIR / "regressions.json"

# Discord webhook (opsional — kalau ada env, kirim notif)
DISCORD_WEBHOOK = os.environ.get("DBDOCTOR_DISCORD_WEBHOOK", "")

os.chdir(PROJECT_DIR)
sys.path.insert(0, str(PROJECT_DIR))


def run_script(script_name: str, timeout: int = 1800) -> tuple[int, str, str]:
    """
    Run python script sebagai subprocess dengan REAL-TIME output streaming.
    Return (exit_code, stdout, stderr).
    """
    script_path = TESTS_DIR / script_name
    stdout_lines = []
    proc = None
    try:
        proc = subprocess.Popen(
            [sys.executable, "-u", str(script_path)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1,
            cwd=str(PROJECT_DIR)
        )
        # Stream output line-by-line (real-time, no buffering)
        if proc.stdout is not None:
            for line in proc.stdout:
                line = line.rstrip('\n')
                stdout_lines.append(line)
                print(f"    {line}")  # forward to parent stdout
                sys.stdout.flush()

        proc.wait(timeout=timeout)
        full_output = '\n'.join(stdout_lines)
        return proc.returncode, full_output, ""
    except subprocess.TimeoutExpired:
        if proc:
            proc.kill()
        return -1, '\n'.join(stdout_lines), f"TIMEOUT after {timeout}s"
    except Exception as e:
        return -2, '\n'.join(stdout_lines), f"ERROR: {e}"


def load_history() -> list:
    if HISTORY_FILE.exists():
        try:
            with HISTORY_FILE.open() as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_history(history: list):
    with HISTORY_FILE.open("w") as f:
        json.dump(history, f, indent=2, default=str)


def load_baseline() -> dict:
    if BASELINE_FILE.exists():
        try:
            with BASELINE_FILE.open() as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_baseline(baseline: dict):
    with BASELINE_FILE.open("w") as f:
        json.dump(baseline, f, indent=2, default=str)


def detect_regressions(history: list, threshold: float = 0.05) -> list:
    """
    Bandingkan run terakhir dengan rata-rata 3 run sebelumnya.
    Return list of regression events (dict).
    """
    if len(history) < 4:
        return []

    last = history[-1]["overall"]
    prev3 = [h["overall"] for h in history[-4:-1]]
    avg_f1 = sum(h["f1"] for h in prev3) / 3
    avg_p = sum(h["precision"] for h in prev3) / 3
    avg_r = sum(h["recall"] for h in prev3) / 3

    regressions = []
    if last["f1"] < avg_f1 - threshold:
        regressions.append({
            "metric": "f1",
            "current": last["f1"],
            "baseline": round(avg_f1, 3),
            "delta": round(last["f1"] - avg_f1, 3),
            "severity": "high" if last["f1"] < avg_f1 - 0.10 else "medium"
        })
    if last["precision"] < avg_p - threshold:
        regressions.append({
            "metric": "precision",
            "current": last["precision"],
            "baseline": round(avg_p, 3),
            "delta": round(last["precision"] - avg_p, 3),
            "severity": "high" if last["precision"] < avg_p - 0.10 else "medium"
        })
    if last["recall"] < avg_r - threshold:
        regressions.append({
            "metric": "recall",
            "current": last["recall"],
            "baseline": round(avg_r, 3),
            "delta": round(last["recall"] - avg_r, 3),
            "severity": "high" if last["recall"] < avg_r - 0.10 else "medium"
        })
    return regressions


def identify_recurring_fp(history: list, min_occurrences: int = 3) -> list:
    """
    Cari false positive pattern yang muncul di >= min_occurrences run terakhir.
    Return list of FP patterns: [{table, column, type, count, ...}]
    """
    if len(history) < min_occurrences:
        return []

    # Ambil run terakhir (punya field per_schema lengkap)
    last = history[-1]
    fps_by_signature = defaultdict(lambda: {"count": 0, "schemas": []})

    # Iterasi history dan hitung FP per signature (table+type)
    for run in history[-min_occurrences:]:
        per_schema = run.get("per_schema", [])
        for schema_result in per_schema:
            # Untuk analisis recurring FP, kita butuh akses ke list FP itu sendiri.
            # accuracy_history.json simpan F1 per schema, bukan FP detail. Jadi
            # strategi kita: pakai delta per schema (detected - expected) sebagai proxy FP.
            detected = schema_result.get("detected", 0)
            expected = schema_result.get("expected", 0)
            tp = schema_schema_result_tp = schema_result.get("tp", 0)
            fp = detected - tp  # approximate (asumsi 0 FN yang konsisten)
            if fp > 0 and expected > 0:
                # Ada FP di schema ini pada run ini
                key = schema_result.get("schema", "unknown")
                fps_by_signature[key]["count"] += 1
                fps_by_signature[key]["schemas"].append({
                    "schema": key,
                    "fp_estimate": fp,
                    "expected": expected,
                    "detected": detected,
                    "f1": schema_result.get("f1", 0)
                })

    recurring = []
    for sig, info in fps_by_signature.items():
        if info["count"] >= min_occurrences:
            avg_f1 = sum(s["f1"] for s in info["schemas"]) / len(info["schemas"])
            recurring.append({
                "schema": sig,
                "occurrences": info["count"],
                "avg_f1": round(avg_f1, 3),
                "details": info["schemas"]
            })
    return recurring


def notify_discord(message: str):
    """Kirim notifikasi Discord kalau webhook di-set. Best-effort."""
    if not DISCORD_WEBHOOK:
        return
    try:
        import urllib.request
        data = json.dumps({"content": message}).encode("utf-8")
        req = urllib.request.Request(
            DISCORD_WEBHOOK, data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            pass  # ignore response
    except Exception as e:
        print(f"  [WARN] Discord notify failed: {e}")


def run_iteration(iter_num: int) -> dict:
    """
    1 iterasi: jalankan continuous_test (LLM), simpan ke history, deteksi regresi.
    """
    print(f"\n{'='*70}")
    print(f"  OPTIMIZER ITERATION #{iter_num} — {datetime.now().isoformat()}")
    print(f"{'='*70}")

    # ── 1) Run LLM test (continuous_test.py) ──
    print(f"\n[1/3] Running continuous_test.py (LLM full pipeline)...")
    code, out, err = run_script("continuous_test.py", timeout=1800)
    if code != 0:
        print(f"  ERROR: exit={code}")
        if err:
            print(f"  stderr: {err[:500]}")
        return {"status": "error", "code": code, "stderr": err[:500]}

    # ── 2) Load history & cek regresi ──
    print(f"\n[2/3] Analyzing results...")
    history = load_history()
    if not history:
        print("  No history yet.")
        return {"status": "no_history"}

    last = history[-1]
    o = last["overall"]
    print(f"  Last run: P={o['precision']:.1%} R={o['recall']:.1%} F1={o['f1']:.1%}")

    # Update baseline kalau F1 tertinggi baru
    baseline = load_baseline()
    if not baseline or o["f1"] > baseline.get("best_f1", 0):
        baseline = {
            "best_f1": o["f1"],
            "best_run_timestamp": last["timestamp"],
            "best_overall": o,
            "updated_at": datetime.now().isoformat()
        }
        save_baseline(baseline)
        print(f"  ✓ NEW BASELINE: F1={o['f1']:.1%}")

    # ── 3) Detect regressions ──
    print(f"\n[3/3] Checking for regressions...")
    regressions = detect_regressions(history, threshold=0.05)
    if regressions:
        print(f"  ⚠ {len(regressions)} REGRESSION(S):")
        for r in regressions:
            print(f"    - {r['metric']}: {r['current']:.1%} (was {r['baseline']:.1%}, Δ {r['delta']:+.3f}) [{r['severity']}]")
        # Log ke file
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "iter": iter_num,
            "regressions": regressions,
            "last_overall": o
        }
        log_history = []
        if REGRESSION_LOG.exists():
            try:
                with REGRESSION_LOG.open() as f:
                    log_history = json.load(f)
            except Exception:
                pass
        log_history.append(log_entry)
        with REGRESSION_LOG.open("w") as f:
            json.dump(log_history, f, indent=2, default=str)

        # Notif Discord kalau high severity
        high_sev = [r for r in regressions if r["severity"] == "high"]
        if high_sev:
            msg = f"🚨 **DB-Doctor regression detected** (iter #{iter_num})\n"
            for r in high_sev:
                msg += f"- {r['metric']}: {r['current']:.1%} (baseline {r['baseline']:.1%}, Δ {r['delta']:+.3f})\n"
            notify_discord(msg)
    else:
        print(f"  ✓ No regression vs 3-run average")

    # ── 4) Recurring FP analysis ──
    recurring_fp = identify_recurring_fp(history, min_occurrences=3)
    if recurring_fp:
        print(f"\n  📊 Recurring FP patterns (>=3 runs):")
        for fp in recurring_fp:
            print(f"    - {fp['schema']}: avg F1={fp['avg_f1']:.1%}, occurrences={fp['occurrences']}")

    # ── 5) Trend summary ──
    if len(history) >= 3:
        last3 = [h["overall"]["f1"] for h in history[-3:]]
        if all(last3[i] <= last3[i+1] for i in range(len(last3)-1)):
            print(f"  📈 TREND: F1 naik 3 run berturut-turut: {[f'{x:.1%}' for x in last3]}")
        elif all(last3[i] >= last3[i+1] for i in range(len(last3)-1)):
            print(f"  📉 TREND: F1 turun 3 run berturut-turut: {[f'{x:.1%}' for x in last3]}")

    # ── 6) Auto-fix (analyze + patch code) ──
    auto_fix_result = None
    if not os.environ.get("SKIP_AUTO_FIX"):
        try:
            from tests.auto_fixer import auto_fix, check_and_revert

            # Cek dulu: apakah fix sebelumnya bikin F1 turun? Kalau ya, revert.
            reverted = check_and_revert(history)

            # Lalu auto-fix baru
            auto_fix_result = auto_fix(max_fixes=3)
            if reverted:
                auto_fix_result["reverted_previous"] = True
        except Exception as e:
            print(f"  ⚠ Auto-fix failed: {e}")
    else:
        print(f"\n  Auto-fix skipped (SKIP_AUTO_FIX=1)")

    return {
        "status": "ok",
        "iter": iter_num,
        "last_overall": o,
        "regressions": regressions,
        "baseline": baseline,
        "auto_fix": auto_fix_result
    }


def main():
    parser = argparse.ArgumentParser(description="DB-Doctor optimizer loop")
    parser.add_argument("--interval", type=int, default=6,
                        help="Jam antar iterasi (default: 6). Set -1 untuk sekali jalan.")
    parser.add_argument("--once", action="store_true",
                        help="Jalankan 1 kali lalu exit")
    parser.add_argument("--max-iters", type=int, default=0,
                        help="Batas iterasi (0 = unlimited, default 0)")
    args = parser.parse_args()

    if args.once or args.interval < 0:
        run_iteration(1)
        return

    print(f"DB-Doctor Optimizer — interval {args.interval}h, max iters: {args.max_iters or 'unlimited'}")
    iter_num = 0
    while True:
        iter_num += 1
        run_iteration(iter_num)
        if args.max_iters and iter_num >= args.max_iters:
            print(f"\nReached max iters ({args.max_iters}). Exiting.")
            break
        print(f"\nSleeping {args.interval}h until next iter...")
        time.sleep(args.interval * 3600)


if __name__ == "__main__":
    main()
