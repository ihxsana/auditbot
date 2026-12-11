# DB-Doc — Rule-only Evaluation Report

## Status

- **Treatment:** Rule-only (Reference Rule Catalog V1)
- **Dataset:** `dbdoc-postgresql-holdout-v2`
- **Execution status:** `completed`
- **Completed case-runs:** 14/14
- **Failed case-runs:** 0
- **Repetitions:** 1 (appropriate because Rule-only is deterministic)
- **Database writes / remediation SQL:** none; this was an offline, read-only DDL evaluation.

## Frozen Evaluation Boundary

- The dataset was sealed before execution. Each DDL and label file is bound by SHA-256 in `manifest.sealed.json`.
- The harness records the frozen Rule Catalog V1, evaluator implementation, matching policy, and prompt snapshot.
- The result below is an evaluation artifact, not a post-hoc label adjustment. The dataset and Rule V1 were not edited during this run.

## Aggregate Metrics

| Metric | Result |
|---|---:|
| True positive (TP) | 52 |
| False positive (FP) | 1 |
| False negative (FN) | 2 |
| Micro precision | 98.11% |
| Micro recall | 96.30% |
| Micro F1-score | **97.20%** |
| Macro F1-score | 69.65% |

## Per-Category Results

| Category | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| `duplicate_index` | 12 | 0 | 0 | 100.00% | 100.00% | 100.00% |
| `invalid_foreign_key_target` | 21 | 1 | 2 | 95.45% | 91.30% | 93.33% |
| `missing_primary_key` | 19 | 0 | 0 | 100.00% | 100.00% | 100.00% |

## Uncertainty Estimate

Schema-level bootstrap micro-F1 (95% CI, 2000 resamples, fixed seed `20260804`): **97.20%** [**94.55%**, **100.00%**].

## Per-Schema Results

| Schema | TP | FP | FN | Precision | Recall | F1 | Duration |
|---|---:|---:|---:|---:|---:|---:|---:|
| `V2-01` | 0 | 0 | 0 | 0.00% | 0.00% | 0.00% | 0.0030s |
| `V2-02` | 4 | 0 | 0 | 100.00% | 100.00% | 100.00% | 0.0039s |
| `V2-03` | 5 | 0 | 0 | 100.00% | 100.00% | 100.00% | 0.0037s |
| `V2-04` | 0 | 0 | 0 | 0.00% | 0.00% | 0.00% | 0.0042s |
| `V2-05` | 5 | 1 | 0 | 83.33% | 100.00% | 90.91% | 0.0042s |
| `V2-06` | 2 | 0 | 0 | 100.00% | 100.00% | 100.00% | 0.0033s |
| `V2-07` | 0 | 0 | 0 | 0.00% | 0.00% | 0.00% | 0.0029s |
| `V2-08` | 5 | 0 | 0 | 100.00% | 100.00% | 100.00% | 0.0022s |
| `V2-09` | 6 | 0 | 0 | 100.00% | 100.00% | 100.00% | 0.0025s |
| `V2-10` | 0 | 0 | 0 | 0.00% | 0.00% | 0.00% | 0.0023s |
| `V2-11` | 5 | 0 | 1 | 100.00% | 83.33% | 90.91% | 0.0026s |
| `V2-12` | 7 | 0 | 0 | 100.00% | 100.00% | 100.00% | 0.0025s |
| `V2-13` | 6 | 0 | 0 | 100.00% | 100.00% | 100.00% | 0.0027s |
| `V2-14` | 7 | 0 | 1 | 100.00% | 87.50% | 93.33% | 0.0030s |

## Interpretation

- Rule Category V1 produced a micro F1-score of **97.20%** on this sealed 14-schema holdout.
- All error is concentrated in `invalid_foreign_key_target` (1 FP; 2 FN).
- `missing_primary_key` and `duplicate_index` were fully recovered in this execution, based on the sealed labels.
- This document reports the deterministic baseline only. It must not be used to claim comparative superiority until LLM-only and Hybrid are executed against the same sealed manifest under their frozen configurations.
- The sealed labels must not be edited in response to these results. Any future implementation change requires a new experiment version rather than overwriting this artifact.

## Evidence References

- Sealed manifest: `/home/ihxsan/projects/DB-Doc/auditbot/experiments/Holdout_v2/manifest.sealed.json`
- Rule-only raw artifact: `/home/ihxsan/projects/DB-Doc/auditbot/experiments/Holdout_v2/runs/rule-20260805T100628Z-56ec7461.json`
- Dataset status: `sealed`
- Artifact ID: `rule-20260805T100628Z-56ec7461`
- Manifest SHA-256: `b622175651a99f089dddb828f69797a47a2ec30e6c46840b2edc1fe871b47ea0`
- Reference catalog: `postgresql-reference-rule-catalog` v1.0.0
- Rule runner SHA-256: `53d60f1aef21b920577fadd4df989b92cce04c4949dd55cbf44786000a8f8512`
- Evaluator SHA-256: `d7881757dd2524f19d06aefd4eec40ee1d03e357af6fad76ad3325fc4de1c90d`

---

Generated from the append-only raw artifact on 2026-08-05T10:07:33.329188+00:00.
