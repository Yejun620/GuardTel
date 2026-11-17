# Construction verification and continuation

November 17, 2026, `codex/bilol-guardtel-calibration`.
This follows the implementation tests in study17 and completes the requested
unscored generator/summary construction on the preserved ToN cohort.

## Actual execution

- The dedicated constructor completed **one real-cohort construction**, on
  exactly the preserved 20,000 encoded source positions. It did not resample,
  change encoding, tune a parameter or open a query catalogue.
- The private plan bound input identity, public prior, method parameters,
  reviewed OpenDP binary and 15 code files before cohort rows were opened.
  The permanent attempt marker was spent before access; four per-measurement
  records were charged before invocation, in fixed order 2/2/1/1. The nominal
  composed artifact-channel allocation is 6, with each main arm allocated 2.
- The four full-support vectors serialized and reloaded exactly. Input-cohort
  identity was checked again after construction and source hashes rechecked
  before artifact sealing. All per-role conservative retained and known staged
  disk cost checks passed. The learned prior was not refit.
- **Real query predictions: 0. Real oracle batches: 0. Target calibration: none.**
  No metric or best-seed choice could select these artifacts; no noise seed was
  supplied or retained. No reroll or resume was attempted.
- The public construction receipt is a byte-identical copy of the completed
  local receipt, with no raw input hash, selected IDs, seed or count vectors.
  Raw private input identities appear only in the ignored construction plan,
  artifact seal and permanent marker. Noise-output hashes are component/output
  identities, not raw cohort identities.

Actual command (already completed; do not rerun):

```bash
python -B scripts/construct_ton_count_artifacts.py
```

The real path and cohort are fixed. The command refuses an existing output,
another real output path or an existing permanent marker. Moving the output
does not allow a new attempt. A failed measured operation would remain spent;
there is no automatic refund/retry. All artifacts are under ignored `runs/`.

## Software and preservation checks

- **3 construction tests passed** on invented target cohorts only. They verify
  binding/charge-before-invocation, exact measurement order, no query files or
  oracle activity, repeat refusal, wrong-source refusal, permanent-marker
  protection when an output is moved, and failure-charge preservation.
- The combined final regression suite completed **302 tests in 67.028 seconds**,
  with one optional dependency skip and no failures. The separate infrastructure
  suite contributes 11 new tests; its target rows are invented and its learned
  prior uses the unchanged public historical synthetic outputs.
- SHA-256 preservation covered **5,829 pre-existing files**, including every
  preserved ToN source/cohort/private-plan artifact and previous scientific
  source/config/protocol/result in the baseline scope. Only the CI workflow and
  four navigation/index files changed. No baseline file disappeared. Other
  branch refs were unchanged before commits.
- Public report/source bindings, private artifact seals, source-cohort hashes,
  local links, JSON, ignore rules and whitespace checks passed. No candidate
  binary, raw data, private construction plan/marker, query decision file or
  oracle label is staged for Git.

Dependency-free test command:

```bash
python3 -B -S -m unittest discover -s tests -p test_ton_count_construction.py -v
```

The public construction command is not a CI smoke and should not be used to
reproduce software checks. Use the invented-data tests or study17's invented-only
smoke for development. Existing real artifacts must be reused, not reconstructed.

## Scope and next action

The artifacts are **internal unapproved research candidates on a public
benchmark**, with conditional component accounting. They are not a private
production release, an independent DP certification or a scientific evaluation.
Component `contrib`, trusted-host/side-channel conditions, full deployment
closure and unknown historical calibration/training costs remain explicit.

Next freeze the fresh query catalogue, success criteria and real retained-only
evaluation controller, using these exact existing artifacts. Include the
adaptive summary diagnostic and justify generator scope. Seal all methods'
decisions before opening reference labels once. Preserve all prior studies and
never rerun these measurements to improve a score.
