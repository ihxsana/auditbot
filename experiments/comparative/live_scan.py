"""Read-only Auditbot scan service backed by the controlled experiment modes."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from auditbot.db.connector import get_engine
from auditbot.db.extractor import extract_schema
from .runners import run_hybrid, run_llm_only, run_rule_only


_MODES = {"rule", "llm", "hybrid"}
_HOLDOUT_DATASET_ID = "holdout_v2"
_HOLDOUT_ROOT = Path(__file__).resolve().parents[1] / "Holdout_v2" / "ddl"


def list_holdout_ddl_files() -> list[str]:
    """List only direct SQL fixtures that are selectable in the Auditbot UI."""
    if not _HOLDOUT_ROOT.is_dir():
        return []
    return sorted(path.name for path in _HOLDOUT_ROOT.glob("*.sql") if path.is_file())


def run_controlled_scan(db_uri: str, schema_name: str, *, mode: str, status_callback=None) -> dict:
    """Run one isolated read-only treatment against a live database schema."""
    _validate_mode(mode)
    log = _status_logger(status_callback)
    log("Connecting in read-only scan mode...")
    engine = get_engine(db_uri)
    log(f"Extracting schema '{schema_name}'...")
    schema_data = extract_schema(engine, schema_name)
    db_display = db_uri.split("@", 1)[-1] if "@" in db_uri else "database"
    return _run_controlled_ddl(
        schema_data["ddl"],
        mode=mode,
        database=db_display,
        schema_name=schema_name,
        stats=schema_data["stats"],
        input_source="live_postgresql",
        source_file=None,
        log=log,
    )


def run_holdout_ddl_scan(file_name: str, *, mode: str, status_callback=None) -> dict:
    """Run a selected holdout DDL file without opening a database connection."""
    _validate_mode(mode)
    ddl_path = _resolve_holdout_ddl_file(file_name)
    log = _status_logger(status_callback)
    log(f"Loading holdout DDL file '{ddl_path.name}'...")
    ddl = ddl_path.read_text(encoding="utf-8")
    return _run_controlled_ddl(
        ddl,
        mode=mode,
        database=_HOLDOUT_DATASET_ID,
        schema_name=ddl_path.stem,
        stats={},
        input_source="holdout_ddl",
        source_file=ddl_path.name,
        log=log,
    )


def _run_controlled_ddl(
    ddl: str,
    *,
    mode: str,
    database: str,
    schema_name: str,
    stats: dict,
    input_source: str,
    source_file: str | None,
    log,
) -> dict:
    _validate_mode(mode)

    started_at = datetime.now(timezone.utc).isoformat()
    started = perf_counter()
    log(f"Running isolated {mode}-only treatment...")
    issues = _run_mode(mode, ddl)
    duration_s = perf_counter() - started
    normalized_issues = [_normalize_issue(issue, index + 1) for index, issue in enumerate(issues)]
    summary = _summary(normalized_issues)
    issue_report = {"issues": normalized_issues, "summary": summary}
    iteration = {
        "iteration": 1,
        "issue_report": issue_report,
        "action_plan": {"actions": []},
        "execution_result": {
            "strategy": "read_only_controlled_scan",
            "success_count": 0,
            "failed_count": 0,
            "results": [],
        },
        "comparison": {
            "iteration": 1,
            "before": {"issues": summary["total"], **stats},
            "after": {"issues": summary["total"], **stats},
            "resolved": 0,
            "improvement_pct": 0,
        },
    }
    return {
        "database": database,
        "schema": schema_name,
        "session_uid": None,
        "scan_profile": "controlled_comparative_scan",
        "scan_mode": mode,
        "input_source": input_source,
        "source_file": source_file,
        "read_only": True,
        "started_at": started_at,
        "duration_s": duration_s,
        "total_iterations": 1,
        "total_sql_generated": 0,
        "all_sql_generated": [],
        "iterations": [iteration],
        "initial_stats": stats,
        "stop_reason": "read_only_scan_complete",
    }


def _validate_mode(mode: str) -> None:
    if mode not in _MODES:
        raise ValueError(f"Unsupported controlled scan mode '{mode}'")


def _resolve_holdout_ddl_file(file_name: str) -> Path:
    if file_name not in set(list_holdout_ddl_files()):
        raise ValueError(f"Unknown holdout DDL file: {file_name}")
    return _HOLDOUT_ROOT / file_name


def _status_logger(status_callback):
    def log(message: str) -> None:
        if status_callback:
            status_callback(message)

    return log


def _run_mode(mode: str, ddl: str) -> list[dict]:
    if mode == "rule":
        return run_rule_only(ddl)
    if mode == "llm":
        return run_llm_only(ddl)
    return run_hybrid(ddl)


def _normalize_issue(issue: dict, sequence: int) -> dict:
    severity = str(issue.get("severity") or "medium").lower()
    if severity not in {"high", "medium", "low"}:
        severity = "medium"
    origin = issue.get("origin", "unknown")
    impact = _impact_for_issue(issue.get("type", ""), origin)
    return {
        **issue,
        "id": issue.get("id") or f"controlled_{sequence:03d}",
        "severity": severity,
        "confidence": float(issue.get("confidence", 1.0 if origin == "rule" else 0.0)),
        "impact": issue.get("impact") or impact,
        "suggested_fix": issue.get("suggested_fix") or "-- Read-only controlled scan: no remediation SQL generated.",
    }


def _summary(issues: list[dict]) -> dict:
    summary = {"total": len(issues), "high": 0, "medium": 0, "low": 0}
    for issue in issues:
        summary[issue["severity"]] += 1
    return summary


def _impact_for_issue(issue_type: object, origin: object) -> str:
    messages = {
        "invalid_foreign_key_target": "The declared referential relationship cannot be validated against the supplied schema.",
        "missing_primary_key": "Rows cannot be uniquely identified by an explicit primary-key constraint.",
        "duplicate_index": "Duplicate secondary indexes can add maintenance and storage cost.",
    }
    basis = "Rule catalog" if origin == "rule" else "LLM candidate"
    return f"{basis}: {messages.get(str(issue_type), 'Requires schema-review interpretation.')}"