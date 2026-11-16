# Simple versus learned gate with fixed evidence

Completed November16,2026 on `codex/bilol-guardtel-calibration`, after freeze
`871b648`. This directly tests the missing simple-gate/evidence combination
identified by study11, using360 fresh questions rather than adding an arm to
that completed study. The tree, exact evidence and learned parameters remain
byte-identical to the previous retained artifacts; there was no refitting.

## Primary result

| Fixed policy | Answers /360 | Serious errors | Within tolerance | Observed error rate | Declared component bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tree + simple variance gate | 160 | 8 | 152 | 5.00% | 95,204 |
| Tree + learned GuardTel | 167 | 12 | 155 | 7.19% | 1,319,500 |
| Summary alone | 133 | 0 | 133 | 0% | 195,746 |
| Tree + simple gate + summary fallback | 219 | 4 | 215 | 1.83% | 234,613 |
| Tree + learned gate + summary fallback | 220 | 3 | 217 | 1.36% | 1,458,909 |

Both fallback methods meet the prespecified descriptive5% answered-error target.
The simpler one provides two fewer within-tolerance answers and one more serious
error, while using83.9% less declared retained component state. This supports a
cost/quality tradeoff; it does not establish statistical equivalence,
noninferiority or an outright accuracy win. The source inventories exclude the
shared Python runtime and are functional component ledgers, not deployable HTTP
bundles. Do not describe this percentage as a full installed-system disk saving.

The aggregate composition matters. Simple fallback answers104 COUNT queries
with4 errors,69 SUM with0, and46 MEAN with0. Learned fallback answers103 COUNT
with3 errors,62 SUM with0, and55 MEAN with0. Thus learned gating supplies nine
more MEAN answers, while the simpler method supplies seven more SUM answers.
Native MAEs also differ on these different answered sets; see the full report.

The summary itself remains139,409 bytes and the tree38,867 bytes. Simple
fallback retains no auxiliary outputs or learned parameters. Learned fallback
adds1,170,534 auxiliary-CSV bytes and9,269 parameter bytes, plus a larger source
inventory. All methods fit the same48MiB ceiling; they do not use equal bytes.
The0.02 simple threshold is inherited from earlier development, not newly fitted
here and not a calibrated future-risk limit.

## Is the summary doing all the work?

No: standalone evidence supplies133 exact defined answers, including72 nonzero
and61 zero truths. It also determines25 undefined MEAN cases, which abstain.
Adding the simple gate/tree raises within-tolerance answers from133 to215,
while adding4 serious errors. The learned combination raises them to217 with3.

A post hoc descriptive decomposition of stored decisions separates exact and
estimated answers: simple fallback has133 exact summary answers plus86
approximate answers,4 of which are serious (4.65%). Learned fallback has133
exact answers plus87 approximate answers,3 serious (3.45%). These are sample
diagnostics, not new policy selection, new oracle batches or risk guarantees.
The low overall rates partly reflect the exact-summary portion; do not apply
them unqualified to queries beyond the summary's coverage.

Evidence veto alone removed four simple-gate errors and nine learned-gate
errors without losing a within-tolerance answer. The fallback then supplies
exact answers where appropriate. All exact determinations and conservative
intervals were checked against the stored oracle without recomputing it.

## Isolation, costs and limits

The two fresh worker processes produced identical five-batch hashes and exact
primary-feature equality. Both ran with site packages disabled. The simple
worker imports no learned-policy modules and is forbidden from opening learned
parameters, auxiliary tables or the other worker's predictions. The learned
worker may additionally read only its fixed parameters and declared auxiliaries.
All decisions were sealed before the one new reference/oracle batch.

One local process pair observed5.01s for the simple reported-policy batch and
16.38s for the learned batch, with35.5MB versus55.1MB peak RSS. The two primary
generation/feature stages were both about4.95s. This is a one-pair workload
observation, not an isolated per-policy latency benchmark, repeated measurement
or production service guarantee. Historical training/calibration remain sunk
dependencies with unavailable timings, not zero cost.

The new questions exclude all1,904 prior canonical definitions and have equal
aligned/partial/unsupported slices. This intentionally structured mix favors
the summary fields, and power-of-two thresholds favor the tree bins. It uses
the same already inspected archive/families. There is no independent-record,
unseen-dataset, training replication or arbitrary-workload generalization claim.
All artifacts are nonprivate. Exact evidence is valid only for its original
archive, not another cohort or future records. No API/default is promoted.

## Reading and implementation map

| Purpose | Stable files |
| --- | --- |
| Frozen methods/stopping | [protocol](../../SIMPLE_EVIDENCE_PROTOCOL.md) |
| Full result and native errors | [report](../../SIMPLE_EVIDENCE_RESULTS.md), [aggregate JSON](../../results/simple_evidence_v1/summary.json) |
| Reserved public inputs | [config folder](../../../configs/evaluation/simple_evidence_v1/) |
| Auxiliary-free policy composition | [simple_evidence.py](../../../src/guardtel/simple_evidence.py) |
| Isolated worker/controller | [run_simple_evidence.py](../../../scripts/run_simple_evidence.py) |
| Invented-data checks | [test_simple_evidence.py](../../../tests/test_simple_evidence.py) |
| Completion and continuation | [verification](verification.md), [audit JSON](../../results/simple_evidence_v1/verification.json) |

## Current decision and next scope

The missing control is now tested. Keep the simpler pipeline as a strong
storage-conscious research candidate, and retain learned gating as a control
with somewhat better measured error/MEAN coverage. The choice depends on the
query mix and acceptable error/storage tradeoff; there is no universal winner.

The consequential next evidence is transfer to another compatible archive/source,
rebuilding that archive's own ingest-time tree and summary under a new freeze.
Another new protocol would be required for privacy-preserving evidence. Avoid
further threshold tuning on these now-scored questions. This completed stage
does not start that next dataset, retraining, private mechanism or API work.
