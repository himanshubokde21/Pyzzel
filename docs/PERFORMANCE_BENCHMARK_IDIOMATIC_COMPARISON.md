# Phase 7C — Idiomatic Bulk Insert Comparison

> **Historical Phase 7C result.** These measurements use the former five-adapter suite, including Drizzle and Raw Node.js `pg`; they are not Phase 8A samples and must not be pooled or directly ranked with the current four-adapter suite. The Phase 8A idiomatic smoke is still pending; the completed Phase 8A normalized smoke is a separate correctness-only run.

## Scope and status

This is an idiomatic-mode comparison only. Five rounds were run with 100 measured iterations and 10 warmups per adapter and bulk size, using seed `20261117`, the official wrapper, standard telemetry, and Python `tracemalloc`. All five archives passed validation; all five adapters reported successful correctness checks for sizes 100, 1,000, and 5,000. This does not complete the full Phase 7C campaign: the frozen database-name discrepancy remains unresolved.

Each adapter/size has 500 raw latency samples across five independent rounds. The displayed median is the median of the five round medians. Its interval is a 20,000-replicate 95% percentile cluster bootstrap over those five round medians (seed `20261121`). p95 is the nearest-rank 95th percentile of all 500 measured samples. Times are milliseconds; lower is better descriptively.

## Results

| Adapter | Bulk rows | Median latency | 95% bootstrap CI for median | Pooled p95 |
|---|---:|---:|---:|---:|
| Pyzzel | 100 | 13.242 | 13.046–13.444 | 16.369 |
| SQLAlchemy | 100 | 34.350 | 32.687–43.398 | 48.179 |
| Drizzle | 100 | 4.950 | 4.715–5.266 | 6.833 |
| Raw Psycopg 3 | 100 | 9.490 | 9.157–9.564 | 12.504 |
| Raw Node.js pg | 100 | 2.776 | 2.692–3.157 | 3.763 |
| Pyzzel | 1,000 | 95.030 | 90.350–134.147 | 142.754 |
| SQLAlchemy | 1,000 | 284.920 | 276.017–400.945 | 428.407 |
| Drizzle | 1,000 | 28.290 | 25.312–30.586 | 38.934 |
| Raw Psycopg 3 | 1,000 | 104.205 | 75.729–107.240 | 125.501 |
| Raw Node.js pg | 1,000 | 7.621 | 7.360–10.957 | 12.335 |
| Pyzzel | 5,000 | 622.173 | 440.884–634.233 | 666.914 |
| SQLAlchemy | 5,000 | 1,352.098 | 1,319.091–1,942.457 | 2,034.698 |
| Drizzle | 5,000 | 174.049 | 120.089–177.807 | 195.710 |
| Raw Psycopg 3 | 5,000 | 548.632 | 378.034–558.471 | 619.114 |
| Raw Node.js pg | 5,000 | 30.824 | 29.077–39.489 | 47.946 |

These results describe only idiomatic bulk insertion. They do not establish an overall adapter winner or constitute the complete Phase 7C campaign. The normalized-mode comparison is in [PHASE7C_NORMALIZED_COMPARISON.md](PHASE7C_NORMALIZED_COMPARISON.md).

## Round archives

- Round 1: `results/20261121T175706Z_idiomatic_c789c26e`
- Round 2: `results/20261121T180330Z_idiomatic_018478c4`
- Round 3: `results/20261121T181158Z_idiomatic_d5630828`
- Round 4: `results/20261121T181917Z_idiomatic_33284f64`
- Round 5: `results/20261121T182741Z_idiomatic_8f5cbc72`

The frozen configuration names database `pyzzel_test`; the configured running container provided `pyzzle_test`. The latter was used for these runs. Resolve this mismatch before treating the results as final campaign evidence.

The Phase 8A normalized smoke was later run against `pyzzel_benchmark`. That separate database/run does not retroactively resolve or alter the historical Phase 7C configuration discrepancy documented above.
