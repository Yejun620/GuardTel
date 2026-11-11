# MEAN record-transfer data audit

November 11,2026. Metadata-only feasibility audit for a separately frozen
record-transfer diagnostic. This document reserves no rows and reports no new
accuracy result. No source record values, new truths or existing scored outputs
were parsed; source files were read as bytes only for checksums, plus the CSV
header. Training source-row indices are provenance identifiers, not field values.

## Available source and training provenance

All paths below are relative to the repository root. Data and installed model
paths are local, ignored artifacts; they are not included in a clean checkout.

| Item | Path / metadata |
| --- | --- |
| Official source | `data/raw/nf_unsw_nb15_v2/NF-UNSW-NB15-v2.csv`;441,867,785 bytes;2,390,275 rows recorded in the manifest |
| Acquisition provenance | `data/raw/nf_unsw_nb15_v2/manifest.json`; tracked copy [dataset manifest](datasets/nf_unsw_nb15_v2_manifest.json) |
| Training/reference fields | `data/processed/nf_unsw_nb15_v2/pilot_selected.csv`;20,000 rows, eight numeric fields |
| Source-row mapping | `data/processed/nf_unsw_nb15_v2/pilot_source_rows.npy`;NumPy `<i8`, shape `(20000,)`,20,000 distinct increasing zero-based data-row indices, range51–2,390,223 |
| Selection provenance | `data/processed/nf_unsw_nb15_v2/profile.json`; seed42 uniform bottom-k random priorities over the complete source, original row order restored |
| Selection implementation | [acquire_nf_unsw.py](../scripts/acquire_nf_unsw.py) writes the source-row mapping and eight-field pilot |
| Fixed primary checkpoint | `runs/artifacts/native_nonprivate_seed42_v1/manifest.json` records20,000 training rows and200 epochs; its checksum-bound `resolved_config.json` specifies `pilot_selected.csv`, seed42 and `limit_rows: null` |
| Saved auxiliary outputs | [development manifest](../examples/development_evaluation/manifest.json) records seed43/44,200 epochs and the same pilot training-source hash; the corresponding [seed43](../configs/nf_unsw_nb15_v2/native_reference_queue_v1/native_nonprivate_seed43.json) and [seed44](../configs/nf_unsw_nb15_v2/native_reference_queue_v1/native_nonprivate_seed44.json) configs bind that input |

Live byte-only checks matched these identities:

```text
full CSV       05019e3ac8d55b3f074f9f042623bbbb1af2527b8b78558c69353ccb2ccefa3f
source ZIP     0e42c11dc9799a1e0851ff0b98c2ed1b47c56331a6eb99ba14c800cfe94d03ed
pilot CSV      f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30
pilot row IDs  5071f1aa55680de32f1755d0352205d22518b38c13f3fd62623cec49fab599b1
primary config 2e11202b82026a025429007fa3e2f53269230bf249fb810b1ef93a1d399d2f1e
```

The declared source contains2,370,275 indices outside this fixed model family's
20k training/reference sample. A protocol can reserve a fixed-size sample from
that complement using indices alone, before inspecting any selected field values.
It must bind the full-source and pilot-index hashes, reservation algorithm/seed,
reserved-index hash/count, fixed model, cutoff and saved query decisions before
loading the new reference. The loader must enforce zero index overlap and reject
invalid or missing selected records rather than replace them silently.

## Claim and nonleakage boundaries

- The defensible claim is **source-row-disjoint transfer of the fixed policy on
  known queries**. Reusing sealed estimates and answer sets against a new reference
  does not constitute fresh query selection, model training or a new final.
- The full source was already profiled globally at acquisition. Historical
  [100k preparation](../scripts/prepare_overnight_100k.py) also selected a larger
  nested seed42 sample for other exploration; its materialized indices are absent
  locally. Excluding the20k pilot establishes separation from these fixed primary
  and auxiliary training inputs, not universal nonuse in every earlier experiment.
- Source-index separation does not exclude duplicate field values, related flows
  or shared hosts. It does not establish independent traffic or statistical trials.
- No validated absolute event timestamp is available. Source row order does not
  support a chronological or later-window transfer claim.
- MEAN needs no archive-size rescaling. Freeze the existing synthetic estimates,
  scores, cutoff and answer sets; only new-reference truths should change.
- This audit has not independently reconstructed every training record from the
  source mapping. Mapping validity is supported by the retained acquisition code,
  checksummed pilot/index files and training provenance; a consuming loader should
  verify the claimed mapping before scoring under its frozen protocol.
- This remains a nonprivate fixed-model diagnostic. It neither reopens the closed
  final nor establishes deployment reliability, calibrated risk or a DP guarantee.

The original [cutoff-study protocol](MEAN_CUTOFF_TRANSFER_PROTOCOL.md) and
[results](MEAN_CUTOFF_TRANSFER_RESULTS.md) remain unchanged. In particular,
`configs/evaluation/mean_cutoff_v1/fixed_rule.json` contains the old cutoff;
the candidate must use the separately sealed new cutoff without overwriting that
historical configuration.
