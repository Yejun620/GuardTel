# Generator replacement and small retained evidence

Completed November16,2026 on `codex/bilol-guardtel-calibration`, after source
freeze `d0163a9`. This study tried to make the existing approach unnecessary,
then tested whether retained aggregate information adds value beyond synthetic
outputs. Both positive and negative results are part of the outcome.

## What changed our view

A small adapted Chow–Liu generator outperformed ungated PrvTel overall on this
declared360-query mix. More importantly, its simple variance gate answered141
queries with5 serious errors, versus137 with7 for frozen learned GuardTel. The
simple control also needs no saved auxiliary outputs or learned parameters.
This is evidence against assuming that our learned gate is indispensable.

The retained summary supplied information synthetic samples missed. The tested
tree/GuardTel/evidence fallback answered202 questions with2 serious errors,
versus137/7 without evidence. However, the summary alone answered132 with0
errors at much lower storage. These are coverage/error tradeoffs, not a
universal hybrid victory or proof that the learned gate is needed.

| Fixed operating point | Answers /360 | Serious | Within tolerance | Declared retained bytes |
| --- | ---: | ---: | ---: | ---: |
| PrvTel, answer all defined | 304 | 134 | 170 | 43,056,702 |
| PrvTel + frozen GuardTel | 191 | 42 | 149 | 44,236,505 |
| Tree, answer all defined | 334 | 84 | 250 | 237,205 |
| Tree + simple variance gate | 141 | 5 | 136 | 237,205 |
| Tree + frozen GuardTel | 137 | 7 | 130 | 1,417,008 |
| Tree + GuardTel + evidence veto | 132 | 2 | 130 | 1,556,417 |
| Tree + GuardTel + evidence fallback | 202 | 2 | 200 | 1,556,417 |
| Retained summary alone | 132 | 0 | 132 | 337,747 |

The simple tree gate's observed answered-error rate is3.55%, the learned tree
gate's5.11%, and the tested fallback's0.99%. The study declared a descriptive5%
target before scoring; these sample rates are not future risk guarantees.
All variants, including the omitted PrvTel summary/variance rows above, appear
in the [full report](../../GENERATOR_CHALLENGE_RESULTS.md) and
[aggregate JSON](../../results/generator_challenge_v1/summary.json).

## What the evidence does and does not establish

The summary stores counts, byte sums, duration sums and maximum duration over
fixed public protocol/destination-port cells. It occupies139,409 bytes, below
the declared192KiB evidence cap. The table above additionally charges a
conservative198,338-byte common source payload. Gate arms charge their1,170,534
bytes of saved auxiliary outputs and parameters; summary-only does not pay for
an unused generator. All arms fit the same48MiB ceiling, which does not mean
equal artifact sizes or individually optimized models. Runtime content is
recorded separately, not hidden in the model size.

Evidence veto removed23 serious PrvTel errors and5 serious tree errors without
losing a within-tolerance answer. Exact-summary answers were checked against
the stored oracle:151 query answers were determined exactly, including19
undefined MEAN cases that must abstain, leaving132 defined exact answers.
Those132 contain71 nonzero and61 zero truths; success was not all empty groups.
Conservative bounds contained every defined stored truth. No oracle was
recomputed by this audit.

The tree's summary-veto arm is dominated by summary-only at the same132-answer
count:2 errors versus0 with higher storage. Evidence fallback goes beyond the
summary's coverage, but adds2 errors. Report this distinction rather than
advertise every use of evidence as a winning method.

The original archive, families and training records were already inspected.
All360 query identities are new, excluding1,544 previous definitions. One third
of this intentional workload aligns with summary cells; numeric thresholds also
align with the tree's log bins. Thus this comparison does not establish arbitrary
workload generalization, a state-of-the-art generator ranking or a new algorithm.
GuardTel was frozen from PrvTel calibration, not optimized independently for the
tree. Source-specific fitting may change that outcome, but was not attempted.

Exact evidence is valid for the original retained archive only. It cannot
certify a different reference cohort or later traffic. A new archive requires
its own ingest-time evidence. All models, summaries and historically calibrated
rules here are nonprivate; no certified DP or statistical risk bound follows.

## Reading and implementation map

| Purpose | Stable files |
| --- | --- |
| Methods and stopping | [protocol](../../GENERATOR_CHALLENGE_PROTOCOL.md) |
| Runtime and component checks | [preflight](../../GENERATOR_CHALLENGE_PREFLIGHT.md) |
| Exact public reservation and parameters | [config folder](../../../configs/evaluation/generator_challenge_v1/) |
| Alternative generator | [tree_generator.py](../../../src/guardtel/tree_generator.py) |
| Retained bounds and binary artifact | [retained_evidence.py](../../../src/guardtel/retained_evidence.py) |
| Public questions and fixed policies | [generator_challenge.py](../../../src/guardtel/generator_challenge.py) |
| Isolated workers and labels-last controller | [run_generator_challenge.py](../../../scripts/run_generator_challenge.py) |
| Invented-data checks | [test_generator_challenge.py](../../../tests/test_generator_challenge.py) |
| Completion and preservation checks | [verification](verification.md), [audit JSON](../../results/generator_challenge_v1/verification.json) |

## The next consequential comparison

The experiment did **not** include simple variance plus evidence. Because the
simple gate already beats frozen learned GuardTel on this tree, we cannot
attribute the fallback's success to learned gating. The next fresh study should
compare simple-gate/evidence against the frozen learned-gate/evidence control,
standalone evidence, and ungated generators, explicitly charging auxiliaries.

That next study needs a new protocol and new queries excluding this spent set.
Do not add the missing arm to these results and label it prespecified. Keep
current methods, source, labels, APIs and original final unchanged. A candidate
must justify its complexity against the simpler combination before broader
model/dataset transfer or private variants become the main investment.
