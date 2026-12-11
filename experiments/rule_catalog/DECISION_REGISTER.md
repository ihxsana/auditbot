# Rule-Catalog Decision Register

This register freezes the scope of the rule-only baseline used in the
comparative experiment. It was prepared before creation of the blind holdout.
It does not use `tests/test_schemas.py`, its expected labels, historical F1,
or any benchmark-specific exclusion.

## Core Profile: evaluated in primary rule-only metric

| Rule ID | Finding | Tier | Basis | Decision |
| --- | --- | --- | --- | --- |
| R-A01 | Explicit FK references an absent table | A | PostgreSQL constraints | Core |
| R-A02 | Explicit FK target lacks candidate key | A | PostgreSQL constraints | Core |
| R-B01 | Table lacks an explicit primary key | B | Skeema `lint-pk` | Core |
| R-B02 | Exact duplicate secondary indexes | B | Skeema `lint-dupe-index`; DbDeo/index-abuse context | Core |

Tier A findings are DDL-integrity checks. Tier B findings are broadly used
schema-quality checks but remain warnings because an architectural exception
can exist.

## Advisory Profile: logged separately, excluded from primary core F1

| Rule ID | Finding | Tier | Basis | Why separate |
| --- | --- | --- | --- | --- |
| R-C01 | Explicit FK referencing column lacks a leading index | C | PostgreSQL documentation | PostgreSQL calls the index "often a good idea", not universally required; workload and composite-index order matter. |

Advisory findings can support descriptive analysis and later sensitivity tests,

## Deferred Policy Profile: not implemented in v1

| Legacy behavior | Classification | Reason for exclusion from core v1 |
| --- | --- | --- |
| camelCase/flatcase and `GLOBAL_FLATCASE_MAP` | Organization naming policy | `snake_case` is a convention, not a relational-integrity requirement. A valid policy profile needs a declared organization standard. |
| required `NOT NULL` for `status`, email, `sku`, etc. | Domain policy | Nullability depends on lifecycle, privacy, optionality, and business meaning. |
| `CHECK` for price, amount, status, capacity, GPA | Domain policy | Valid ranges and enum vocabularies require a domain specification. |
| email or business identifier `UNIQUE` | Domain policy | Natural-key uniqueness differs by tenant, account lifecycle, and data model. |
| financial/boolean fields stored as text | Domain-semantic policy | Names alone cannot prove intended semantics; the baseline must not infer business meaning from keywords. |
| timestamp defaults | Application architecture policy | Applications may intentionally assign timestamps or use triggers. |
| inferred missing FK from `*_id`, camelCase, abbreviation maps | Semantic heuristic | A suffix is not proof of a relationship; the legacy map is benchmark/domain tuned. |
| custom FK maps and table/column exclusions | Benchmark-specific heuristic | These encode known fixtures and must not enter a blind experimental baseline. |

## Explicitly Out of Scope

`dirty_data` analysis parses `INSERT` values and inspects row-level contents.
The thesis experiment is restricted to **schema DDL anomalies**, therefore data
quality, duplicate values, orphaned values, and invalid status values are not
counted in the primary experiment.

Committee voting and DDL-aware filtering are hybrid application mechanisms,
not rule-only baseline rules. They are not invoked by this module. Any future
hybrid evaluation must publish a separate, frozen validator specification.

## Reproducibility Rules

1. Freeze `catalog.v1.json`, `engine.py`, Python version, and matcher before
   the blind holdout is revealed.
2. Do not add an exclusion or change a rule after examining blind results.
3. A change creates `catalog.v2` and starts a distinct experiment round.
4. Report core and advisory metrics separately.
5. Preserve the rule ID with each finding so a reviewer can trace its source,
   tier, scope, and limitation.

## Source Links

- PostgreSQL constraints: https://www.postgresql.org/docs/current/ddl-constraints.html
- Skeema safety checks: https://www.skeema.io/docs/features/safety
- Sharma et al. (2018), *Smelly Relations*, DOI
  https://doi.org/10.1145/3183519.3183529
- DbDeo implementation: https://github.com/tushartushar/DbDeo