# Remaining inputs for independent per-query verification

December 8, 2026. No new training, prediction generation, threshold tuning or
final scoring is required to provide these **existing** files. This is an
artifact checklist for the user/team; no message or upload has been sent.

## Minimal first verification packet

Start with the two reference cohorts (`cpu_new100k`, `cpu_ton100k`), fresh
workload and both `grid` / `histogram` bases. In the existing
`runs/paper_cpu_extension_2026-12-06_v1/` folder, provide:

1. `serving/fresh/<cohort>_<base>.npz` and matching `.json` seals. Arrays should
   retain `points`, `status`, `sources`, `methods`, and `seeds` in their original
   order. The seals identify predictions, rules and question hashes.
2. `offline_labels/fresh/new100k_all.json` and `ton100k_all.json`: saved
   evaluation references keyed by question ID, with `point` and `support`.
   These files also contain calibration rows; preserve split IDs rather than
   relying on array positions. Do not generate labels again.
3. `calibration/fresh/<cohort>_<base>.json` and the corresponding
   `offline_labels/fresh/<dataset>_calibration.json`. The first two cohorts
   have four unresolved calibration-source hashes listed below.
4. `synopsis_features/fresh/<dataset>_<base>.json` to independently identify
   certified/nonempty/residual subsets and check retained interval statements
   against the already saved offline references.
5. The frozen protocol, source/config version and original completion/log
   records identifying the prediction/label ordering. Current timestamps
   alone are not proof of historical ordering.

The published question files and source are already available. Original raw
rows and model weights are unnecessary for the **first per-query score replay**.
Independent oracle correctness and actual runtime isolation are separate,
stronger checks requiring their own matching evidence. Extend the packet to
`aligned/` only after the bounded fresh-reference verification is complete.

The verifier should join by question ID, method and seed label, validate every
hash first, and independently recompute coverage, numerical errors, invalid
undefined answers, false emptiness, model additions and residual risk. It must
not invoke any training/model/evaluation command to replace missing artifacts.

## Ten unresolved exact manuscript-source hashes

The corrected audit resolved 161 of the 171 recorded source hashes to public
content. A [full branch/package check](ARTIFACT_PROVISION_CHECK.md) found the
renamed resource-measurement file missed by the earlier lookup. The following
ten exact source snapshots were not matched. A public
transformed/value-equivalent copy may exist; lack of an exact hash match is not
itself evidence of false metrics. Expected SHA256 values are in
[the availability ledger](results/artifact_availability.json).

* `runs/paper_submission_cpu_2026-12-05/synopses/new100k/selection.json`
* `runs/paper_submission_cpu_2026-12-05/synopses/ton100k/selection.json`
* `runs/paper_followup_2026-12-03/cohorts/disjoint100k/evaluation/tvae_fidelity.json`
* `runs/paper_ton_remote_ablation_2026-12-05/conditional/evaluation/summary.json`
* `runs/paper_cpu_extension_2026-12-06_v1/completed.json`
* `runs/paper_cpu_extension_2026-12-06_v1/external/synopses/selection.json`
* `runs/paper_cpu_extension_2026-12-06_v1/calibration/fresh/cpu_new100k_grid.json`
* `runs/paper_cpu_extension_2026-12-06_v1/calibration/fresh/cpu_new100k_histogram.json`
* `runs/paper_cpu_extension_2026-12-06_v1/calibration/fresh/cpu_ton100k_grid.json`
* `runs/paper_cpu_extension_2026-12-06_v1/calibration/fresh/cpu_ton100k_histogram.json`

The resource source is provided as `paper/results/resource_measurement_v2_results.json`
and matches the expected hash exactly. It is no longer requested. Calibration
diagnostics are also public; the request is for the full frozen calibration
records and their identity/seal links, not for another copy of the summaries.
