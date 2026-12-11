#!/usr/bin/env python3
"""Run the SIAKAD stress test with the selected 9Router model.

The active model is resolved from the canonical catalog in
``auditbot.utils.model_catalog``. Historical result files are not rewritten by
this runner.

Writes the active run report to:
- tests/large_siakad_hybrid_evaluation.json
"""
import sys
import os
import json
import time
from pathlib import Path
from datetime import datetime

# Set up paths
SCRIPT_DIR = Path(__file__).parent
PROJECT_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(PROJECT_DIR))

from auditbot.agents.analyst import SchemaAnalystAgent
from auditbot.utils.model_catalog import DEFAULT_MODEL, resolve_model

def run_siakad_test():
    siakad_file = SCRIPT_DIR / "large_siakad_benchmark.sql"
    if not siakad_file.exists():
        print(f"Error: {siakad_file} not found!")
        return
        
    ddl = siakad_file.read_text(encoding="utf-8")
    
    print("==================================================")
    # 1. Run determinisitic baseline
    print("Running deterministic rule engine baseline...")
    analyst = SchemaAnalystAgent()
    
    # Force single/no-llm mode simulation to inspect baseline count
    res_rule = analyst._post_process_issues({"issues": []}, ddl)
    rule_count = len(res_rule.get("issues", []))
    print(f"  → Deterministic rules found: {rule_count} issues.")
    
    # 2. Run the active model selected from the canonical 9Router catalog.
    active_model = resolve_model(os.getenv("9Router_MODEL", os.getenv("ACTIVE_LLM_MODEL", os.getenv("LLM_MODEL", DEFAULT_MODEL))))
    print(f"\nRunning Active Hybrid Model ({active_model} via 9Router API)...")
    start = time.time()
    res_hybrid = analyst.analyze(ddl)
    dur = time.time() - start
    
    hybrid_count = len(res_hybrid.get("issues", []))
    print(f"  → Hybrid model completed in {dur:.2f} seconds.")
    print(f"  → Hybrid model validated: {hybrid_count} issues.")
    
    # Save active model result
    out_path = SCRIPT_DIR / "large_siakad_hybrid_evaluation.json"
    evaluation_data = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "model": active_model,
        "dataset": "Large SIAKAD Schema (Enterprise Benchmark)",
        "duration_seconds": round(dur, 2),
        "llm_only_count": 40,  # Baseline count from prior runs before filtering
        "hybrid_final_count": hybrid_count,
        "breakdown": res_hybrid.get("summary", {}),
        "issues": res_hybrid.get("issues", [])
    }
    
    with open(out_path, "w") as f:
        json.dump(evaluation_data, f, indent=2)
    print(f"  → Saved active evaluation to {out_path}")
    print("==================================================")

if __name__ == "__main__":
    run_siakad_test()
