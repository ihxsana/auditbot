"""Isolated treatment runners for rule-only, LLM-only, and hybrid modes."""

from __future__ import annotations

import json
from typing import Callable

from .evaluator import signature
from ..rule_catalog.engine import evaluate_ddl
from auditbot.utils.llm_client import call_llm
from auditbot.utils.parser import safe_parse_json


CORE_LLM_PROMPT = """You are evaluating PostgreSQL-style schema DDL.
Return JSON only, with this shape: {"issues": [{"type": str, "table": str,
"column": str|null, "severity": "high"|"medium"|"low", "reason": str}]}.

Evaluate only these frozen categories:
1. invalid_foreign_key_target: an explicit FOREIGN KEY references a table absent
   from the supplied DDL, or references a column that lacks PRIMARY KEY, UNIQUE,
   or a non-partial unique index.
2. missing_primary_key: a CREATE TABLE declaration has no explicit PRIMARY KEY.
3. duplicate_index: two secondary CREATE INDEX declarations have the exact same
   table and ordered key columns.

Do not infer relationships from names such as *_id. Do not report naming,
nullability, business fields, data types, timestamps, CHECK constraints, data
inside INSERT statements, performance advice, or any category outside this list.
If there are no issues, return {"issues": []}."""

LlmCall = Callable[[str, str], str]


def run_rule_only(ddl: str) -> list[dict]:
    """Run the frozen Reference Rule Catalog v1 without an LLM."""
    return [
        {
            "type": finding.issue_type,
            "table": finding.table,
            "column": finding.column,
            "severity": finding.severity,
            "reason": finding.message,
            "rule_id": finding.rule_id,
            "origin": "rule",
            "origins": ["rule"],
            "evidence_urls": list(finding.evidence_urls),
        }
        for finding in evaluate_ddl(ddl)
    ]


def run_llm_only(
    ddl: str,
    *,
    llm_call: LlmCall | None = None,
    trace: dict | None = None,
) -> list[dict]:
    """Call only the frozen LLM prompt; no product rule engine is imported."""
    call = llm_call or _production_llm_call
    raw_response = call(CORE_LLM_PROMPT, _user_prompt(ddl))
    parsed = safe_parse_json(raw_response)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("issues"), list):
        raise ValueError("LLM response has no parseable issues list")
    issues = [_normalize_llm_issue(item) for item in parsed["issues"] if isinstance(item, dict)]
    if trace is not None:
        trace["raw_llm_response"] = raw_response
        trace["llm_issue_count"] = len(issues)
    return issues


def run_hybrid(
    ddl: str,
    *,
    llm_call: LlmCall | None = None,
    trace: dict | None = None,
) -> list[dict]:
    """Merge LLM candidates with the same frozen catalog using exact signatures."""
    llm_trace: dict = {}
    llm_issues = run_llm_only(ddl, llm_call=llm_call, trace=llm_trace)
    rule_issues = run_rule_only(ddl)
    merged: dict[tuple[str, str, str], dict] = {}

    for issue in llm_issues:
        merged[signature(issue)] = issue
    for issue in rule_issues:
        key = signature(issue)
        if key in merged:
            existing = merged[key]
            existing["origin"] = "hybrid"
            existing["origins"] = sorted(set(existing.get("origins", [])) | {"rule"})
            existing["rule_id"] = issue["rule_id"]
            existing["rule_evidence_urls"] = issue["evidence_urls"]
        else:
            merged[key] = issue

    if trace is not None:
        trace.update(llm_trace)
        trace["rule_issue_count"] = len(rule_issues)
        trace["merged_issue_count"] = len(merged)
    return [merged[key] for key in sorted(merged)]


def _production_llm_call(system_prompt: str, user_prompt: str) -> str:
    return call_llm(system_prompt=system_prompt, user_content=user_prompt, temperature=0.0)


def _user_prompt(ddl: str) -> str:
    return f"Analyze this DDL exactly as supplied:\n\n{ddl}"


def _normalize_llm_issue(issue: dict) -> dict:
    table = issue.get("table")
    issue_type = issue.get("type")
    if not isinstance(table, str) or not table.strip():
        raise ValueError("LLM issue has no table")
    if not isinstance(issue_type, str) or not issue_type.strip():
        raise ValueError("LLM issue has no type")
    column = issue.get("column")
    if column is not None and not isinstance(column, str):
        raise ValueError("LLM issue column must be string or null")
    return {
        "type": issue_type.strip(),
        "table": table.strip(),
        "column": column.strip() if isinstance(column, str) else None,
        "severity": str(issue.get("severity") or "medium").lower(),
        "reason": str(issue.get("reason") or "No rationale supplied by model."),
        "origin": "llm",
        "origins": ["llm"],
    }