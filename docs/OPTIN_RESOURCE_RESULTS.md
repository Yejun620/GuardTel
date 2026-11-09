# Opt-in reliability API: paired resource results

The new bundle serves consensus by default and the frozen reliability rule only with `--policy reliability`. Its base is byte-identical to the original bundle. Six fresh CPU localhost processes ran in order C/R, R/C, C/R with identical common queries and cache budgets. All measurements are resource/integration checks on approved development requests, with no oracle/accuracy/final scoring.

| Common-workload observation | Default consensus | Opt-in reliability |
| --- | ---: | ---: |
| Startup-to-health median, n=3 (ms) | 276.29 | 275.54 |
| First calibration request median, n=3 (s) | 7.031 | 6.522 |
| Warm request median, n=135 each (ms) | 94.35 | 94.48 |
| Warm nearest-rank p95, n=135 each (ms) | 98.79 | 98.49 |
| First validation-role request median, n=3 (s) | 3.255 | 3.373 |
| Sampled common two-role peak RSS range (MiB) | 580.36–584.78 | 586.08–590.91 |

## Paired warm medians

| Pair | Process order | Consensus median (ms) | Reliability median (ms) | R minus C (ms) |
| --- | --- | ---: | ---: | ---: |
| 1 | consensus then reliability | 91.33 | 94.95 | 3.63 |
| 2 | reliability then consensus | 94.96 | 93.92 | -1.04 |
| 3 | consensus then reliability | 94.50 | 94.89 | 0.40 |

Every process contributes45 timed warm requests: five cycles across COUNT/SUM/MEAN ×arity1/2/3. All repeated responses within each process/mode were identical. Both modes rejected unknown definitions before model loading. The default rejected the new-family definition; the opt-in mode admitted it with the reviewed metadata.

## Additional role and retained bytes

Reliability's third-role first-request median is **3.283s**, n=3. After that extra cache, full-process sampled peak RSS is **593.70–600.78MiB**. These extra requests and samples are excluded from the common two-role comparisons.

The new bundle contains **44,510,787 logical file bytes**, including the unchanged base's **44,395,977bytes** and **114,810 additional bytes** for overlay code, public rule/catalogue/config, guide and outer manifest. The compatible environment remains external and unchanged; this is not exclusive deployment storage or process memory.

## Measurement scope

Three pairs are small desktop observations, not a statistical equivalence result or a production latency/throughput SLO. Alternating order reduces a simple order imbalance but does not reset OS caches or control host load, thermal state or affinity. First requests are process-cold and include model/cache initialization; warm requests recompute synthetic features, auxiliary counts and decisions. Differences include overlay verification/admission/metadata costs, not just score arithmetic.

RSS was sampled at intended20ms intervals with psutil, including descendants. It is not an exact kernel high-water mark, private heap or exclusive physical memory. Tree sums can double-count shared pages. Exact sample gaps/counts, phase peaks, maximum process counts, all categories, minima/maxima and runtime/hardware are in the aggregate JSON; no slow repetition was removed.

Both modes ran from a copied bundle outside the denied workspace, with raw/oracle reads blocked and no source-tree dependency. Servers were stopped after every process. The reliability mode remains explicit opt-in; the original API, scientific results, completed final and submission are unchanged. This measurement provides no additional accuracy or privacy claim.

Source revision: `f6ae73583db8d00f40d67ac50205e00961965d41`. Opt-in artifact: `guardtel-dev-optin-7f692bb1ee7f2b401e03`. Source seal SHA256: `d011b2ad1a76f689c900723071a2e5c05aa34fb1cd3753895d7e54e8a973c905`.

Methods: [resource protocol](OPTIN_RESOURCE_PROTOCOL.md). Usage: [opt-in API guide](OPTIN_API.md). Evidence: [summary.json](results/optin_api_v1/summary.json).
