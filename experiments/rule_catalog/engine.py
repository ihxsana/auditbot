"""Small, dependency-free reference baseline for schema-only experiments.

This module is intentionally independent from ``agents/`` and ``tests/test_schemas.py``.
It contains no benchmark fixture names, no inferred foreign keys, and no organization
policies. Rule provenance and scope are stored in ``catalog.v1.json``.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Iterable


_CATALOG_PATH = Path(__file__).with_name("catalog.v1.json")
_CREATE_TABLE_RE = re.compile(
    r"\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:\"?[\w]+\"?\.)?\"?([\w]+)\"?\s*\(",
    re.IGNORECASE,
)
_CREATE_INDEX_RE = re.compile(
    r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?\"?([\w]+)\"?\s+"
    r"ON\s+(?:\"?[\w]+\"?\.)?\"?([\w]+)\"?\s*\(([^)]*)\)",
    re.IGNORECASE,
)
_UNIQUE_INDEX_RE = re.compile(
    r"\bCREATE\s+UNIQUE\s+INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?\"?[\w]+\"?\s+"
    r"ON\s+(?:\"?[\w]+\"?\.)?\"?([\w]+)\"?\s*\(\s*\"?([\w]+)\"?\s*\)([^;]*);",
    re.IGNORECASE,
)
_TABLE_FK_RE = re.compile(
    r"\bFOREIGN\s+KEY\s*\(\s*\"?([\w]+)\"?\s*\)\s*REFERENCES\s+"
    r"(?:\"?[\w]+\"?\.)?\"?([\w]+)\"?\s*\(\s*\"?([\w]+)\"?\s*\)",
    re.IGNORECASE,
)
_INLINE_FK_RE = re.compile(
    r"^\s*\"?([\w]+)\"?\s+.+?\bREFERENCES\s+(?:\"?[\w]+\"?\.)?"
    r"\"?([\w]+)\"?\s*\(\s*\"?([\w]+)\"?\s*\)",
    re.IGNORECASE | re.DOTALL,
)


@dataclass(frozen=True)
class Finding:
    rule_id: str
    issue_type: str
    severity: str
    table: str
    column: str | None
    message: str
    evidence_urls: tuple[str, ...]


@dataclass(frozen=True)
class ForeignKey:
    column: str
    target_table: str
    target_column: str


@dataclass(frozen=True)
class TableSchema:
    name: str
    primary_key_columns: frozenset[str]
    unique_columns: frozenset[str]
    foreign_keys: tuple[ForeignKey, ...]


def load_catalog(path: str | Path | None = None) -> dict:
    """Load the versioned catalog without touching product configuration."""
    catalog_path = Path(path) if path else _CATALOG_PATH
    with catalog_path.open(encoding="utf-8") as handle:
        return json.load(handle)


def evaluate_ddl(ddl: str, *, include_advisories: bool = False) -> list[Finding]:
    """Evaluate DDL with the frozen v1 catalog.

    ``include_advisories`` makes Tier C visible. It is disabled by default so
    workload-dependent guidance cannot alter the core experimental baseline.
    """
    catalog = load_catalog()
    rules = {rule["id"]: rule for rule in catalog["rules"]}
    normalized_ddl = _strip_sql_comments(ddl)
    tables = _parse_tables(normalized_ddl)
    indexes = _parse_indexes(normalized_ddl)
    unique_index_columns = _parse_nonpartial_unique_index_columns(normalized_ddl)
    findings: list[Finding] = []

    for table in tables.values():
        if not table.primary_key_columns:
            findings.append(_finding(
                rules["R-B01"],
                table.name,
                None,
                f"Table '{table.name}' does not declare a PRIMARY KEY.",
            ))

        for fk in table.foreign_keys:
            target = tables.get(fk.target_table)
            if target is None:
                findings.append(_finding(
                    rules["R-A01"],
                    table.name,
                    fk.column,
                    f"Foreign key '{table.name}.{fk.column}' references absent table "
                    f"'{fk.target_table}'.",
                ))
                continue
            candidate_key_columns = (
                set(target.primary_key_columns)
                | set(target.unique_columns)
                | unique_index_columns.get(target.name, set())
            )
            if fk.target_column not in candidate_key_columns:
                findings.append(_finding(
                    rules["R-A02"],
                    table.name,
                    fk.column,
                    f"Foreign key '{table.name}.{fk.column}' references "
                    f"'{fk.target_table}.{fk.target_column}', which has no PRIMARY KEY "
                    "or non-partial UNIQUE constraint/index in the supplied DDL.",
                ))
            if include_advisories and not _has_leading_index(table, indexes, fk.column):
                findings.append(_finding(
                    rules["R-C01"],
                    table.name,
                    fk.column,
                    f"Referencing foreign-key column '{table.name}.{fk.column}' has no "
                    "declared leading index. Review workload before adding one.",
                ))

    for table_name, columns, index_names in _duplicate_indexes(indexes):
        findings.append(_finding(
            rules["R-B02"],
            table_name,
            ", ".join(columns),
            f"Secondary indexes {', '.join(index_names)} duplicate the exact key "
            f"sequence on '{table_name}({', '.join(columns)})'.",
        ))

    return sorted(findings, key=lambda item: (item.rule_id, item.table, item.column or ""))


def _finding(rule: dict, table: str, column: str | None, message: str) -> Finding:
    return Finding(
        rule_id=rule["id"],
        issue_type=rule["issue_type"],
        severity=rule["severity"],
        table=table,
        column=column,
        message=message,
        evidence_urls=tuple(item["url"] for item in rule["evidence"]),
    )


def _strip_sql_comments(ddl: str) -> str:
    return re.sub(r"--[^\n]*", "", ddl)


def _parse_tables(ddl: str) -> dict[str, TableSchema]:
    tables: dict[str, TableSchema] = {}
    for match in _CREATE_TABLE_RE.finditer(ddl):
        table_name = match.group(1).lower()
        body = _balanced_body(ddl, match.end() - 1)
        if body is None:
            continue
        definitions = _split_top_level(body)
        primary_key_columns: set[str] = set()
        unique_columns: set[str] = set()
        foreign_keys: list[ForeignKey] = []

        for definition in definitions:
            normalized = definition.strip()
            primary_key_columns.update(_constraint_columns(normalized, "PRIMARY\\s+KEY"))
            unique_columns.update(_constraint_columns(normalized, "UNIQUE"))
            if re.search(r"\bPRIMARY\s+KEY\b", normalized, re.IGNORECASE):
                column_name = _leading_identifier(normalized)
                if column_name:
                    primary_key_columns.add(column_name)
            if re.search(r"\bUNIQUE\b", normalized, re.IGNORECASE):
                column_name = _leading_identifier(normalized)
                if column_name and not re.match(r"^(CONSTRAINT|UNIQUE|PRIMARY)$", column_name, re.IGNORECASE):
                    unique_columns.add(column_name)

            for fk_match in _TABLE_FK_RE.finditer(normalized):
                foreign_keys.append(ForeignKey(
                    column=fk_match.group(1).lower(),
                    target_table=fk_match.group(2).lower(),
                    target_column=fk_match.group(3).lower(),
                ))
            # A table-level ``CONSTRAINT ... FOREIGN KEY`` is already parsed
            # above. Restrict this branch to column-level ``REFERENCES`` so a
            # constraint keyword cannot become a fictitious column name.
            inline_match = None
            if not re.search(r"\bFOREIGN\s+KEY\b", normalized, re.IGNORECASE):
                inline_match = _INLINE_FK_RE.search(normalized)
            if inline_match:
                foreign_keys.append(ForeignKey(
                    column=inline_match.group(1).lower(),
                    target_table=inline_match.group(2).lower(),
                    target_column=inline_match.group(3).lower(),
                ))

        tables[table_name] = TableSchema(
            name=table_name,
            primary_key_columns=frozenset(primary_key_columns),
            unique_columns=frozenset(unique_columns),
            foreign_keys=tuple(_deduplicate_foreign_keys(foreign_keys)),
        )
    return tables


def _parse_indexes(ddl: str) -> dict[tuple[str, tuple[str, ...]], list[str]]:
    indexes: dict[tuple[str, tuple[str, ...]], list[str]] = {}
    for match in _CREATE_INDEX_RE.finditer(ddl):
        name = match.group(1).lower()
        table = match.group(2).lower()
        columns = tuple(_normalize_identifier(item) for item in match.group(3).split(","))
        if not columns or not all(columns):
            continue
        indexes.setdefault((table, columns), []).append(name)
    return indexes


def _parse_nonpartial_unique_index_columns(ddl: str) -> dict[str, set[str]]:
    """Return candidate-key columns backed by non-partial unique indexes."""
    candidate_keys: dict[str, set[str]] = {}
    for match in _UNIQUE_INDEX_RE.finditer(ddl):
        table = match.group(1).lower()
        column = match.group(2).lower()
        trailing_clause = match.group(3)
        if re.search(r"\bWHERE\b", trailing_clause, re.IGNORECASE):
            continue
        candidate_keys.setdefault(table, set()).add(column)
    return candidate_keys


def _duplicate_indexes(indexes: dict[tuple[str, tuple[str, ...]], list[str]]) -> Iterable[tuple[str, tuple[str, ...], list[str]]]:
    for (table, columns), names in indexes.items():
        if len(names) > 1:
            yield table, columns, names


def _has_leading_index(
    table: TableSchema,
    indexes: dict[tuple[str, tuple[str, ...]], list[str]],
    column: str,
) -> bool:
    if column in table.primary_key_columns or column in table.unique_columns:
        return True
    return any(table_name == table.name and columns[0] == column for table_name, columns in indexes)


def _balanced_body(text: str, opening_paren_index: int) -> str | None:
    depth = 0
    for index, char in enumerate(text[opening_paren_index:], start=opening_paren_index):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return text[opening_paren_index + 1:index]
    return None


def _split_top_level(body: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    in_single_quote = False
    in_double_quote = False
    for char in body:
        if char == "'" and not in_double_quote:
            in_single_quote = not in_single_quote
        elif char == '"' and not in_single_quote:
            in_double_quote = not in_double_quote
        elif char == "(" and not in_single_quote and not in_double_quote:
            depth += 1
        elif char == ")" and not in_single_quote and not in_double_quote:
            depth -= 1
        if char == "," and depth == 0 and not in_single_quote and not in_double_quote:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    if current:
        parts.append("".join(current))
    return parts


def _constraint_columns(definition: str, keyword: str) -> set[str]:
    match = re.search(rf"\b{keyword}\s*\(([^)]*)\)", definition, re.IGNORECASE)
    if not match:
        return set()
    return {_normalize_identifier(item) for item in match.group(1).split(",") if _normalize_identifier(item)}


def _leading_identifier(definition: str) -> str | None:
    match = re.match(r"\s*\"?([\w]+)\"?\b", definition)
    return match.group(1).lower() if match else None


def _normalize_identifier(identifier: str) -> str:
    return identifier.strip().strip('"').lower()


def _deduplicate_foreign_keys(foreign_keys: Iterable[ForeignKey]) -> list[ForeignKey]:
    seen: set[tuple[str, str, str]] = set()
    unique: list[ForeignKey] = []
    for foreign_key in foreign_keys:
        key = (foreign_key.column, foreign_key.target_table, foreign_key.target_column)
        if key not in seen:
            seen.add(key)
            unique.append(foreign_key)
    return unique