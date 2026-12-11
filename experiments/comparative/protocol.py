"""Sealing and execution protocol for independently authored holdout data."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from .evaluator import aggregate_scores, bootstrap_micro_f1, score_schema
from .runners import CORE_LLM_PROMPT, run_hybrid, run_llm_only, run_rule_only


_EXPERIMENTS_ROOT = Path(__file__).resolve().parents[1]
_CATALOG_ROOT = _EXPERIMENTS_ROOT / "rule_catalog"
_REFERENCE_FREEZE_MANIFEST = _CATALOG_ROOT / "FREEZE_MANIFEST.v1.json"
_MODES = {"rule", "llm", "hybrid"}
_CONFIGURATION_KEYS = (
    "LLM_PROVIDER",
    "LLM_MODEL",
    "ACTIVE_LLM_MODEL",
    "9Router_MODEL",
    "OPENROUTER_MODEL",
    "GROQ_MODEL",
    "OMNIROUTE_MODEL",
    "LLM_TIMEOUT",
)


def seal_manifest(draft_path: str | Path, sealed_path: str | Path) -> dict:
    """Seal an adjudicated holdout manifest and hash every input artifact."""
    draft_path = Path(draft_path).resolve()
    sealed_path = Path(sealed_path).resolve()
    if draft_path.parent != sealed_path.parent:
        raise ValueError("Draft and sealed manifests must share a directory for relative paths")
    draft = _load_json(draft_path)
    if draft.get("status") != "draft":
        raise ValueError("Only a manifest with status='draft' can be sealed")
    if not draft.get("cases"):
        raise ValueError("A holdout manifest needs at least one case before sealing")

    sealed_cases: list[dict] = []
    schema_ids: set[str] = set()
    for case in draft["cases"]:
        schema_id = case.get("schema_id")
        if not isinstance(schema_id, str) or not schema_id.strip():
            raise ValueError("Each holdout case needs a non-empty schema_id")
        if schema_id in schema_ids:
            raise ValueError(f"Duplicate schema_id in manifest: {schema_id}")
        schema_ids.add(schema_id)
        ddl_path = _case_path(draft_path.parent, case.get("ddl_file"))
        labels_path = _case_path(draft_path.parent, case.get("labels_file"))
        labels = _load_json(labels_path)
        if labels.get("schema_id") != schema_id:
            raise ValueError(f"Label schema_id mismatch for {schema_id}")
        score_schema(schema_id, labels.get("issues", []), [])
        sealed_cases.append({
            **case,
            "ddl_sha256": _sha256_file(ddl_path),
            "labels_sha256": _sha256_file(labels_path),
        })

    sealed = {
        **draft,
        "status": "sealed",
        "sealed_at": _timestamp(),
        "reference_baseline": _verify_reference_baseline(),
        "experiment_implementation": _implementation_snapshot(),
        "llm_configuration": _llm_configuration(),
        "cases": sealed_cases,
    }
    _write_json_exclusive(sealed_path, sealed)
    return sealed


def execute_experiment(
    sealed_path: str | Path,
    *,
    mode: str,
    repetitions: int,
    output_root: str | Path,
    llm_call=None,
) -> tuple[Path, dict]:
    """Run one frozen treatment and write a non-overwritable evidence artifact.

    LLM treatments run serially. Errors remain explicit failed records instead
    of being silently converted into empty detector output.
    """
    if mode not in _MODES:
        raise ValueError(f"Unsupported mode '{mode}'. Expected one of {sorted(_MODES)}")
    if repetitions < 1:
        raise ValueError("repetitions must be positive")
    sealed_path = Path(sealed_path).resolve()
    manifest = _load_json(sealed_path)
    if manifest.get("status") != "sealed":
        raise ValueError("Experiment requires a sealed manifest")
    _verify_execution_environment(manifest, mode)
    cases = _load_verified_cases(manifest, sealed_path.parent)

    run_records: list[dict] = []
    successful_scores: list[dict] = []
    repetition_summaries: list[dict] = []
    for repetition in range(1, repetitions + 1):
        repetition_scores: list[dict] = []
        for case in cases:
            trace: dict = {}
            started = perf_counter()
            try:
                detected = _run_mode(mode, case["ddl"], llm_call=llm_call, trace=trace)
                score = score_schema(case["schema_id"], case["expected"], detected)
                score["duration_s"] = perf_counter() - started
                run_records.append({
                    "repetition": repetition,
                    "schema_id": case["schema_id"],
                    "family": case["family"],
                    "status": "completed",
                    "detected_issues": detected,
                    "score": score,
                    "trace": trace,
                })
                successful_scores.append(score)
                repetition_scores.append(score)
            except Exception as error:
                run_records.append({
                    "repetition": repetition,
                    "schema_id": case["schema_id"],
                    "family": case["family"],
                    "status": "failed",
                    "duration_s": perf_counter() - started,
                    "error_type": type(error).__name__,
                    "error_message": str(error),
                    "trace": trace,
                })
        if repetition_scores:
            repetition_summary = aggregate_scores(repetition_scores)
            repetition_summary["repetition"] = repetition
            repetition_summary["schema_bootstrap_micro_f1"] = bootstrap_micro_f1(repetition_scores)
            repetition_summaries.append(repetition_summary)

    summary = aggregate_scores(successful_scores)
    summary["successful_case_runs"] = len(successful_scores)
    summary["failed_case_runs"] = len(run_records) - len(successful_scores)
    summary["repetition_summaries"] = repetition_summaries
    if successful_scores:
        summary["schema_bootstrap_micro_f1"] = bootstrap_micro_f1(successful_scores)
    artifact = {
        "artifact_id": f"{mode}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid4().hex[:8]}",
        "status": "completed" if summary["failed_case_runs"] == 0 else "completed_with_failures",
        "started_at": _timestamp(),
        "mode": mode,
        "repetitions_requested": repetitions,
        "sealed_manifest_path": str(sealed_path),
        "sealed_manifest_sha256": _sha256_file(sealed_path),
        "reference_baseline": _verify_reference_baseline(),
        "experiment_implementation": _implementation_snapshot(),
        "llm_configuration": _llm_configuration(),
        "runs": run_records,
        "summary": summary,
        "finished_at": _timestamp(),
    }
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    artifact_path = output_root / f"{artifact['artifact_id']}.json"
    _write_json_exclusive(artifact_path, artifact)
    return artifact_path, artifact


def _run_mode(mode: str, ddl: str, *, llm_call, trace: dict) -> list[dict]:
    if mode == "rule":
        return run_rule_only(ddl)
    if mode == "llm":
        return run_llm_only(ddl, llm_call=llm_call, trace=trace)
    return run_hybrid(ddl, llm_call=llm_call, trace=trace)


def _load_verified_cases(manifest: dict, root: Path) -> list[dict]:
    cases: list[dict] = []
    for case in manifest["cases"]:
        ddl_path = _case_path(root, case["ddl_file"])
        labels_path = _case_path(root, case["labels_file"])
        if _sha256_file(ddl_path) != case.get("ddl_sha256"):
            raise ValueError(f"DDL hash mismatch for {case['schema_id']}; dataset changed after sealing")
        if _sha256_file(labels_path) != case.get("labels_sha256"):
            raise ValueError(f"Labels hash mismatch for {case['schema_id']}; dataset changed after sealing")
        labels = _load_json(labels_path)
        cases.append({
            "schema_id": case["schema_id"],
            "family": case.get("family", "unspecified"),
            "ddl": ddl_path.read_text(encoding="utf-8"),
            "expected": labels.get("issues", []),
        })
    return cases


def _verify_execution_environment(manifest: dict, mode: str) -> None:
    if _implementation_snapshot() != manifest.get("experiment_implementation"):
        raise ValueError("Comparative harness changed after sealing")
    _verify_reference_baseline()
    if mode in {"llm", "hybrid"} and _llm_configuration() != manifest.get("llm_configuration"):
        raise ValueError("LLM configuration changed after sealing")


def _verify_reference_baseline() -> dict:
    manifest = _load_json(_REFERENCE_FREEZE_MANIFEST)
    for relative_path, expected_hash in manifest["files"].items():
        candidate = _CATALOG_ROOT / relative_path
        if _sha256_file(candidate) != expected_hash:
            raise ValueError(f"Reference baseline hash mismatch: {relative_path}")
    return {
        "catalog_id": manifest["catalog_id"],
        "catalog_version": manifest["catalog_version"],
        "freeze_manifest_sha256": _sha256_file(_REFERENCE_FREEZE_MANIFEST),
    }


def _implementation_snapshot() -> dict:
    comparative_root = _EXPERIMENTS_ROOT / "comparative"
    return {
        "runner_sha256": _sha256_file(comparative_root / "runners.py"),
        "evaluator_sha256": _sha256_file(comparative_root / "evaluator.py"),
        "prompt_sha256": hashlib.sha256(CORE_LLM_PROMPT.encode("utf-8")).hexdigest(),
        "matching": "exact(type,table,column); case/quote normalization only",
        "temperature": 0.0,
    }


def _llm_configuration() -> dict:
    return {key: os.getenv(key) for key in _CONFIGURATION_KEYS}


def _case_path(root: Path, relative_path: object) -> Path:
    if not isinstance(relative_path, str) or not relative_path:
        raise ValueError("Case DDL and label paths must be non-empty relative paths")
    candidate = (root / relative_path).resolve()
    if root.resolve() not in candidate.parents:
        raise ValueError(f"Case path escapes holdout root: {relative_path}")
    if not candidate.is_file():
        raise ValueError(f"Case file does not exist: {relative_path}")
    return candidate


def _load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"JSON object required: {path}")
    return data


def _write_json_exclusive(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=True, indent=2)
        handle.write("\n")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()