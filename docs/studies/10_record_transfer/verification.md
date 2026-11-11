# Record-transfer completion checks and continuation

Completed November11,2026 on `codex/bilol-guardtel-calibration`, following the
committed freeze `2bfd92204f15f2220a9ca17622fff1f8f97e4389`. This record is outside
the scientific run's source snapshot; it describes checks after completion.

## Checks that passed

- The17 new stdlib-only tests use invented CSV/NPY records. They cover row-ID
  reservation/exclusion, malformed data, training projection proof, source drift,
  undefined truths, private writes, seal-before-oracle ordering and repeat refusal.
- The existing research environment ran215 software tests:214 passed and one
  optional learned-generator test skipped. No dependency was installed or changed.
  An initial full discovery with site packages disabled failed on legacy tests
  requiring NumPy, Opacus and DataSynthesizer; the compatible environment passed.
- All46 frozen study input hashes, the pre-reference decision seal and the
  completed run seal verify. Public results bind the run seal and report hashes.
- Reused cached predictions and parameters match the original JSON values;
  the private copies use different serialization. No inference was rerun.
- The new private directory is0700; all its files and permanent attempt marker
  are0600. Direct preflight refusal confirms the spent attempt remains closed,
  without invoking the controller again.
- Of5,700 protected pre-existing files,5,695 retain their exact bytes. The only
  five changes are the CI workflow and four navigation/readme files. All older
  scientific sources, protocols, configs, results, private runs, serving bundles
  and original submission remain unchanged. Source checksum verification also
  passed before and after the reserved-reference scan.

[Machine-readable completion audit](../../results/mean_record_transfer_v1/verification.json).

Independent agents reviewed the new data provenance, scientific design and
implementation before execution, and the public result/seals after execution.
Preflight also succeeded under an audit hook denying all CSV and per-query
truth reads, with zero prohibited open attempts.

## Continuation state

The actual diagnostic completed once. See [result and limitations](README.md).
Do not rerun `scripts/run_record_transfer.py`; its command is a historical
entry point protected by a permanent marker. No old final was reopened and no
model, feature, cutoff or API default changed. Raw records, source IDs and new
oracle labels stay ignored and must not be force-added to Git.

The result supports fixed-policy transfer within one already profiled source:
54/180 answers with zero observed serious errors, compared with17 under the old
cutoff. Coverage was fixed by cached decisions. Training source-ID overlap is
zero, but363 cohort rows share modeled eight-field values with training, so do
not call the cohort independent traffic or value-disjoint data.

The next research question is diversity of transfer: another compatible source
or separately trained checkpoint, with public field/unit alignment and a new
freeze before scoring. Do not use this cohort or any earlier final to tune that
next study. Keep the current model/cutoff as the frozen comparator. There is no
new-data acquisition, retraining or further evaluation started by this closeout.
