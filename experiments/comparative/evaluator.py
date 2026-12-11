"""Strict, provenance-preserving metrics for controlled schema experiments."""

from __future__ import annotations

from collections import defaultdict
from math import floor
from random import Random
from typing import Iterable


def signature(issue: dict) -> tuple[str, str, str]:
    """Normalize only case, whitespace, and identifier quotes.

    Underscores, word boundaries, and issue types are intentionally preserved.
    This prevents a permissive matcher from inflating the experimental metric.
    """
    return (
        _normalize_identifier(issue.get("type")),
        _normalize_identifier(issue.get("table")),
        _normalize_identifier(issue.get("column")),
    )


def score_schema(schema_id: str, expected: list[dict], detected: list[dict]) -> dict:
    """Score one schema with one-to-one exact signature matching."""
    _validate_expected(schema_id, expected)
    expected_by_signature = {signature(issue): issue for issue in expected}
    unmatched_expected = set(expected_by_signature)
    true_positives: list[dict] = []
    false_positives: list[dict] = []

    for issue in detected:
        issue_signature = signature(issue)
        if issue_signature in unmatched_expected:
            unmatched_expected.remove(issue_signature)
            true_positives.append(issue)
        else:
            false_positives.append(issue)

    false_negatives = [expected_by_signature[item] for item in sorted(unmatched_expected)]
    tp, fp, fn = len(true_positives), len(false_positives), len(false_negatives)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if precision + recall else 0.0
    is_clean_control = len(expected) == 0
    clean_pass = is_clean_control and not detected
    return {
        "schema_id": schema_id,
        "expected": len(expected),
        "detected": len(detected),
        "is_clean_control": is_clean_control,
        "clean_pass": clean_pass,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "true_positive_details": true_positives,
        "false_positive_details": false_positives,
        "false_negative_details": false_negatives,
    }


def aggregate_scores(schema_scores: Iterable[dict]) -> dict:
    """Return micro metrics plus macro averages at the schema unit."""
    scores = list(schema_scores)
    total_tp = sum(item["tp"] for item in scores)
    total_fp = sum(item["fp"] for item in scores)
    total_fn = sum(item["fn"] for item in scores)
    precision = total_tp / (total_tp + total_fp) if total_tp + total_fp else 0.0
    recall = total_tp / (total_tp + total_fn) if total_tp + total_fn else 0.0
    micro_f1 = (2 * precision * recall / (precision + recall)) if precision + recall else 0.0
    macro_scores = [item for item in scores if not item.get("is_clean_control", False)]
    macro_f1 = sum(item["f1"] for item in macro_scores) / len(macro_scores) if macro_scores else 0.0
    clean_scores = [item for item in scores if item.get("is_clean_control", False)]
    clean_passes = sum(1 for item in clean_scores if item.get("clean_pass", False))
    clean_false_positives = sum(item["fp"] for item in clean_scores)

    per_type: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for item in scores:
        for issue in item["true_positive_details"]:
            per_type[signature(issue)[0]]["tp"] += 1
        for issue in item["false_positive_details"]:
            per_type[signature(issue)[0]]["fp"] += 1
        for issue in item["false_negative_details"]:
            per_type[signature(issue)[0]]["fn"] += 1

    return {
        "schemas": len(scores),
        "anomalous_schemas": len(macro_scores),
        "clean_control_schemas": len(clean_scores),
        "clean_passes": clean_passes,
        "clean_pass_rate": clean_passes / len(clean_scores) if clean_scores else None,
        "clean_false_positives": clean_false_positives,
        "tp": total_tp,
        "fp": total_fp,
        "fn": total_fn,
        "micro_precision": precision,
        "micro_recall": recall,
        "micro_f1": micro_f1,
        "macro_f1": macro_f1,
        "per_type": dict(sorted(per_type.items())),
    }


def bootstrap_micro_f1(
    schema_scores: Iterable[dict],
    *,
    iterations: int = 2_000,
    seed: int = 20_260_804,
) -> dict:
    """Bootstrap a percentile interval by resampling whole schemas.

    Issues within one schema are correlated, so they are never independently
    resampled. The fixed seed makes the reported interval reproducible.
    """
    scores = list(schema_scores)
    if not scores:
        raise ValueError("Cannot bootstrap an empty schema-score collection")
    if iterations < 1:
        raise ValueError("Bootstrap iterations must be positive")

    random = Random(seed)
    estimates: list[float] = []
    for _ in range(iterations):
        sample = [scores[random.randrange(len(scores))] for _ in range(len(scores))]
        estimates.append(_micro_f1(sample))
    estimates.sort()
    return {
        "estimate": _micro_f1(scores),
        "lower": estimates[floor((iterations - 1) * 0.025)],
        "upper": estimates[floor((iterations - 1) * 0.975)],
        "confidence_level": 0.95,
        "iterations": iterations,
        "seed": seed,
        "resampling_unit": "schema",
    }


def _validate_expected(schema_id: str, expected: list[dict]) -> None:
    signatures: set[tuple[str, str, str]] = set()
    issue_ids: set[str] = set()
    for issue in expected:
        if not issue.get("id"):
            raise ValueError(f"Ground truth issue in '{schema_id}' has no stable id")
        if issue["id"] in issue_ids:
            raise ValueError(f"Duplicate ground-truth id in '{schema_id}': {issue['id']}")
        issue_ids.add(issue["id"])
        issue_signature = signature(issue)
        if not all(issue_signature[:2]):
            raise ValueError(f"Ground-truth issue '{issue['id']}' in '{schema_id}' lacks type or table")
        if issue_signature in signatures:
            raise ValueError(f"Duplicate ground-truth signature in '{schema_id}': {issue_signature}")
        signatures.add(issue_signature)


def _micro_f1(scores: list[dict]) -> float:
    true_positives = sum(item["tp"] for item in scores)
    false_positives = sum(item["fp"] for item in scores)
    false_negatives = sum(item["fn"] for item in scores)
    precision = true_positives / (true_positives + false_positives) if true_positives + false_positives else 0.0
    recall = true_positives / (true_positives + false_negatives) if true_positives + false_negatives else 0.0
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def _normalize_identifier(value: object) -> str:
    return str(value or "").strip().strip('"').lower()