# Phase 7C Statistical Benchmark Report

> **Historical Phase 7C report.** This analysis concerns the former five-adapter suite and its preserved archives only. The Phase 8A normalized smoke (four Python adapters, one iteration, 23 workloads) is not a statistical sample, does not resolve historical Phase 7 configuration concerns, and is not included in any Phase 7 calculations. Phase 8A idiomatic smoke and statistical runs remain outstanding.

**Status: INCOMPLETE — no final statistical conclusions or adapter ranking.**

## Executive summary

The official wrapper completed five normalized and five idiomatic primary rounds. All ten archives passed validation, covering all five adapters and all 23 workload names with 100 measured iterations per workload in each round. Correctness checks passed, no wrapper failures were recorded, and concurrency client-error totals were zero in these ten primary archives.

The frozen configuration also requires bulk-insert sizes 100, 1,000, and 5,000. The ten primary archives contain only size 1,000. Five normalized and five idiomatic all-size follow-up archives now pass validation.

Because the required all-size dataset is incomplete—and the configured database name differs from the database actually used—this is a progress report, not a final statistical analysis.

## Validation and sample counts

| Dataset | Archives | Adapters | Workloads | Measured samples | Result |
|---|---:|---:|---:|---:|---|
| Normalized primary rounds | 5/5 | 5 | 23 per adapter/round | 500 per adapter/workload | Validated; bulk size 1,000 only |
| Idiomatic primary rounds | 5/5 | 5 | 23 per adapter/round | 500 per adapter/workload | Validated; bulk size 1,000 only |
| Normalized all-size follow-up | 5/5 | 5 | Bulk sizes 100, 1,000, 5,000 | 500 per adapter/size | Validated; normalized subset complete |
| Idiomatic all-size follow-up | 5/5 | 5 | Bulk sizes 100, 1,000, 5,000 | 500 per adapter/size | Validated; idiomatic subset complete |

The primary set contains 57,500 latency observations per mode (115,000 total) across its 23 workload names. Within each mode, each adapter/workload has 500 observations across five independent archives. Each all-size set adds five rounds of 100 observations per adapter at each of bulk sizes 100, 1,000, and 5,000. The normalized and idiomatic bulk comparisons are summarized separately in [PHASE7C_NORMALIZED_COMPARISON.md](PHASE7C_NORMALIZED_COMPARISON.md) and [PHASE7C_IDIOMATIC_COMPARISON.md](PHASE7C_IDIOMATIC_COMPARISON.md); neither by itself is a complete overall-campaign analysis.

The primary archives report zero wrapper failures and zero concurrency client errors. Their correctness checks and telemetry passed archive validation. All ten all-size archives report zero wrapper failures and passed archive validation. No samples from smoke runs or interrupted/empty attempts are included.

## Primary round archives

**Normalized**

- Round 1: `results/20261120T175817Z_normalized_e073c166`
- Round 2: `results/20261120T181609Z_normalized_bd431741`
- Round 3: `results/20261120T182430Z_normalized_8a4c9f79`
- Round 4: `results/20261120T183307Z_normalized_bfb27e08`
- Round 5: `results/20261120T184059Z_normalized_41f57135`

**Idiomatic**

- Round 1: `results/20261120T184836Z_idiomatic_524988cc`
- Round 2: `results/20261120T185303Z_idiomatic_237873de`
- Round 3: `results/20261120T185739Z_idiomatic_f426b4d5`
- Round 4: `results/20261120T190305Z_idiomatic_48258aa6`
- Round 5: `results/20261120T190910Z_idiomatic_46d71bf9`

**Normalized all-size follow-up**

- Round 1: `results/20261120T194730Z_normalized_80d1cf89`
- Round 2: `results/20261120T195710Z_normalized_8564e368`
- Round 3: `results/20261120T200255Z_normalized_b8276fdf`
- Round 4: `results/20261121T171818Z_normalized_78d2d726`
- Round 5: `results/20261121T172445Z_normalized_85e2ed76`

**Idiomatic all-size follow-up**

- Round 1: `results/20261121T175706Z_idiomatic_c789c26e`
- Round 2: `results/20261121T180330Z_idiomatic_018478c4`
- Round 3: `results/20261121T181158Z_idiomatic_d5630828`
- Round 4: `results/20261121T181917Z_idiomatic_33284f64`
- Round 5: `results/20261121T182741Z_idiomatic_8f5cbc72`

These archives are preserved separately; none overwrites the earlier primary archives.

## Configuration and deviations

- The wrapper used 100 iterations, 10 warmups, seed `20261117`, enabled telemetry, and enabled Python `tracemalloc`. All standard archives identify the standard profile and were accepted by the archive validator.
- Preflight observed PostgreSQL 17.11, `READ COMMITTED`, `synchronous_commit=on`, and `jit=on`.
- The frozen document names database `pyzzel_test`; the running container's configured database was `pyzzle_test` (the differently spelled name). The former did not exist; the latter was the reachable database used. This configuration discrepancy must be reconciled before accepting final results.
- The initial primary archives were run without `ORM_BENCH_WORKLOAD_FILTER`, so the runner executed only the default 1,000-row bulk case. This did not satisfy the frozen 100/1,000/5,000 size requirement. The later normalized follow-up used `ORM_BENCH_WORKLOAD_FILTER=bulk_insert_100,bulk_insert_1000,bulk_insert_5000` and separately validated the three size cases.
- No benchmark implementation or Pyzzel production code was changed for this campaign.

## Measurement interpretation

The separate normalized and idiomatic bulk-only reports include per-size medians, pooled p95, and round-cluster bootstrap intervals. No full-campaign summary or overall speed ranking is reported: the database-name discrepancy must be resolved before accepting final results. A full analysis must use five independent, validated rounds with all required workload sizes in both modes, bootstrap at the independent-round level, and retain raw samples. Existing measurement limitations remain documented in [PHASE7C_CONFIGURATION.md](PHASE7C_CONFIGURATION.md), including SQLAlchemy timing boundaries, comparable materialization timing, server execution timing, Python RSS, and Python/Node telemetry differences.

## Remaining work

1. Resolve the frozen database-name discrepancy and confirm the intended database configuration.
2. Validate all required campaign archives together after the database-name discrepancy is resolved.
3. Calculate the full per-workload median, mean, p95, standard deviation, throughput where applicable, and round-cluster bootstrap confidence intervals across both modes.
4. Produce the final statistical summary and failure/anomaly log only after the full dataset is accepted.
