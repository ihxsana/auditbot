# Reference Rule Catalog v1

This directory defines a small, versioned rule-only baseline for the thesis
experiment. It is deliberately separate from `agents/`, product UI code, and
the internal development fixtures in `tests/test_schemas.py`.

## Scope

- PostgreSQL-style `CREATE TABLE` and `CREATE INDEX` DDL.
- Explicit foreign-key declarations only.
- Schema-level findings only; `INSERT` values and data-quality checks are out
  of scope.
- Rule provenance, tier, severity, and limitations are frozen in
  `catalog.v1.json`.

## Profiles

- **Core:** Tier A integrity checks and Tier B broadly applicable schema
  quality checks. This is the default rule-only experimental baseline.
- **Advisory:** Tier C workload- or policy-dependent guidance. It is opt-in
  (`include_advisories=True`) and must be reported separately from core F1.

## Deliberate exclusions from v1

Naming style, required `NOT NULL`, business identifiers, enum values, numeric
range checks, timestamp defaults, inferred foreign keys, and dirty-data checks
are not universal schema defects. They may become a separately frozen policy
profile only after each rule has an explicit source and independent validation.

## Run

```bash
PYTHONPATH=. .venv/bin/python -m unittest experiments.rule_catalog.tests.test_engine -v
```