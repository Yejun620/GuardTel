# COUNT and byte-sum evidence: development v2

## Implemented

Personal checkout: `/home/yjlee/CSE310-yejun`, branch `yejun/integrated-retention-pilot`.
The original v1 code, profile, policy and results are preserved. The new modules
extend evidence and compare frozen policies without changing v1 semantics.

1. Construct development queries with separate zero/rare/common support strata.
2. Add retained byte-sum projection evidence to count projection evidence.
3. Compare policies at the same number of answered queries, plus frozen cutoff results.
4. Inspect existing seed43/44 saved outputs; fresh full policy repetitions are conditional on initial improvement.

## Workload and information boundary

This is a **reference-informed constructed DEVELOPMENT workload**, not a public
workload, deployment prevalence sample, record-disjoint test, or final result.
Its support strata come from the offline reference. They never enter serving
queries, feature vectors or source selection.

Public candidates use TCP/UDP, 36 fixed service ports plus no-port controls,
and no byte filter or disjoint byte intervals with edges
`0,128,512,1024,4096,16384,65536,infinity`. This creates 74 context families,
592 predicate groups and 1776 COUNT/SUM/MEAN requests before selection.

Every byte variant and all aggregates for the same protocol+port context stay
in one split. Family assignment is stratified by offline context support,
then uses a fixed hash order and 60/20/20 modulo assignment. Up to 24 rare and
24 common predicate groups are selected per split. Zero selection is capped
at the selected positive groups, at most 24. No duplicate query fills a quota.
Selection and split files are saved before the first model prediction.

| Split | Zero groups | Rare groups | Common groups | All aggregate queries |
|---|---:|---:|---:|---:|
| Fit | 24 | 24 | 24 | 216 |
| Calibration | 22 | 13 | 9 | 132 |
| Development assessment | 24 | 13 | 12 | 147 |

COUNT and SUM are primary: assessment has 98 primary requests in 15 families.
MEAN is secondary. Fit includes all three aggregates; cutoff calibration uses
only primary COUNT/SUM fallback requests. The secondary mean threshold is not
calibrated. Similar contexts and coarse no-port controls still overlap across
splits; this is not independent-family final generalization.

## Byte feature ablation

Both learned arms retain exactly the same model, table, COUNT+SUM summary and
metadata and use the same fresh draws and query splits. Thus 'count projection
features' is an **evidence ablation**, not a count-only storage mechanism.

- `count_projection_features`: v1 signals plus related context depth/count log residual.
- `count_and_byte_features`: adds context byte-sum log residual, overestimate flag and two fixed interactions.

The projection drops the unretained byte predicate and uses exact retained
protocol+port cells. If the port cuts a summary bin, it falls back to protocol
only. All target statistics come from the retained non-private summary.
No oracle truth or unretained raw support is a serving input.

Controls include fixed summary-first → model, support, generation variance,
count-residual and byte-residual signals. The learned policies choose a source
without labels before coverage ranking. All-source evidence is eager, and its
full scan time is charged to each arm. There is no demonstrated latency saving.

## Results

| Frozen serving policy | Answered / 98 | Unsafe answers |
|---|---:|---:|
| Fixed summary-first → model | 98 | 39 |
| Count projection features | 4 | 0 |
| Count + byte features | 4 | 0 |

Unsafe means smoothed q-error > 2, with 1-record COUNT and 1024-byte SUM
smoothing. Zero unsafe answers at very low coverage is not a successful gate
improvement: the four answers are the same exact-summary answers in both arms.

At **the same 25 answered requests**, count and count+byte each have **9 unsafe
answers**; at 49 answered requests, each has **17**. The full risk ordering and
chosen sources are identical. This is a diagnostic ranking at assessment
coverage quantiles, not an assessment-tuned deployment threshold.

The fixed router's constant score is broken by a predetermined query-ID hash
when subsampled in these curves. It is a deterministic random-ranking control,
not an implemented risk-aware fixed router. Compare the two learned arms to
isolate the additional byte evidence.

## Why there was no observed gain

- 82/94 summary-unsupported primary requests have zero support in BOTH synthetic sources.
- Their intentional zero-support guard returns the same high risk before learned evidence is used.
- The remaining 12 supported fallback requests belong to a single TCP/no-port context.
- Its retained byte projection is the same across byte intervals. Some numerical scores change, but their order and source choice do not.
- Calibration has only 8 supported primary fallback requests from one family, and 6 are unsafe. The fixed minimum-eight / 10% empirical-risk rule cannot accept a cutoff.

Independent review confirmed nonzero byte-feature coefficients and changed
scores: this is not an omitted-feature wiring error. It is a support and
coarse-evidence bottleneck. **These results do not establish that byte evidence
is generally useless.** No cutoff was raised or minimum relaxed after seeing
assessment errors.

In the actual fresh seed42 samples, 18/25 positive assessment predicate groups
had no matching generated row. This is finite-sample absence, not proof their
generation probability is exactly zero.

## Existing seed sensitivity check

The bundled saved outputs share the verified reference snapshot and were
checked on the same development queries. They are fixed CSV diagnostics, not
fresh multi-seed generation or complete gate-transfer validation.

| Training seed's saved output | Positive groups absent / 25 | Unsafe COUNT / 49 | Unsafe SUM / 49 |
|---|---:|---:|---:|
| 42 | 18 | 21 | 22 |
| 43 | 14 | 17 | 19 |
| 44 | 14 | 15 | 16 |

Full fresh seed43/44 policy repetitions were not triggered because the initial
incremental-effect condition was not met. No new GPU training was launched.

## Commands

```bash
cd ~/CSE310-yejun
source ~/miniforge3/etc/profile.d/conda.sh
conda activate cse310
python -m unittest discover -s tests -p test_retention_v2.py -v

# CPU development experiment; choose a new --out, existing outputs are protected.
python scripts/retention_v2.py run \
  --reference ~/CSE310/runs/nf_unsw_nb15_v2/native_reference_queue_2026-10-31/native_nonprivate_seed42/reference_input.csv \
  --out runs/yejun_retention_v2_reproduction

python scripts/diagnose_retention_v2.py --run runs/yejun_retention_v2_2026-11-13

# ONLINE command has no reference/evaluator argument.
python scripts/retention_v2.py query \
  --profile runs/yejun_retention_v2_2026-11-13/profile \
  --query configs/retention/example_query.json
```

The executed experiment ran in tmux, exited successfully and saved logs under
`runs/yejun_retention_v2_2026-11-13_logs/`. It used three fresh 20k-row CPU draws
with generation seeds 92001/92002/92003. Loading took about 10.0s and generation
28.4s in this run. Online evidence/policy median was about 5.76ms AFTER session
startup; cold startup must be charged separately. All numeric draw arrays use
3.84MB and the loaded table 1.28MB, excluding model, Python and library RAM.
The full retained profile is 43,702,612 bytes, under the 48MiB prototype cap.

Complete local records are ignored under runs/. The tracked summary contains
aggregate metrics, protocol and checksums, not raw data or per-query truths.

## Next decision

Before training more, diagnose missing synthetic support by context and codec
stage, and compare smaller table/summary-only retention profiles. Evaluate the
byte-evidence hypothesis where enough supported conditions have distinct
related statistics. Preserve a new independent final protocol; do not keep
changing this assessment workload until a desired result appears.
