# Port-group PrvTel experiment (Sunghyun, 2026-11-13) — offline, non-private

**Change:** ports become categorical port groups (56 listed services + 4 range buckets) and PROTOCOL a
categorical, instead of Word2Vec embeddings + nearest-neighbour inversion. Everything else identical to
`native_nonprivate_seed42` (GMM_log transforms, vae_corr 512/32, lr 5e-4, batch 128, **200 epochs**).
Trained on CPU (~20 min/seed). Seeds 42 and 43 done; 44 not run.

**Evaluation:** 351 own queries (ports from real top-15 + the contract's *calibration* grids, service
categories, numeric grids). The sealed final suite was never read. Serious = |est−truth| > max(0.5·|est|, floor).
Real archive = the 20k training pilot (same as team; no held-out rows).

| Model | Serious rate | DST category TVD | SRC category TVD | Real services emitted | Distinct ports | Max IN_BYTES | Σ IN_BYTES / real |
|---|---|---|---|---|---|---|---|
| baseline seed42 | 41.0% | 0.405 | 0.284 | 5/32 | 65 | 41,635 | 0.60 |
| baseline seed43 | 32.2% | 0.231 | 0.536 | 8/32 | 78 | 38,929 | 1.06 |
| baseline seed44 | 30.8% | 0.447 | 0.247 | 9/32 | 131 | 43,500 | 0.74 |
| **port-group seed42** | 38.2% | **0.179** | **0.014** | **29/32** | 22,014 | 6,553,396 | **2.82** |
| **port-group seed43** | 40.2% | **0.176** | **0.010** | **31/32** | 22,937 | 6,553,396 | **2.43** |

Real archive: 5,764 distinct ports; max IN_BYTES 30.2M (full data) / 14.66M OUT; 65.8% of real flows go to listed DST ports.

## Reading
- **Fixed:** service coverage and service-mix fidelity. Blind spots (Web, Email, Remote access...) disappear;
  source-side mix becomes almost exact (TVD 0.01).
- **Not fixed:** per-query accuracy. Listed-port queries 26.7% serious vs 26–30% baseline; overall rate in the
  same 31–41% band. Within a category the counts can still be off (DNS real 15.3% vs 5.7%).
- **New side effect:** byte totals overestimated 2.4–2.8× because some rows now hit the GMM_log ceiling
  (6,553,396 bytes) — the tail is no longer cut off but over-shoots. Next step: log_minmax transform or
  ceiling-aware clipping, then re-test.
- Conclusion: port groups are worth keeping for **user-facing service questions** (Studio), but must be
  paired with the byte fix before claiming accuracy gains.
