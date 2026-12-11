# DB-Doc — Holdout V2 Comparative Evaluation

## Evaluation Status

- **Dataset:** `dbdoc-postgresql-holdout-v2-cv-gpt-5.6-terra`
- **Dataset status:** `sealed`
- **Model treatment configuration:** `9router` / `CV/gpt-5.6-terra` / temperature `0.0` / timeout `600s`.
- **Cases:** 14 PostgreSQL DDL schemas, executed serially once per treatment.
- **Rule-only:** deterministic; one repetition is sufficient.
- **LLM-only and Hybrid:** one recorded repetition each. These are factual single-run results; additional independent repetitions are needed before claiming a stable mean or statistically robust difference.
- **Database writes/remediation:** none. All treatments were offline, read-only DDL evaluations.

## Aggregate Comparison

| Treatment | Completed | Failed | TP | FP | FN | Precision | Recall | Micro F1 | Macro F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule-only (Rule V1) | 14/14 | 0 | 52 | 1 | 2 | 98.11% | 96.30% | **97.20%** | 69.65% |
| LLM-only (Terra) | 14/14 | 0 | 53 | 1 | 1 | 98.15% | 98.15% | **98.15%** | 70.30% |
| Hybrid (Terra + Rule V1) | 14/14 | 0 | 53 | 1 | 1 | 98.15% | 98.15% | **98.15%** | 70.30% |

## Per-Category Comparison

| Category | Rule-only TP/FP/FN | LLM-only TP/FP/FN | Hybrid TP/FP/FN |
|---|---:|---:|---:|
| `duplicate_index` | 12/0/0 | 12/0/0 | 12/0/0 |
| `invalid_foreign_key_target` | 21/1/2 | 22/1/1 | 22/1/1 |
| `missing_primary_key` | 19/0/0 | 19/0/0 | 19/0/0 |

## Observed Treatment Difference

- LLM-only and Hybrid each improved over Rule-only by **1 TP**, reducing FN from 2 to 1 and improving micro F1 from **97.20%** to **98.15%**.
- The gain is confined to `invalid_foreign_key_target`.
- Hybrid is not a fallback result: its raw output contains 53 `hybrid` findings (exact LLM+Rule agreement) and 1 `llm` finding retained only from the LLM branch.
- Exact detection-signature overlap: Rule ∩ LLM = 52, Rule-only detections = 0, LLM-only detections = 1.
- One remaining false positive is shared by all treatments; one remaining false negative is shared by LLM-only and Hybrid. These are observations from the sealed labels, not grounds to change labels post hoc.

## Per-Schema Differences

| Schema | Rule TP/FP/FN | LLM TP/FP/FN | Hybrid TP/FP/FN |
|---|---:|---:|---:|
| `V2-01` | 0/0/0 | 0/0/0 | 0/0/0 |
| `V2-02` | 4/0/0 | 4/0/0 | 4/0/0 |
| `V2-03` | 5/0/0 | 5/0/0 | 5/0/0 |
| `V2-04` | 0/0/0 | 0/0/0 | 0/0/0 |
| `V2-05` | 5/1/0 | 5/1/0 | 5/1/0 |
| `V2-06` | 2/0/0 | 2/0/0 | 2/0/0 |
| `V2-07` | 0/0/0 | 0/0/0 | 0/0/0 |
| `V2-08` | 5/0/0 | 5/0/0 | 5/0/0 |
| `V2-09` | 6/0/0 | 6/0/0 | 6/0/0 |
| `V2-10` | 0/0/0 | 0/0/0 | 0/0/0 |
| `V2-11` | 5/0/1 | 6/0/0 | 6/0/0 |
| `V2-12` | 7/0/0 | 7/0/0 | 7/0/0 |
| `V2-13` | 6/0/0 | 6/0/0 | 6/0/0 |
| `V2-14` | 7/0/1 | 7/0/1 | 7/0/1 |

## Evidence and Reproducibility

- Terra sealed manifest: `/home/ihxsan/projects/DB-Doc/auditbot/experiments/Holdout_v2/manifest.terra.sealed.json`
- Dataset configuration in manifest: provider `9router`, model `CV/gpt-5.6-terra`, timeout `600s`.
- Rule-only artifact: `/home/ihxsan/projects/DB-Doc/auditbot/experiments/Holdout_v2/runs_terra/rule-20260805T112035Z-b0ff054a.json`
- LLM-only artifact: `/home/ihxsan/projects/DB-Doc/auditbot/experiments/Holdout_v2/runs_terra/llm-20260805T112412Z-79b44f98.json`
- Hybrid artifact: `/home/ihxsan/projects/DB-Doc/auditbot/experiments/Holdout_v2/runs_terra/hybrid-20260805T112647Z-31b5ffbe.json`
- Manifest SHA-256: `30cec79214cc942343fac13b62402432b243c3b94849cdd69348a83aa5be55a8`
- Rule runner SHA-256: `53d60f1aef21b920577fadd4df989b92cce04c4949dd55cbf44786000a8f8512`
- Evaluator SHA-256: `d7881757dd2524f19d06aefd4eec40ee1d03e357af6fad76ad3325fc4de1c90d`

## Reporting Boundary

- These records support a single-run comparative result under the frozen Terra configuration.
- Do not describe the result as general model superiority or a stable average without more LLM repetitions and a pre-specified aggregation plan.
- Do not change DDL, labels, Rule V1, prompt, runner, or evaluator under this sealed manifest. Any altered configuration requires a new manifest and a new evidence branch.

---

Generated from append-only artifacts on 2026-08-05T11:28:21.341955+00:00.
