# Phase 7C — Normalized Bulk Insert Comparison

> **Historical Phase 7C result.** These measurements use the former five-adapter suite, including Drizzle and Raw Node.js `pg`; they are not Phase 8A samples and must not be pooled or directly ranked with the current four-adapter suite. The latest Phase 8A normalized smoke is a separate, single-iteration correctness run and provides no statistical comparison.

## Scope and status

This is a normalized-mode comparison only. Five rounds were run with 100 measured iterations and 10 warmups per adapter and bulk size, using seed `20261117`, the official wrapper, standard telemetry, and Python `tracemalloc`. All five archives passed validation; all five adapters reported successful correctness checks for sizes 100, 1,000, and 5,000. This does not complete the full Phase 7C campaign: idiomatic all-size rounds have not been run, and the frozen database-name discrepancy remains unresolved.

Each adapter/size has 500 raw latency samples across five independent rounds. The displayed median is the median of the five round medians. Its interval is a 20,000-replicate 95% percentile cluster bootstrap over those five round medians (seed `20261121`). p95 is the nearest-rank 95th percentile of all 500 measured samples. Times are milliseconds; lower is better descriptively.

## Results

| Adapter | Bulk rows | Median latency | 95% bootstrap CI for median | Pooled p95 |
|---|---:|---:|---:|---:|
| Pyzzel | 100 | 13.275 | 11.075–19.223 | 19.960 |
| SQLAlchemy | 100 | 32.908 | 28.342–54.630 | 58.421 |
| Drizzle | 100 | 6.796 | 6.334–9.852 | 10.585 |
| Raw Psycopg 3 | 100 | 11.452 | 9.523–16.731 | 17.421 |
| Raw Node.js pg | 100 | 4.573 | 4.331–7.015 | 8.162 |
| Pyzzel | 1,000 | 89.618 | 78.865–158.187 | 168.209 |
| SQLAlchemy | 1,000 | 276.883 | 236.199–442.502 | 458.188 |
| Drizzle | 1,000 | 27.861 | 23.809–43.265 | 47.245 |
| Raw Psycopg 3 | 1,000 | 77.020 | 67.467–151.245 | 156.935 |
| Raw Node.js pg | 1,000 | 10.547 | 9.396–16.856 | 18.202 |
| Pyzzel | 5,000 | 438.428 | 376.466–701.530 | 716.547 |
| SQLAlchemy | 5,000 | 1,316.518 | 1,131.765–2,108.989 | 2,162.008 |
| Drizzle | 5,000 | 127.470 | 108.630–196.436 | 210.312 |
| Raw Psycopg 3 | 5,000 | 378.961 | 326.349–615.489 | 634.022 |
| Raw Node.js pg | 5,000 | 39.469 | 37.353–63.282 | 69.078 |

These results describe only the normalized bulk-insert workload. They do not establish an overall adapter winner, do not compare idiomatic mode, and should not be treated as final Phase 7C conclusions until the remaining campaign and configuration discrepancy are resolved.

## Round archives

- Round 1: `results/20261120T194730Z_normalized_80d1cf89`
- Round 2: `results/20261120T195710Z_normalized_8564e368`
- Round 3: `results/20261120T200255Z_normalized_b8276fdf`
- Round 4: `results/20261121T171818Z_normalized_78d2d726`
- Round 5: `results/20261121T172445Z_normalized_85e2ed76`

The frozen configuration names database `pyzzel_test`; the configured running container provided `pyzzle_test`. The latter was used for these runs. Resolve this mismatch before treating the results as final campaign evidence.

The Phase 8A normalized smoke was later run against `pyzzel_benchmark`. That separate database/run does not retroactively resolve or alter the historical Phase 7C configuration discrepancy documented above.
