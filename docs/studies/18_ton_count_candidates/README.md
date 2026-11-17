# ToN COUNT candidates — constructed once, unscored

November 17, 2026, `codex/bilol-guardtel-calibration`.
**The preserved ToN cohort now has its own generator/summary candidate artifacts.**
Construction completed once, after the [infrastructure checks](../17_count_comparison_infrastructure/README.md).
No query catalogue, query predictions, target calibration, oracle labels or
accuracy scores were opened or produced.

## What was built

All measurements use the same unchanged 20,000-row encoded cohort admitted in
[study 16](../16_ton_v2_source_ingest/README.md). Topology, domains, decoder,
allocation and cost settings were fixed before cohort rows were opened.

| Artifact | Vector cells | Candidate allocation | File bytes |
| --- | ---: | ---: | ---: |
| Full-budget eight-field fixed-star generator | 34,560 | epsilon=2 | 276,583 |
| Full-budget protocol/destination-port count summary | 4,352 | epsilon=2 | 34,922 |
| Hybrid fixed-star generator | 34,560 | epsilon=1 | 276,583 |
| Hybrid count summary | 4,352 | epsilon=1 | 34,922 |

The simple and learned hybrid arms alias the **same** hybrid pair, for total
epsilon=2 each. The fixed historical NF-UNSW learned prior is unchanged; no ToN
labels or target-trained auxiliary models are introduced. The stronger adaptive
summary diagnostic aliases the hybrid summary and adds no measurement.

The full generator, full summary and shared hybrid construction compose to
**nominal epsilon=6** for the collection, not jointly epsilon=2. Measurements
were charged before invocation. All binary reload/hash checks and conservative
per-role retained/staged-disk cost checks passed. Full role costs are in the
[construction record](results/construction.json); learned-prior storage is
charged and historical prior-training compute remains unknown.

These are fixed-star categorical generators from sanitized sufficient counts,
not newly trained neural PrvTel checkpoints. The full eight-field generator
retains a broader capability than the COUNT query scope; it is not an optimized
COUNT-only baseline and no superiority claim is made.

## Construction-only freeze and file boundary

A dedicated [constructor](../../../scripts/construct_ton_count_artifacts.py)
admits only the preserved cohort and one fixed output directory. It is distinct
from the invented-only comparison smoke. It checks source admission, encoder,
public prior and method identities, then writes a private construction plan and
source bindings **before opening cohort rows**. A permanent attempt marker is
spent before cohort access; each measurement has a separate durable pre-call
charge. Moving the output folder does not reset the attempt.

The plan binds 15 source files, the previously verified cohort identity, the
reviewed OpenDP binary, COUNT-only allocations and common cost limits. It fixes
construction only. It is **not** a scientific query/criteria freeze, scoring
permission or protected-data release approval. There is no query/inference/
oracle path in this constructor, no noise seed option and no noise reroll.

Private data and all candidate vectors remain under ignored owner-restricted
storage:

```text
runs/
├── ton_count_artifacts_v1.attempt.json   # Permanent spent marker, private binding
└── ton_count_artifacts_v1/
    ├── construction_plan.json           # Private cohort/code/parameter identity
    ├── spent_<measurement>.json         # Four pre-invocation charges
    ├── generator_full.bin
    ├── summary_full.bin
    ├── generator_hybrid.bin
    ├── summary_hybrid.bin
    ├── artifact_seal.json
    └── completion.json
```

The public [construction receipt](results/construction.json) contains component
identities, sizes, cost checks and status, without the raw cohort hash, source
positions, selection seed or count vectors. It is nonprivate research provenance
for a public benchmark, **not a private serving manifest or a certified private
publication**. Timings are research bookkeeping, not a DP output channel claim.

## Why internal construction is not private-release approval

The prior review left component-vetting, side-channel/OS isolation and full
deployment/accounting conditions open. This step admits only an **internal
unscored public-benchmark research construction** with explicit conditional
component accounting. It does not promote those unresolved conditions to pass,
publish retained vectors, or authorize a private production system. `contrib`
remains required; all artifacts retain the unapproved research-candidate status.
The earlier scientific/scoring gates remain binding for evaluation.

The older nonprivate model, raw MI structure, fitted bin means, exact evidence,
observed maxima and target calibration are absent from these retained vectors.
Original source/selection files stay outside serving state. Prior evaluations,
the source cohort and frozen controls were preserved.

## What remains

**The requested generator/summary construction and comparison implementation are
complete. The second-dataset accuracy experiment is not.** Next:

1. Freeze fresh queries and meaningful coverage/error success criteria, with
   full generator-scope and cost limitations declared.
2. Include the adaptive same-summary diagnostic: any point certified from its
   interval can be matched in answerability without the generator. Do not infer
   generator necessity by using a weaker summary point rule.
3. Bind a real retained-only query controller to these existing artifacts and
   the fixed cohort; resolve/limit private-release conditions explicitly.
4. Seal every method's decisions before opening reference labels once. Report
   all outcomes and costs; do not reconstruct the measurements or tune from
   scored results.

See [verification](verification.md). No new accuracy result is claimed here.
