# Frozen serving API: resource-cost audit

Three sequential process repetitions; development queries only. No oracle/accuracy scoring, final rerun or gate change.

Artifact: `guardtel-dev-consensus-5c10d3f5a60c77e10111`. Platform: `macOS-26.6.2-arm64-arm-64bit`; Python3.12, psutil6.1.0. Hardware reports 10 physical/10 logical CPUs and 16.0 GiB system RAM.

## Latency

| Phase | Samples | Minimum (ms) | Median (ms) | Nearest-rank p95 (ms) | Maximum (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Process creation to /health | 3 | 203.36 | 203.98 | 206.38 | 206.38 |
| First query: model + first role cache | 3 | 6010.95 | 6021.68 | 7510.77 | 7510.77 |
| First query in second role | 3 | 3105.24 | 3131.82 | 3153.07 | 3153.07 |
| Warm development requests | 135 | 87.27 | 91.12 | 94.11 | 98.06 |

The first query includes lazy imports/model loading, five4096-record batches, query/features/gate and HTTP round trip. Warm measurements reuse the sample cache, recompute the answer/features/auxiliary support, and include both Answer and Abstain. A new process does not reset filesystem/OS page caches. Three startup observations do not estimate a stable population tail.

| Warm query category | Samples | Median (ms) | p95 (ms) |
| --- | ---: | ---: | ---: |
| count;arity=1 | 15 | 91.14 | 94.90 |
| sum;arity=1 | 15 | 91.12 | 93.72 |
| mean;arity=1 | 15 | 88.08 | 90.32 |
| count;arity=2 | 15 | 91.10 | 97.14 |
| sum;arity=2 | 15 | 91.97 | 93.71 |
| mean;arity=2 | 15 | 91.82 | 95.26 |
| count;arity=3 | 15 | 91.49 | 94.29 |
| sum;arity=3 | 15 | 91.06 | 94.11 |
| mean;arity=3 | 15 | 91.09 | 98.06 |

## Sampled resident memory

| Process | Main peak (MiB) | Summed tree peak (MiB) | Samples | Largest interval (ms) | Max processes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 580.48 | 580.48 | 561 | 32.31 | 1 |
| 2 | 584.59 | 584.59 | 510 | 33.95 | 1 |
| 3 | 584.34 | 584.34 | 513 | 32.86 | 1 |

RSS is sampled every20ms from psutil `memory_info().rss`, reported in bytes by the [pinned6.1.0 implementation](https://raw.githubusercontent.com/giampaolo/psutil/release-6.1.0/psutil/__init__.py). These are observed resident-set peaks, not exact kernel high-water values, Python heap, unique private memory or RAM exclusively owned by the application. Shared pages can be counted more than once in tree sums. The observer process is excluded.

## Retained storage and environment

| Component | Bytes | Decimal MB |
| --- | ---: | ---: |
| artifacts/model/ | 42,858,364 | 42.858 |
| artifacts/auxiliary/ | 1,170,534 | 1.171 |
| code_configs_docs_manifest | 367,079 | 0.367 |
| Complete49-file bundle | 44,395,977 | 44.396 |

Environment prefix: 42,627 regular-file paths; 1,156,884,874 logical bytes (1.077 GiB); 42,627 unique regular inodes; 1,261,789,184 allocated bytes for those inodes. 1,135 symlinks were not followed.
Environment accounting is separate from the retained bundle. Hardlinks may be shared with conda caches outside the prefix, symlink targets/OS libraries are excluded, and the environment includes development dependencies. Do not interpret the sum as exclusively owned deployment storage or a minimal environment.

![Resource measurements](results/resource_audit_v1/costs.png)

## Scope and reproducibility

The fixed schedule selected the first public calibration query in each aggregate/arity category, warmed each once, then measured five cycles per process:135 warm requests. The second role was filled once per process. No records/labels were used to select queries; no slow requests were removed and repeated response hashes were stable. All three servers were stopped.
The copied serving bundle ran from empty working directories with original-workspace and raw/offline-truth Python reads denied. These checks are not an OS sandbox. No final queries were sent, no oracle answers/errors were read, and all previous final artifacts remain unchanged.
This is a small sequential local benchmark. CPU affinity, power/thermal conditions, hardware isolation and OS page-cache state were not controlled. Timing includes localhost/client overhead and the memory observer adds overhead. No concurrent-throughput, production-SLO, privacy or general portability claim follows. A separate baseline server was not measured; costs cannot be causally assigned solely to the consensus rule.

Protocol: [RESOURCE_AUDIT_PROTOCOL.md](RESOURCE_AUDIT_PROTOCOL.md). The ignored run preserves individual timings/logs; [summary.json](results/resource_audit_v1/summary.json) contains aggregate/per-process resources only. The exporter reads sealed measurements without rerunning requests.
