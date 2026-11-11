# Fixed-policy MEAN transfer to nontraining source rows

Completed November11,2026 on `codex/bilol-guardtel-calibration`. Three parallel
agents audited data provenance, reviewed the protocol, and implemented/reviewed
the loader and invented-data checks. The root controller performed one actual
diagnostic after committing the freeze at `2bfd922`.

## Result in simple terms

The latest policy's usefulness transferred to a different sample of the same
source. Its model, cutoff,180 queries, predictions and answer decisions stayed
exactly fixed. Only the20k-row reference changed.

| Fixed rule | Answers /180 | Serious errors | Within tolerance |
| --- | ---: | ---: | ---: |
| Old cutoff | 17 | 0 | 17 |
| Latest separately calibrated cutoff | 54 | 0 | 54 |
| Consensus, contextual comparison | 20 | 0 | 20 |
| Answer all defined estimates | 79 | 17 | 62 |

The candidate covers30% of all180 questions and68.4% of79 defined synthetic
estimates. This step did not increase coverage further: cached decisions fixed
the answer counts. It checked transfer of the previous17-to54 operating-point
gain. Zero observed serious errors is not a future zero-error guarantee, and
within tolerance does not mean exact correctness. Serious error means more than
50% stabilized relative error, or an answered undefined truth.

All20,000 reserved source row IDs differ from training. Reconstructing the
original training projection reproduced its pinned checksum, proving the
source-index mapping. Full45-field textual row overlap is zero, but363 cohort
rows (1.815%) share the same modeled eight-field tuple with training. Those rows
were retained and disclosed; the diagnostic does not claim value independence.

## Evidence and implementation

| Purpose | Files |
| --- | --- |
| Metadata-only feasibility audit | [data audit](../../MEAN_RECORD_TRANSFER_DATA_AUDIT.md) |
| Frozen methods | [protocol](../../MEAN_RECORD_TRANSFER_PROTOCOL.md), [study config](../../../configs/evaluation/mean_record_transfer_v1/study.json) |
| Completed result | [report](../../MEAN_RECORD_TRANSFER_RESULTS.md), [aggregate evidence](../../results/mean_record_transfer_v1/summary.json) |
| New source-row reservation and projection | [record_transfer.py](../../../src/guardtel/record_transfer.py) |
| One-attempt controller | [run_record_transfer.py](../../../scripts/run_record_transfer.py) |
| Invented-input checks | [test_record_transfer.py](../../../tests/test_record_transfer.py) |
| Completion checks and continuation | [verification](verification.md) |

Private cohort IDs and oracle labels remain under ignored
`runs/guardtel_calibration/mean_record_transfer_v1`, with exclusive attempt and
completion seals. This run is spent; do not rerun it or tune against its results.

## Interpretation and next research direction

This strengthens same-source transfer evidence. The source was profiled before
this study, query definitions and prior results were known, records can be
correlated, and other historical explorations may have used some nonpilot rows.
There is no new dataset, temporal separation, training replication, significance
claim, privacy guarantee or automatic API promotion. The target changed from the
original retained archive to another source sample, not a correction to the
original archive's answers. Both APIs, submission and original final remain fixed.

A useful next study should test diversity beyond another random sample of this
same source: another compatible dataset or a separately trained model, under a
new protocol with explicit field/unit alignment and no changes based on this
now-scored cohort. Keep the current model and cutoff frozen as the comparison.
