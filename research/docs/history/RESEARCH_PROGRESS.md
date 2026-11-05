# Retention-allocation research in GuardTel

Migrated November 4, 2026 onto `codex/bilol-query-workload`. This directory
continues Bilol's earlier Budgeted Retention proposal. It is separate from the
team's Answer/Abstain gate, workload, dataset and privacy mechanism. Do not
merge the two studies' conclusions or final-query sets.

Start with [HANDOFF.md](../../HANDOFF.md) and the
[executive summary](../../report/EXECUTIVE_SUMMARY.md) for current findings.
[REPRODUCIBILITY.md](../reproducibility/REPRODUCIBILITY.md) has the isolated setup and safe synthetic
verification; [PACKAGING.md](../reproducibility/PACKAGING.md) describes the Git review package.
Step6 is complete under the user's explicit restart amendment:
[recovered final results](../../COUNT_RECOVERY_RESULTS.md) and
[recovery protocol](../../COUNT_RECOVERY_PROTOCOL.md). All220 final jobs are terminal:
200 successful,20 cap-infeasible. Recovery reused158 original terminal jobs and
executed only62 previously absent jobs without tuning or reselection. The
original frozen run/claim and all prior files remain unchanged. Across three
roles, all660 declared jobs are terminal (600 successes,60 cap failures).
The preserved [interruption record](../../COUNT_RESULTS.md) and
[reporting-only closeout](../../COUNT_CLOSEOUT.md) describe the earlier state.
The final block remains spent; do not repeat any phase. Earlier CIDDS results remain in
[HIERARCHICAL_RESULTS.md](../../studies/04_hierarchical_baseline/results/HIERARCHICAL_RESULTS.md).

Sealed validation selected flat at16/32/64KiB and marginal Private-PGM at128KiB.
Their final MAEs are8.8901 /7.1845 at epsilon1 and4.7849 /3.8332 at epsilon2.
All eight choices remain eligible. The recovery deviation and unavailable
original parent timings are explicit; this is not a new untouched final.
The latest safe review package is
`/tmp/guardtel-step6-recovery-audit/review-package/`; no staging/commit/push.
The November5 steps below are historical progress notes, not current run status.

November 5 continuation: [PGM_FEASIBILITY.md](../../studies/05_ton_iot_private_pgm/methods/PGM_FEASIBILITY.md) records a
successful isolated, pinned Private-PGM synthetic count-only integration check.
[PGM_NEXT_PROTOCOL.md](../../studies/05_ton_iot_private_pgm/protocols/PGM_NEXT_PROTOCOL.md) is the new comparison **draft**;
it has not been frozen or evaluated on real telemetry. Its separate dependency
lock does not replace the historical research lock. AIM has not been executed.
The next stage acquired and checksum-verified the individual ToN-IoT archive:
[source/schema audit](../../studies/05_ton_iot_private_pgm/data/NF_TON_IOT_DATA.md). Three count adapters now pass synthetic
tests with explicit serving serialization: [adapter status](../../studies/05_ton_iot_private_pgm/methods/COUNT_ADAPTERS.md).
No real-data queries have been evaluated, and the new protocol remains a draft.
Step 1 is complete: the [bounded development loader](../../studies/05_ton_iot_private_pgm/data/DEVELOPMENT_LOADER.md)
validated/encoded rows `[0,50000)` without dropping/replacing records. It exposes
no later-split option.
Step 2 is now complete: [new workload/compiler](../../studies/05_ton_iot_private_pgm/protocols/TON_WORKLOAD.md), with 1,200
public COUNT definitions, exact whole-bin compilation and disjoint field-family
splits. No real-data answers were evaluated. Next is generator/hybrid adapters
and their common input/privacy/storage accounting design.
Step3 is complete: [generator/hybrid adapters](../../studies/05_ton_iot_private_pgm/methods/GENERATOR_ADAPTERS.md), with
shared-release provenance, explicit decoder-only serving and exact byte checks.
All 91 selected tests pass in the separate combined environment. No real-data
training/scoring was run. Next is the step4 experiment runner; the plan is draft.
Step4 is complete: [sealed runner](../../studies/05_ton_iot_private_pgm/protocols/COUNT_RUNNER.md), with fixed grids, process
deadlines, exact cap/coverage/all-seed eligibility, sealed validation selection
and cross-run final-block claims. All 101 selected tests and a six-arm synthetic
lifecycle passed. No real plan was frozen or evaluated. Next is step5 review/freeze.
Step5 is now complete: [real protocol freeze](../../studies/05_ton_iot_private_pgm/protocols/COUNT_FREEZE.md) and
[pre-execution review](../../COUNT_FREEZE_REVIEW.md). The new real run is
`research/runs/ton-count-real-v1`; no phase has started and final is unclaimed.
Next is step6 execution/reporting using the frozen environment and code.

All earlier CIDDS final evaluations are scored; the ToN-IoT final block is
spent after the explicitly amended recovery. The dated stages below are a
historical index: their earlier “unscored”/“pending” statements and commands
describe the state at that stage. Use the current setup above; do not repeat
historical scoring or retune on those blocks. No full result regeneration from
a fresh clone is claimed.

---

# Retention research pilot

Run from repository root:

```
uv venv .venv --python python3
uv pip install --python .venv/bin/python -r research/requirements-lock.txt
.venv/bin/python -m research.pilot --zip data/raw/CIDDS-001.zip --out research/runs/pilot-7
python3 -m unittest discover -s tests -v
```

Data: https://www.hs-coburg.de/forschen/cidds-coburg-intrusion-detection-data-sets/
Download: https://www.hs-coburg.de/wp-content/uploads/2024/11/CIDDS-001.zip
Cite Ring et al., “Flow-based benchmark data sets for intrusion detection,”
ECCWS 2017. CIDDS includes emulated traffic. Pilot takes the first 50,000 rows
of the lexicographically first external-server CSV, not a representative sample
of the whole dataset. Input member/hash are recorded. Bytes with M suffix use
1,000,000; sums clip at 1,048,576 bytes per flow. Timestamps are not modeled.

## Explicit deviations and limits
This is a private-synopsis/basic-VAE baseline, not a PrvTel reproduction.
It uses the upstream basic VAE, CPU, one-hot public protocol/port groups and
log-scaled bytes, without GMM, port embeddings or correlation losses.
PrivBayes is replaced by a full joint histogram over public categories/bins.
The PyPI DataSynthesizer package imports successfully, but the repository's
partial local copy remains unchanged and has not been repaired or validated.

Histogram count and clipped-sum vectors each receive Laplace noise with
nominal epsilon 1 under add/remove adjacency. Total nominal epsilon is 2;
postprocessing clips negatives and uses noisy total count. However this
reproducible research run exposes a fixed RNG seed and offline oracle outputs:
**it is not a privacy-preserving public release**. Production privacy requires
secret appropriate randomness, isolation of raw/oracle results and a full audit.

Intermediate rows use byte-bin midpoints, so private-table errors include
binning and sampling distortion. Stored sum histograms are a separate baseline;
the VAE only sees the sampled count histogram with midpoint bytes. The large
generator draw still has sampling error. No errors are assumed additive.

All 24 protocol/port combinations are development diagnostics, not final-test
queries. Rare/zero groups can be identified from the isolated offline oracle.
Final held-out workloads, allocation validation, matched-byte-cap comparisons,
selected/uniform hybrid summaries and multi-seed experiments are still pending.

The retained directory contains separate alternative representations; their
reported sizes each include metadata. The VAE stores its full state dict
including encoder. No synthetic serving cache is persisted. Dataset, oracle,
seed and result records are evaluation-only, not serving dependencies.
Sizes describe these baselines, not an accuracy/storage superiority claim.

## PrivBayes + correlation-aware follow-up
A reduced CPU reproduction now runs using the repository's PrivBayes modules
and VAE_corr. See [REPRODUCTION.md](../../studies/01_generator_summary_hybrid/methods/REPRODUCTION.md) for commands, measured
results, privacy findings and remaining deviations. Earlier pilot descriptions
above refer specifically to research.pilot, not research.reproduce.

## Loss attribution controls
[ATTRIBUTION.md](../../studies/01_generator_summary_hybrid/results/ATTRIBUTION.md) reports completed exact-BN, no-noise and binning
controls. Run research.attribute_loss against the completed reproduction
archive. The control descriptions contain non-private information and belong
only to offline evaluation.

## Public log bins and bounded-sum comparisons
[REPRESENTATION_RESULTS.md](../../studies/01_generator_summary_hybrid/results/REPRESENTATION_RESULTS.md) reports five candidate
representations across five paired seeds, including sizes, privacy assumptions,
empty-group failures and reproduction commands. These are alternate fixed-
support mechanisms; the upstream PrivBayes implementation is not repaired.

## Frozen workload and coverage
[WORKLOAD.md](../../studies/01_generator_summary_hybrid/protocols/WORKLOAD.md) defines v1 development/validation/final-test splits,
coverage semantics, evaluation rules and the hash of the frozen query file.
Final-test definitions exist; no final-test answers have been scored.

## Four-field model and broader summaries
[FOUR_FIELD_RESULTS.md](../../studies/01_generator_summary_hybrid/results/FOUR_FIELD_RESULTS.md) reports six development-only
training runs, packet-aware summaries, normalized sampling controls, complete
sizes and negative findings. Validation and final-test answers remain unscored.

## First retention hybrid comparison
[HYBRID_RESULTS.md](../../studies/01_generator_summary_hybrid/results/HYBRID_RESULTS.md) reports the implemented uniform and
private-discrepancy selector, smaller-model allocations, complete byte-cap
checks, generator fallback, and the observed count-versus-sum tradeoff.

## Three-field hybrid and summary-only baseline
[HYBRID_V2_RESULTS.md](../../studies/01_generator_summary_hybrid/results/HYBRID_V2_RESULTS.md) reports the 14-summary catalog,
model-free retention alternatives, held-out schema coverage, cold reload checks
and continued count/sum tradeoffs. Validation/final truths remain unscored.

## Frozen allocation validation
[VALIDATION_RESULTS.md](../../studies/01_generator_summary_hybrid/results/VALIDATION_RESULTS.md) reports the first held-out-family
validation: generator-only is chosen at both caps under the predeclared combined
objective. Validation is now used for selection; final-test truths remain unscored.

## Final comparison frozen
[FINAL_FREEZE.md](../../studies/01_generator_summary_hybrid/protocols/FINAL_FREEZE.md) records the complete final plan, digest,
selected validation configurations, all comparators, code/artifact hashes and
future execution commands. Final predictions and truths have not been computed.

## Final retention evaluation completed
[FINAL_RESULTS.md](../../studies/01_generator_summary_hybrid/results/FINAL_RESULTS.md) reports the frozen final comparison,
validation-to-test ranking reversal, coverage failures and the absence of a
hybrid advantage. The retention final set is now scored; future tuning needs
new evaluation planning. GuardTel's separate final suite was not accessed.

## Consolidated report and figures
[Research report](../../report/REPORT.md) integrates reproduction, stage attribution,
representation and retention experiments, frozen validation/final results and
limitations. Three PNG/SVG figures and a hashed source-data manifest are under
report/. They describe the completed experiment without further tuning.

## Consistency-aware summaries: fresh-archive experiment
[CONSISTENCY_RESULTS.md](../../studies/02_consistency_postprocessing/results/CONSISTENCY_RESULTS.md) reports the completed agent-
implemented/reviewed feature and weeks2/3/4 archive replication. Public-N simplex
projection plus byte-bin sum bounds substantially improves the tested baseline;
49 tests pass. The held-out archive is now scored. This remains separate from
the previous hybrid result and the team's Answer/Abstain gate.

## Workload-aware privacy allocation
[PRIVACY_ALLOCATION_RESULTS.md](../../studies/03_workload_privacy_allocation/results/PRIVACY_ALLOCATION_RESULTS.md) reports the
parallel-agent timeboxed implementation, public-only allocation formulas,
new row-block protocol, budget checks and negative result against the strong
consistency-corrected full-grid baseline.52 tests pass.

## Consolidation and primary-source positioning completed
The updated [consolidated report](../../report/REPORT.md) integrates all studies;
[executive summary](../../report/EXECUTIVE_SUMMARY.md) gives the decision-level findings.
Primary-source notes in literature/ establish that novelty is not demonstrated.
A Hay-inspired hierarchical baseline and non-private exact reduced-table
reference are implemented and evaluated in [HIERARCHICAL_RESULTS.md](../../studies/04_hierarchical_baseline/results/HIERARCHICAL_RESULTS.md).
AIM/Private-PGM implementations are not claimed reproduced.
