"""
AuditBot — Safe JSON Parser & Validators
Komponen paling kritis. Semua agent bergantung padanya.

Strategies:
1. Direct JSON parse
2. Extract dari ```json ... ``` markdown block
3. Cari { ... } atau [ ... ] pertama dari string
4. Return None jika semua gagal
"""

import json
import re
import logging

logger = logging.getLogger("auditbot.parser")


def safe_parse_json(text: str, max_retries: int = 3) -> dict | None:
    """
    Extract JSON dari output LLM yang mungkin kotor.
    LLM kadang tambah markdown, teks pembuka, dsb.

    Strategy:
    1. Coba parse langsung
    2. Coba extract dari ```json ... ``` block
    3. Coba cari { ... } atau [ ... ] pertama
    4. Return None jika semua gagal
    """
    if not text:
        logger.warning("safe_parse_json: received empty/None text input")
        return None

    # Strategy 1: direct parse
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    # Strategy 2: extract dari markdown code block
    match = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError as e:
            logger.debug(f"Strategy 2 (markdown block) failed: {e}")
    
    # Strategy 2b: response starts with ```json but closing ``` is missing/truncated
    match = re.search(r'```(?:json)?\s*(\{[\s\S]*\})', text)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError as e:
            logger.debug(f"Strategy 2b (missing closing) failed: {e}")
    
    # Strategy 2c: strip leading ```json and trailing text
    cleaned = re.sub(r'^```(?:json)?\s*', '', text.strip())
    cleaned = re.sub(r'\s*```\s*$', '', cleaned)
    if cleaned != text.strip():
        try:
            return json.loads(cleaned.strip())
        except json.JSONDecodeError as e:
            logger.debug(f"Strategy 2c (strip backticks) failed: {e}")

    # Strategy 3: cari JSON object pertama
    match = re.search(r'(\{[\s\S]*\})', text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError as e:
            logger.debug(f"Strategy 3 (first object) failed: {e}")

    # Strategy 3b: cari JSON array pertama
    match = re.search(r'(\[[\s\S]*\])', text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError as e:
            logger.debug(f"Strategy 3b (first array) failed: {e}")

    logger.error(f"safe_parse_json: ALL strategies failed. Raw text (first 500 chars): {text[:500]}")
    return None


def validate_issue_report(data: dict) -> bool:
    """Minimal validation — pastikan field kritis ada."""
    if not data or "issues" not in data:
        logger.warning(f"validate_issue_report: missing 'issues' key. Keys present: {list(data.keys()) if data else 'None'}")
        return False
    for i, issue in enumerate(data["issues"]):
        required = ["type", "table", "severity"]
        missing = [k for k in required if k not in issue]
        if missing:
            logger.warning(f"validate_issue_report: issue #{i} missing fields: {missing}")
            return False
    return True


def validate_action_plan(data: dict) -> bool:
    """Minimal validation untuk ActionPlan."""
    if not data or "actions" not in data:
        logger.warning(f"validate_action_plan: missing 'actions' key. Keys present: {list(data.keys()) if data else 'None'}")
        return False
    for i, action in enumerate(data["actions"]):
        if "sql" not in action:
            logger.warning(f"validate_action_plan: action #{i} missing 'sql' field")
            return False
    return True
