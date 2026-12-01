# Pyzzel Performance Benchmark Summary

## Current status — Phase 8A

The active comparison suite has moved to four Python adapters: Pyzzel, SQLAlchemy, Piccolo, and Raw Psycopg 3. Drizzle and Raw Node.js `pg` remain only in the historical Phase 7 archives and must not be mixed with Phase 8A results.

On 2026-12-01, the fresh official normalized smoke completed against PostgreSQL 17.11 in database `pyzzel_benchmark`. It covered all 23 workloads on all four active adapters, used one measured iteration and three warmups, and passed 92 correctness checks. The archive was independently validated: [`normalized Phase 8A smoke`](../comparisons/results/20261130T184407Z_normalized_1f437058/benchmark_results.json). Standard telemetry and Python `tracemalloc` were enabled. This is a wiring/correctness smoke, not performance evidence.

On 2026-12-01, the official idiomatic smoke completed against PostgreSQL 17.11 in `pyzzel_benchmark`: all four active adapters executed all 23 workloads with one measured iteration and three warmups. All 92 correctness checks passed, the archive validated, and standard telemetry with Python `tracemalloc` was enabled. The archive is [`idiomatic Phase 8A smoke`](../comparisons/results/20261130T184119Z_idiomatic_30097e16/benchmark_results.json). Together with the validated normalized smoke, Phase 8A smoke coverage is complete; smoke results establish wiring and correctness only and are not performance evidence. Later-phase fairness and readiness items remain separate. See [`Phase 8A configuration`](../comparisons/PHASE8A_CONFIGURATION.md) and [`workload coverage`](../comparisons/workload_coverage.json) for active-suite details.

## Historical Phase 7 report

The content below records the earlier Phase 7 state. It is retained as historical context and is superseded for current adapter inventory and workload coverage by the Phase 8A status above. Historical results and statistical reports remain unchanged.

## Executive summary and verdict

**PARTIALLY COMPLETE.** The suite covers five adapters and two modes, and now includes three relational smoke workloads. The suite still lacks required CRUD, bulk write, transaction, mixed-request, and concurrency cases. No final statistical runs were performed because Phase 7A coverage is incomplete. Do not infer a performance winner from the smoke artifacts.

## Environment and methodology

- Windows 11, AMD64 Family 25 Model 68 Stepping 1, 16 logical CPUs, approximately 16 GiB RAM.
- Python 3.13.14, Node.js 24.13.0, PostgreSQL 17.11.
- Pyzzel 0.0.1, SQLAlchemy 2.1.9, Drizzle 0.45.4, Psycopg 3.3.9, node-postgres 8.23.1.
- Normalized pool capacity: one; idiomatic pool capacity: ten. These smoke workloads use one client.
- Read committed isolation, synchronous commit on, JIT on. Psycopg prepared statements disabled; node-postgres has no matching automatic-prepare setting.
- Both archives use three warmups, one measured iteration, one independent run, and seed 20261117. Adapter order is randomized. Setup and cleanup are outside timers for the main existing workloads.
- Client timings include application, ORM/driver, protocol, PostgreSQL, and result handling. They are not server-only execution time.
- Exact environment and adapter versions are saved per run. No connection credentials are recorded.

## Correctness and workload status

Both modes passed the five adapters for CRUD roundtrip, filtered SELECT, read-only lookup, rollback, bulk insert (100/1,000/5,000), one-parent relationship load, batched loading (25 parents/100 children), and explicit N+1 loading (25 parents/100 children). Generated IDs were checked against input rows outside the timed insert. Canonical parent/child and base schemas were checked against PostgreSQL catalogs.

The relationship tests use matching returned columns and data. Batched relationship loading intends two SELECTs; N+1 intends 26 SELECTs. These counts are adapter-declared expectations, not observed statement telemetry. SQLAlchemy uses `selectinload` for the batched case and its configured lazy relationship for N+1. Pyzzel uses explicit `.with_()` for batched loading and explicit per-parent queries for N+1; it has no implicit lazy loading. Drizzle and raw drivers use explicit batched or per-parent queries.

| Workload family | Result |
|---|---|
| Combined CRUD | Smoke passed; not directly rankable because returned/materialized values differ |
| Filtered and read-only queries | Smoke passed; no observed query counts |
| Bulk insert | Smoke correctness passed at 100, 1,000, 5,000 rows; performance scaling not established |
| Relationships and N+1 | Smoke correctness passed; timings and query counts are not statistically validated |
| Other bulk operations | Bulk update/delete not implemented |
| Other transactions | Commit-only, multiple writes, constraint rollback, multi-operation rollback, savepoints not implemented |
| Mixed application request | Not implemented |
| Concurrency | Only a one-client baseline; 10 and 50 clients not implemented |

## Normalized and idiomatic findings

Normalized smoke results are stored in [latest normalized raw results](results/20261118T144903Z_normalized_00d2381f/benchmark_results.json) with environment at [normalized environment](results/20261118T144903Z_normalized_00d2381f/benchmark_environment.json). Idiomatic results are stored in [latest idiomatic raw results](results/20261118T145100Z_idiomatic_bd876f83/benchmark_results.json) with environment at [idiomatic environment](results/20261118T145100Z_idiomatic_bd876f83/benchmark_environment.json). Both archives pass `validate_results.py`. An earlier attempt used a misspelled database name before any adapter ran; its diagnostic is preserved in [`run_failure.json`](results/20261118T144019Z_normalized_c3522a43/run_failure.json), and it produced no timing data.

Each workload has one measured sample per adapter in each mode: 50 measured workload samples per mode (10 workloads per adapter, including the three bulk sizes), 100 across the two archives. This is one independent run and is insufficient for ranking, reliable p95/p99 inference, confidence intervals, or statistical significance. The runner now preserves per-run samples and paired run IDs and can calculate bootstrap intervals across at least five independent run medians, but such runs have not been performed. Smoke timings are retained as raw data and are not interpreted here.

## Resource, transaction, and connection observations

The environment captures machine memory capacity, not per-process workload memory. No process CPU, peak memory, pool acquisition wait, active/idle connection counts, connection creation counts, observed SQL statement counts, commit/rollback split, or consistent server-side execution metrics are collected. Backend PID checks confirm reuse for the single-client runs; they do not establish pool scalability.

## Answers to the comparative questions

1. **Pyzzel vs SQLAlchemy, normalized:** inconclusive; smoke-only and incomplete workload coverage.
2. **Pyzzel vs SQLAlchemy, idiomatic:** inconclusive; one sample per workload and idiomatic profiles are separate from normalized comparisons.
3. **Pyzzel vs Drizzle:** inconclusive; cross-language timings also include runtime and driver effects.
4. **Workloads favoring Pyzzel:** not established.
5. **Workloads favoring alternatives:** not established.
6. **Pyzzel overhead vs raw Psycopg:** not estimated reliably.
7. **SQLAlchemy overhead vs raw Psycopg:** not estimated reliably.
8. **Drizzle overhead vs raw node-postgres:** not estimated reliably.
9. **Cause of observed differences:** cannot be attributed from current measurements.
10. **Pyzzel insert scaling from 100 to 5,000 rows:** correctness verified; timing scaling not established.
11. **Pyzzel at 1/10/50 clients:** only one-client smoke; 10/50 not measured.
12. **Concurrency latency growth:** not measured.
13. **Throughput scaling with clients:** not measured.
14. **Pool bottleneck:** not assessed; only backend reuse checked.
15. **Memory by workload size:** not measured.
16. **Already competitive operations:** none can be identified statistically.
17. **Largest performance gaps:** not established.
18. **Statistically meaningful differences:** none established.
19. **Inconclusive findings:** all comparative speed and scalability questions.
20. **Future optimization focus:** first complete equivalent workloads and instrumentation; then perform repeated comparisons before choosing optimization targets.

## Remaining work and reports

Coverage by workload/mode/adapter is in [`workload_coverage.json`](workload_coverage.json); the pre-implementation audit is [`gap_analysis.md`](gap_analysis.md). The official wrapper and run settings are documented in [`README.md`](README.md). Remaining requirements include separate CRUD operations, bulk update/delete, transaction variants, mixed read/write requests, 10/50-client correctness and performance, observed statement/pool metrics, per-process resource metrics, and at least five independent runs with adequate samples after smoke coverage is complete.

No Pyzzel production code was changed. Historical Phase 1–6 and prior smoke archives were preserved.
