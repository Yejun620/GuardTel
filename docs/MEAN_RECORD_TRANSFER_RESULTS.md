# Fixed MEAN policy: record-disjoint transfer results

A one-shot development diagnostic on a different sample of the same source. The previously inspected 180 queries, synthetic estimates, model, cutoff and decisions are unchanged.

| Fixed rule | Answers /180 | Serious errors | Within tolerance | Answered undefined truth | MEAN MAE (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| answer_all | 79 | 17 | 62 | 0 | 298,822.79 |
| consensus | 20 | 0 | 20 | 0 | 194,736.96 |
| old_cutoff | 17 | 0 | 17 | 0 | 221,497.54 |
| new_cutoff | 54 | 0 | 54 | 0 | 116,588.48 |

## What this measures

The generator was trained on the original 20,000-row archive. This comparison asks whether its existing predictions transfer to a different 20,000-row sample; it does not correct answers for the original archive. MEAN remains in milliseconds with no archive-size rescaling. Coverage is fixed by the cached decisions, so this study can change only measured error and usefulness.

Serious error means absolute error / max(abs(truth), 1) > 0.5, including any answer whose new reference truth is undefined. Within tolerance does not mean exact correctness. All 180 queries remain in the coverage denominator; undefined truths are not silently dropped.

## Reservation and limits

The cohort was selected uniformly using a fixed seed over source row IDs, excluding the 20,000 training IDs. No query support, feature value or outcome selected or replaced a row. The complete source checksum, row count, schema and original training projection were verified. Source-ID overlap is zero. Content overlap, if any, is reported without filtering:

```json
{
  "source_sha256": "05019e3ac8d55b3f074f9f042623bbbb1af2527b8b78558c69353ccb2ccefa3f",
  "source_rows": 2390275,
  "reference_rows": 20000,
  "training_rows": 20000,
  "training_selected_sha256": "f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30",
  "reference_source_indices_sha256": "a35ee87c4d1d7f734bbc22c9208873d24802314cdea0b9aaf4a755756792dc3c",
  "projected_training_overlap_count": 363,
  "full_row_training_overlap_count": 0,
  "full_row_overlap_semantics": "Exact original text in all pinned source columns; no deduplication"
}
```

The source was globally profiled earlier; queries and the earlier study outcome were already inspected. This is known-query, same-source, record-disjoint transfer development, not an unseen-dataset test, independent trials, chronological holdout, fresh final, statistical significance claim or privacy guarantee. Other historical explorations may have used some nonpilot rows. Distinct source IDs do not guarantee distinct values, users, hosts or independent traffic.

## Freeze and stopping

Source revision: `2bfd92204f15f2220a9ca17622fff1f8f97e4389`. Decision seal: `e355513a1150741184f729ca107664114cfca495fd5a340a2f24865ebadbed9a`.

The source, sampling rule and cached decisions were bound before cohort values were parsed. The original training projection was reconstructed and matched to its pinned checksum. The oracle was computed once after the new decision seal. No inference, fitting, cutoff changes, API promotion, submission replacement or scored-final execution occurred. Preserve this result and its permanent attempt marker without rerunning or tuning it.

[Protocol](MEAN_RECORD_TRANSFER_PROTOCOL.md) · [Data audit](MEAN_RECORD_TRANSFER_DATA_AUDIT.md) · [Aggregate evidence](results/mean_record_transfer_v1/summary.json)
